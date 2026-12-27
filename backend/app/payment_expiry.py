"""Expire abandoned online orders while preserving completed payments."""

from datetime import datetime, timedelta
from urllib.parse import quote

from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

from . import payments
from .extensions import db
from .models import CustomerOrder, OrderStatusHistory, Payment
from .payments import (
    PaymentProviderError,
    PaymentVerificationError,
    _create_checkout,
    _lock_stripe_payment,
    _payment_intent,
    _refund,
    _resource_id,
    _retrieve_checkout,
    _verify_checkout,
    lock_payment,
)
from .time_utils import utc_now
from .trip_matching import lock_trip_for_order, release_trip_without_remaining_orders

DEFAULT_TIMEOUT_MINUTES = 30
BATCH_SIZE = 50
EXPIRY_REASON = "Order cancelled because online payment was not completed in time."


def payment_timeout_minutes() -> int:
    value = current_app.config.get("ONLINE_PAYMENT_TIMEOUT_MINUTES", DEFAULT_TIMEOUT_MINUTES)
    try:
        minutes = int(value)
    except (TypeError, ValueError):
        raise RuntimeError(
            "ONLINE_PAYMENT_TIMEOUT_MINUTES must be a positive whole number."
        ) from None
    if isinstance(value, bool) or minutes <= 0 or str(value).strip() != str(minutes):
        raise RuntimeError("ONLINE_PAYMENT_TIMEOUT_MINUTES must be a positive whole number.")
    return minutes


def payment_deadline(order: CustomerOrder) -> datetime:
    return order.placed_at + timedelta(minutes=payment_timeout_minutes())


def _lock_order(order_id: int):
    trip = lock_trip_for_order(order_id)
    order = db.session.execute(
        db.select(CustomerOrder)
        .where(CustomerOrder.id == order_id)
        .with_hint(CustomerOrder, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    payment = lock_payment(order_id) if order is not None else None
    return trip, order, payment


def _expire_order(order_id: int, now: datetime) -> bool:
    trip, order, payment = _lock_order(order_id)
    if (
        order is None
        or payment is None
        or order.order_status != "PLACED"
        or payment.payment_method != "ONLINE"
        or payment.payment_status != "PENDING"
        or payment_deadline(order) > now
    ):
        return False

    record = _lock_stripe_payment(payment.id)
    if record is not None:
        if record.checkout_session_id:
            checkout = _retrieve_checkout(record.checkout_session_id)
        else:
            # Recover a checkout session whose creation response was lost.
            checkout = _create_checkout(record)

        if checkout.get("status") == "open":
            session_id = _resource_id(checkout.get("id"), "cs_")
            try:
                checkout = payments._stripe_request(
                    "POST",
                    f"/checkout/sessions/{quote(session_id, safe='')}/expire",
                    {},
                    idempotency_key=f"food-delivery-expire-{record.checkout_attempt_key}",
                )
            except PaymentProviderError:
                checkout = _retrieve_checkout(session_id)
                if checkout.get("status") not in {"complete", "expired"}:
                    raise

        if checkout.get("status") == "complete":
            if checkout.get("payment_status") == "paid":
                _verify_checkout(order, payment, checkout)
                intent = _payment_intent(checkout)
                if record.payment_intent_id is not None and record.payment_intent_id != intent:
                    raise PaymentVerificationError("Payment intent does not match the order.")
                record.payment_intent_id = intent
                payment.payment_status = "PAID"
                payment.paid_at = now
            # A completed checkout with a delayed payment remains available to its webhook.
            return False
        if checkout.get("status") != "expired":
            raise PaymentProviderError("Stripe checkout session could not be expired.")

    payment.payment_status = "CANCELLED"
    order.order_status = "CANCELLED"
    order.cancelled_at = now
    order.cancellation_reason = EXPIRY_REASON
    db.session.add(
        OrderStatusHistory(
            order_id=order.id,
            changed_by_user_id=None,
            from_status="PLACED",
            to_status="CANCELLED",
            changed_at=now,
            note=EXPIRY_REASON,
        )
    )
    if trip is not None:
        release_trip_without_remaining_orders(trip, now)
    return True


def _candidates(payment_status: str, order_status: str, cutoff: datetime | None = None):
    last_id = 0
    while True:
        query = (
            db.select(CustomerOrder.id)
            .join(Payment, Payment.order_id == CustomerOrder.id)
            .where(
                CustomerOrder.id > last_id,
                CustomerOrder.order_status == order_status,
                Payment.payment_method == "ONLINE",
                Payment.payment_status == payment_status,
            )
            .order_by(CustomerOrder.id)
            .limit(BATCH_SIZE)
        )
        if cutoff is not None:
            query = query.where(CustomerOrder.placed_at <= cutoff)
        ids = list(db.session.execute(query).scalars())
        db.session.rollback()
        if not ids:
            return
        yield from ids
        last_id = ids[-1]


def cancel_expired_online_orders(now: datetime | None = None) -> int:
    current = now or utc_now()
    cutoff = current - timedelta(minutes=payment_timeout_minutes())
    cancelled = 0
    failures = 0
    for order_id in _candidates("PENDING", "PLACED", cutoff):
        try:
            expired = _expire_order(order_id, current)
            db.session.commit()
            cancelled += int(expired)
        except (PaymentProviderError, PaymentVerificationError, SQLAlchemyError) as error:
            db.session.rollback()
            failures += 1
            current_app.logger.error(
                "Unpaid order %s could not be checked (%s).", order_id, type(error).__name__
            )
    if failures:
        raise PaymentProviderError(f"{failures} unpaid order(s) could not be checked.")
    return cancelled


def retry_cancelled_order_refunds() -> int:
    """Retry refunds for cancelled orders that received a late payment."""
    refunded = 0
    failures = 0
    for order_id in _candidates("PAID", "CANCELLED"):
        try:
            _, order, payment = _lock_order(order_id)
            if (
                order is not None
                and payment is not None
                and order.order_status == "CANCELLED"
                and payment.payment_method == "ONLINE"
                and payment.payment_status == "PAID"
            ):
                record = _lock_stripe_payment(payment.id)
                if record is None:
                    raise PaymentProviderError("Online payment tracking information is missing.")
                _refund(payment, record)
                db.session.commit()
                refunded += 1
            else:
                db.session.rollback()
        except (PaymentProviderError, PaymentVerificationError, SQLAlchemyError) as error:
            db.session.rollback()
            failures += 1
            current_app.logger.error(
                "Refund for order %s could not be completed (%s).",
                order_id,
                type(error).__name__,
            )
    if failures:
        raise PaymentProviderError(f"{failures} refund(s) could not be completed.")
    return refunded
