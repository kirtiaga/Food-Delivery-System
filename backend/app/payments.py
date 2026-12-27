import hashlib
import hmac
import json
import re
import time
import uuid
from decimal import Decimal
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from flask import Blueprint, current_app, jsonify, request

from .authorization import customer_required
from .extensions import db
from .models import CustomerOrder, Payment, StripePayment, TripOrder, User
from .order_support import _error
from .time_utils import utc_now
from .trip_matching import lock_trip_for_order

payments_blueprint = Blueprint("payments", __name__)
STRIPE_API_URL = "https://api.stripe.com/v1"
WEBHOOK_TOLERANCE_SECONDS = 300
WEBHOOK_MAX_BYTES = 256 * 1024
PAID_EVENTS = {"checkout.session.completed", "checkout.session.async_payment_succeeded"}


class PaymentProviderError(Exception):
    """A payment provider operation failed and can be retried."""


class PaymentVerificationError(Exception):
    """Stripe reported payment details that do not match the order."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def online_payments_enabled() -> bool:
    return bool(
        str(current_app.config.get("STRIPE_SECRET_KEY") or "").strip()
        and str(current_app.config.get("STRIPE_WEBHOOK_SECRET") or "").strip()
    )


def amount_in_paise(amount: Decimal) -> int:
    value = Decimal(amount) * 100
    if not value.is_finite() or value != value.to_integral_value() or value < 0:
        raise PaymentVerificationError("Invalid payment amount.")
    return int(value)


def _stripe_request(
    method: str,
    path: str,
    data: dict | None = None,
    *,
    idempotency_key: str | None = None,
) -> dict:
    secret = str(current_app.config.get("STRIPE_SECRET_KEY") or "").strip()
    if not secret:
        raise PaymentProviderError("Stripe is not configured.")
    headers = {"Authorization": f"Bearer {secret}", "Accept": "application/json"}
    url = f"{STRIPE_API_URL}{path}"
    body = None
    if method == "GET" and data:
        url += "?" + urlencode(data)
    elif data is not None:
        body = urlencode(data).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    req = Request(url, data=body, headers=headers, method=method)
    try:
        with build_opener(_NoRedirect()).open(req, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        status = error.code
        error.close()
        current_app.logger.warning("Stripe request failed with HTTP status %s.", status)
        raise PaymentProviderError("Stripe request failed.") from None
    except (URLError, OSError, HTTPException, ValueError) as error:
        current_app.logger.warning("Stripe request failed (%s).", type(error).__name__)
        raise PaymentProviderError("Stripe request failed.") from None
    if not isinstance(result, dict):
        raise PaymentProviderError("Stripe returned an invalid response.")
    return result


def _resource_id(value: object, prefix: str) -> str:
    if (
        not isinstance(value, str)
        or not value.startswith(prefix)
        or len(value) > 255
        or re.fullmatch(r"[A-Za-z0-9_]+", value) is None
    ):
        raise PaymentProviderError("Stripe returned an invalid identifier.")
    return value


def lock_payment(order_id: int) -> Payment | None:
    return db.session.execute(
        db.select(Payment)
        .where(Payment.order_id == order_id)
        .with_hint(Payment, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()


def _lock_stripe_payment(payment_id: int) -> StripePayment | None:
    return db.session.execute(
        db.select(StripePayment)
        .where(StripePayment.payment_id == payment_id)
        .with_hint(StripePayment, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()


def unpaid_online_orders(order_ids: list[int]) -> bool:
    if not order_ids:
        return False
    payments = (
        db.session.execute(
            db.select(Payment)
            .where(Payment.order_id.in_(order_ids), Payment.payment_method == "ONLINE")
            .order_by(Payment.order_id)
            .with_hint(Payment, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
            .execution_options(populate_existing=True)
        )
        .scalars()
        .all()
    )
    return any(payment.payment_status != "PAID" for payment in payments)


def trip_has_unpaid_online_orders(trip_id: int) -> bool:
    order_ids = list(
        db.session.execute(
            db.select(CustomerOrder.id)
            .join(TripOrder, TripOrder.order_id == CustomerOrder.id)
            .where(
                TripOrder.trip_id == trip_id,
                CustomerOrder.order_status.in_(
                    ("PLACED", "ACCEPTED", "PREPARING", "PREPARED", "OUT_FOR_DELIVERY")
                ),
            )
            .order_by(CustomerOrder.id)
        ).scalars()
    )
    return unpaid_online_orders(order_ids)


def _frontend_url() -> str:
    return str(current_app.config.get("FRONTEND_URL") or "http://localhost:5173").rstrip("/")


def _new_checkout_attempt(order: CustomerOrder, payment: Payment, record: StripePayment | None):
    base = _frontend_url()
    metadata = {
        "application": "food_delivery_system",
        "order_id": str(order.id),
        "payment_id": str(payment.id),
    }
    key = uuid.uuid4().hex
    metadata["checkout_attempt"] = key
    data = {
        "mode": "payment",
        "success_url": f"{base}/orders/{order.id}?payment=success",
        "cancel_url": f"{base}/orders/{order.id}?payment=cancelled",
        "client_reference_id": str(order.id),
        "line_items[0][quantity]": "1",
        "line_items[0][price_data][currency]": "inr",
        "line_items[0][price_data][unit_amount]": str(amount_in_paise(payment.amount)),
        "line_items[0][price_data][product_data][name]": (
            f"Food delivery order {order.order_number}"
        ),
    }
    for name, value in metadata.items():
        data[f"metadata[{name}]"] = value
        data[f"payment_intent_data[metadata][{name}]"] = value
    if record is None:
        record = StripePayment(payment_id=payment.id)
        db.session.add(record)
    record.checkout_attempt_key = key
    record.checkout_request = json.dumps(data, sort_keys=True)
    record.checkout_session_id = None
    record.checkout_url = None
    return record


def _create_checkout(record: StripePayment) -> dict:
    result = _stripe_request(
        "POST",
        "/checkout/sessions",
        json.loads(record.checkout_request),
        idempotency_key=f"food-delivery-checkout-{record.checkout_attempt_key}",
    )
    session_id = _resource_id(result.get("id"), "cs_")
    record.checkout_session_id = session_id
    url = result.get("url")
    record.checkout_url = url if isinstance(url, str) and len(url) <= 2048 else None
    return result


def _retrieve_checkout(session_id: str) -> dict:
    session_id = _resource_id(session_id, "cs_")
    result = _stripe_request("GET", f"/checkout/sessions/{quote(session_id, safe='')}")
    if result.get("id") != session_id:
        raise PaymentProviderError("Stripe returned a different checkout session.")
    return result


def _payment_intent(checkout: dict) -> str:
    intent = checkout.get("payment_intent")
    if isinstance(intent, dict):
        intent = intent.get("id")
    return _resource_id(intent, "pi_")


def _verify_checkout(order: CustomerOrder, payment: Payment, checkout: dict) -> None:
    amount = checkout.get("amount_total")
    currency = checkout.get("currency")
    if (
        checkout.get("mode") != "payment"
        or type(amount) is not int
        or amount != amount_in_paise(payment.amount)
        or amount != amount_in_paise(order.grand_total)
        or not isinstance(currency, str)
        or currency.lower() != "inr"
        or payment.currency_code != "INR"
        or payment.payment_method != "ONLINE"
    ):
        raise PaymentVerificationError("Payment amount or currency does not match the order.")


def _refund(payment: Payment, record: StripePayment) -> None:
    intent = _resource_id(record.payment_intent_id, "pi_")
    amount = amount_in_paise(payment.amount)

    # Stripe retains idempotency keys for a limited time. Check existing refunds
    # so a retry after a database failure cannot issue another refund.
    existing = _stripe_request("GET", "/refunds", {"payment_intent": intent, "limit": "100"})
    refunds = existing.get("data")
    if not isinstance(refunds, list):
        raise PaymentProviderError("Stripe returned an invalid refund list.")
    refund = None
    for candidate in refunds:
        if not isinstance(candidate, dict):
            raise PaymentProviderError("Stripe returned an invalid refund.")
        if candidate.get("status") in {"succeeded", "pending"}:
            if candidate.get("amount") == amount and candidate.get("currency") == "inr":
                refund = candidate
                break
    if refund is None:
        refund = _stripe_request(
            "POST",
            "/refunds",
            {"payment_intent": intent, "amount": str(amount)},
            idempotency_key=f"food-delivery-refund-{record.checkout_attempt_key}-{intent}",
        )
    if (
        refund.get("status") not in {"succeeded", "pending"}
        or type(refund.get("amount")) is not int
        or refund.get("amount") != amount
        or refund.get("currency") != "inr"
    ):
        raise PaymentProviderError("Stripe did not confirm the refund.")
    refund_intent = refund.get("payment_intent")
    if isinstance(refund_intent, dict):
        refund_intent = refund_intent.get("id")
    if refund_intent != intent:
        raise PaymentProviderError("Stripe returned a refund for a different payment.")
    record.refund_id = _resource_id(refund.get("id"), "re_")
    payment.payment_status = "REFUNDED"
    # The database permits PaidAt only while the payment is PAID.
    payment.paid_at = None


def cancel_order_payment(order: CustomerOrder, payment: Payment | None) -> None:
    if payment is None:
        return
    if payment.payment_method != "ONLINE":
        if payment.payment_status == "PENDING":
            payment.payment_status = "CANCELLED"
        return

    record = _lock_stripe_payment(payment.id)
    if payment.payment_status == "PAID":
        if record is None:
            raise PaymentProviderError("Online payment tracking information is missing.")
        _refund(payment, record)
        return
    if payment.payment_status in {"CANCELLED", "REFUNDED"}:
        return

    if record is not None:
        if record.checkout_session_id:
            checkout = _retrieve_checkout(record.checkout_session_id)
        else:
            # Recover a session if Stripe created it but the local response was lost.
            checkout = _create_checkout(record)

        if checkout.get("status") == "open":
            session_id = _resource_id(checkout.get("id"), "cs_")
            try:
                checkout = _stripe_request(
                    "POST",
                    f"/checkout/sessions/{quote(session_id, safe='')}/expire",
                    {},
                    idempotency_key=f"food-delivery-expire-{record.checkout_attempt_key}",
                )
            except PaymentProviderError:
                # The customer may have completed payment while expiration was requested.
                checkout = _retrieve_checkout(session_id)
                if checkout.get("status") not in {"complete", "expired"}:
                    raise

        if checkout.get("status") == "complete":
            if checkout.get("payment_status") == "paid":
                try:
                    _verify_checkout(order, payment, checkout)
                except PaymentVerificationError:
                    raise PaymentProviderError("Completed payment could not be verified.") from None
                record.payment_intent_id = _payment_intent(checkout)
                _refund(payment, record)
                return
            # A delayed payment may still complete; its webhook will issue the refund.
        elif checkout.get("status") != "expired":
            raise PaymentProviderError("Stripe checkout session could not be expired.")

    payment.payment_status = "CANCELLED"


def _lock_customer_order(order_id: int, customer_id: int):
    owned = db.session.execute(
        db.select(CustomerOrder.id).where(
            CustomerOrder.id == order_id, CustomerOrder.customer_user_id == customer_id
        )
    ).scalar_one_or_none()
    if owned is None:
        return None
    lock_trip_for_order(order_id)
    return db.session.execute(
        db.select(CustomerOrder)
        .where(CustomerOrder.id == order_id, CustomerOrder.customer_user_id == customer_id)
        .with_hint(CustomerOrder, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()


def _checkout_state(order_id: int, customer_id: int):
    order = _lock_customer_order(order_id, customer_id)
    if order is None:
        return None, None, _error("Order not found.", 404)
    payment = lock_payment(order_id)
    if payment is None or payment.payment_method != "ONLINE":
        return None, None, _error("This order does not use online payment.", 409)
    if order.order_status != "PLACED" or payment.payment_status != "PENDING":
        return None, None, _error("This order is not awaiting online payment.", 409)
    if payment.currency_code != "INR" or payment.amount != order.grand_total or payment.amount <= 0:
        return None, None, _error("The order payment amount is invalid.", 409)
    from .payment_expiry import payment_deadline

    if payment_deadline(order) <= utc_now():
        return (
            None,
            None,
            _error(
                "The payment time for this order has expired. "
                "Check the order status before ordering again.",
                409,
            ),
        )
    return order, payment, None


def _provider_unavailable():
    return _error("The payment provider is unavailable. Please try again.", 503)


@payments_blueprint.post("/orders/<int:order_id>/payment")
@customer_required
def create_order_payment(customer: User, order_id: int):
    order, payment, error = _checkout_state(order_id, customer.id)
    if error is not None:
        return error
    if not online_payments_enabled():
        return _error("Online payments are currently unavailable.", 503)

    try:
        record = _lock_stripe_payment(payment.id)
        if record is not None and record.checkout_session_id:
            checkout = _retrieve_checkout(record.checkout_session_id)
            if checkout.get("status") == "open":
                url = checkout.get("url")
                if _valid_checkout_url(url):
                    record.checkout_url = url
                    db.session.commit()
                    return jsonify(url=url), 200
                raise PaymentProviderError("Stripe returned an invalid checkout URL.")
            if checkout.get("status") == "complete":
                return _error(
                    "Checkout has already been completed. Wait for payment confirmation.", 409
                )
            if checkout.get("status") != "expired":
                raise PaymentProviderError("Stripe returned an unknown checkout status.")
            record = _new_checkout_attempt(order, payment, record)
        elif record is None:
            record = _new_checkout_attempt(order, payment, None)

        # Persist the attempt before contacting Stripe so cancellation can recover it.
        db.session.commit()

        order, payment, error = _checkout_state(order_id, customer.id)
        if error is not None:
            return error
        record = _lock_stripe_payment(payment.id)
        if record is None:
            raise PaymentProviderError("Online payment tracking information is missing.")
        if record.checkout_session_id:
            checkout = _retrieve_checkout(record.checkout_session_id)
        else:
            checkout = _create_checkout(record)
        url = checkout.get("url")
        if checkout.get("status") == "expired":
            # Retain the expired session so the next request starts a new attempt.
            db.session.commit()
            return _error("The checkout session expired. Please try again.", 409)
        if checkout.get("status") != "open" or not _valid_checkout_url(url):
            raise PaymentProviderError("Stripe returned an invalid checkout session.")
        db.session.commit()
        return jsonify(url=url), 200
    except PaymentProviderError:
        return _provider_unavailable()
    except PaymentVerificationError:
        return _error("The order payment amount is invalid.", 409)


def _valid_checkout_url(url: object) -> bool:
    if not isinstance(url, str) or not url or len(url) > 2048:
        return False
    parsed = urlsplit(url)
    return parsed.scheme == "https" and bool(parsed.netloc)


def verify_stripe_signature(
    body: bytes, header: str, secret: str, now: float | None = None
) -> bool:
    timestamp = None
    signatures = []
    for part in header.split(","):
        name, separator, value = part.strip().partition("=")
        if not separator:
            continue
        if name == "t":
            if timestamp is not None:
                return False
            timestamp = value
        elif name == "v1":
            signatures.append(value)
    if timestamp is None or not signatures or re.fullmatch(r"[0-9]{1,12}", timestamp) is None:
        return False
    current = time.time() if now is None else now
    if abs(current - int(timestamp)) > WEBHOOK_TOLERANCE_SECONDS:
        return False
    expected = hmac.new(
        secret.encode("utf-8"),
        timestamp.encode("ascii") + b"." + body,
        hashlib.sha256,
    ).hexdigest()
    return any(
        re.fullmatch(r"[0-9a-f]{64}", signature) is not None
        and hmac.compare_digest(expected, signature)
        for signature in signatures
    )


def _find_webhook_order(checkout: dict) -> int | None:
    session_id = checkout.get("id")
    if not isinstance(session_id, str) or not session_id:
        raise PaymentVerificationError("Invalid checkout session.")
    order_id = db.session.execute(
        db.select(Payment.order_id)
        .join(StripePayment, StripePayment.payment_id == Payment.id)
        .where(StripePayment.checkout_session_id == session_id)
    ).scalar_one_or_none()
    if order_id is not None:
        return order_id

    metadata = checkout.get("metadata")
    if not isinstance(metadata, dict) or metadata.get("application") != "food_delivery_system":
        return None
    raw_order = metadata.get("order_id")
    if not isinstance(raw_order, str) or re.fullmatch(r"[0-9]{1,18}", raw_order) is None:
        raise PaymentVerificationError("Invalid checkout metadata.")
    return int(raw_order)


@payments_blueprint.post("/payments/stripe/webhook")
def stripe_webhook():
    if not online_payments_enabled():
        return _error("Online payments are currently unavailable.", 503)
    body = request.get_data(cache=True)
    secret = str(current_app.config["STRIPE_WEBHOOK_SECRET"]).strip()
    if not verify_stripe_signature(body, request.headers.get("Stripe-Signature", ""), secret):
        return _error("Invalid Stripe signature.", 400)
    try:
        event = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        return _error("Invalid Stripe event.", 400)
    if not isinstance(event, dict):
        return _error("Invalid Stripe event.", 400)
    if not isinstance(event.get("type"), str) or event.get("type") not in PAID_EVENTS:
        return jsonify(received=True), 200
    data = event.get("data")
    checkout = data.get("object") if isinstance(data, dict) else None
    if not isinstance(checkout, dict):
        return _error("Invalid Stripe event.", 400)

    try:
        order_id = _find_webhook_order(checkout)
        if order_id is None:
            return jsonify(received=True), 200
        lock_trip_for_order(order_id)
        order = db.session.execute(
            db.select(CustomerOrder)
            .where(CustomerOrder.id == order_id)
            .with_hint(CustomerOrder, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if order is None:
            return _error("Payment order not found.", 404)
        payment = lock_payment(order_id)
        if payment is None:
            return _error("Payment not found.", 404)
        record = _lock_stripe_payment(payment.id)
        if record is None:
            return _error("Payment tracking information not found.", 404)

        session_id = checkout.get("id")
        if not isinstance(session_id, str) or re.fullmatch(r"cs_[A-Za-z0-9_]+", session_id) is None:
            raise PaymentVerificationError("Invalid checkout session.")
        if len(session_id) > 255:
            raise PaymentVerificationError("Invalid checkout session.")
        if record.checkout_session_id != session_id:
            metadata = checkout.get("metadata")
            if (
                record.checkout_session_id is not None
                or not isinstance(metadata, dict)
                or metadata.get("checkout_attempt") != record.checkout_attempt_key
                or metadata.get("payment_id") != str(payment.id)
                or metadata.get("order_id") != str(order.id)
            ):
                raise PaymentVerificationError("Checkout session does not match the order.")

        if checkout.get("payment_status") != "paid":
            return jsonify(received=True), 200

        _verify_checkout(order, payment, checkout)
        intent = checkout.get("payment_intent")
        if isinstance(intent, dict):
            intent = intent.get("id")
        if (
            not isinstance(intent, str)
            or len(intent) > 255
            or re.fullmatch(r"pi_[A-Za-z0-9_]+", intent) is None
        ):
            raise PaymentVerificationError("Invalid payment intent.")
        if record.payment_intent_id is not None and record.payment_intent_id != intent:
            raise PaymentVerificationError("Payment intent does not match the order.")

        if payment.payment_status == "REFUNDED":
            return jsonify(received=True), 200

        record.checkout_session_id = session_id
        record.payment_intent_id = intent
        if order.order_status == "CANCELLED" or payment.payment_status == "CANCELLED":
            try:
                _refund(payment, record)
            except PaymentProviderError:
                # Preserve the received payment so a retry or operator can reconcile it.
                payment.payment_status = "PAID"
                if payment.paid_at is None:
                    payment.paid_at = utc_now()
                db.session.commit()
                return (
                    jsonify(error="The refund could not be completed. Please retry."),
                    503,
                )
        elif payment.payment_status == "PAID":
            return jsonify(received=True), 200
        else:
            payment.payment_status = "PAID"
            payment.paid_at = utc_now()
        db.session.commit()
        return jsonify(received=True), 200
    except PaymentVerificationError as error:
        return _error(str(error), 400)
