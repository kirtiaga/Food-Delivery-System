import queue
import smtplib
import ssl
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import partial

from flask import current_app, has_app_context
from sqlalchemy import event, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .email_templates import render_email
from .models import CustomerOrder, OrderItem, Payment, Restaurant, User

PENDING_EMAILS = "pending_notification_emails"


@dataclass(frozen=True)
class Email:
    recipient: str
    subject: str
    body: str
    html_body: str | None = None


def smtp_settings() -> dict | None:
    config = current_app.config
    host = str(config.get("SMTP_HOST") or "").strip()
    sender = str(config.get("SMTP_FROM") or "").strip()
    username = str(config.get("SMTP_USERNAME") or "")
    password = str(config.get("SMTP_PASSWORD") or "")
    security = str(config.get("SMTP_SECURITY") or "starttls").strip().lower()
    try:
        port = int(config.get("SMTP_PORT") or 587)
    except (TypeError, ValueError):
        return None
    if (
        not host
        or not sender
        or not 1 <= port <= 65535
        or security not in {"starttls", "ssl", "none"}
        or bool(username) != bool(password)
        or "\r" in sender
        or "\n" in sender
    ):
        return None
    return {
        "host": host,
        "port": port,
        "sender": sender,
        "username": username,
        "password": password,
        "security": security,
    }


def frontend_url() -> str:
    return str(current_app.config.get("FRONTEND_URL") or "http://localhost:5173").rstrip("/")


@contextmanager
def smtp_connection(settings: dict) -> Iterator[smtplib.SMTP]:
    context = ssl.create_default_context()
    if settings["security"] == "ssl":
        connection = smtplib.SMTP_SSL(
            settings["host"], settings["port"], timeout=15, context=context
        )
    else:
        connection = smtplib.SMTP(settings["host"], settings["port"], timeout=15)
    with connection as server:
        if settings["security"] == "starttls":
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
        if settings["username"]:
            server.login(settings["username"], settings["password"])
        yield server


def notification_emails_enabled() -> bool:
    return has_app_context() and smtp_settings() is not None


def _email(user: User, subject: str, template: str, path: str = "/", **context) -> Email:
    subject = " ".join(subject.splitlines())
    body, html = render_email(
        template,
        subject=subject,
        preview=subject,
        user_name=user.full_name,
        action_url=f"{frontend_url()}{path}",
        action_label="Open Food Delivery",
        **context,
    )
    return Email(recipient=user.email, subject=subject, body=body, html_body=html)


def _enqueue(session: Session, builder: Callable[[Session], list[Email]]) -> None:
    if notification_emails_enabled():
        session.info.setdefault(PENDING_EMAILS, []).append(builder)


def queue_registration_email(session: Session, user: User) -> None:
    if not notification_emails_enabled():
        return
    if user.role == "RIDER":
        kind = "rider"
        next_step = "Sign in to upload and submit your verification documents."
        email = _email(
            user,
            "Your Food Delivery rider application was received",
            "application_received",
            paragraphs=[
                f"Thank you for applying to Food Delivery as a {kind}.",
                f"Your {kind} application is awaiting admin approval.",
                next_step,
            ],
        )
    elif user.role == "RESTAURANT":
        kind = "restaurant"
        next_step = "We will email you when an administrator reviews your application."
        email = _email(
            user,
            "Your Food Delivery restaurant application was received",
            "application_received",
            paragraphs=[
                f"Thank you for applying to Food Delivery as a {kind}.",
                f"Your {kind} application is awaiting admin approval.",
                next_step,
            ],
        )
    else:
        email = _email(
            user,
            "Welcome to Food Delivery",
            "welcome",
            paragraphs=[
                "Welcome to Food Delivery.",
                "Your account has been created. You can now browse restaurants and order food.",
            ],
        )
    _enqueue(session, lambda _: [email])


def queue_application_decision_email(
    session: Session, user: User, *, approved: bool, reason: str | None
) -> None:
    if not notification_emails_enabled():
        return
    kind = "rider" if user.role == "RIDER" else "restaurant"
    if approved:
        email = _email(
            user,
            f"Your Food Delivery {kind} application was approved",
            "application_decision",
            approved=True,
            paragraphs=[
                (
                    f"Your {kind} application has been approved. "
                    "You can now sign in and use your account."
                )
            ],
        )
    else:
        paragraphs = [f"Your {kind} application was not approved."]
        if reason:
            paragraphs.append(f"Reason: {reason}")
        paragraphs.append(
            "Sign in to reopen your application and submit updated documents."
            if user.role == "RIDER"
            else "You can register again with the same email address to reapply."
        )
        email = _email(
            user,
            f"Your Food Delivery {kind} application was rejected",
            "application_decision",
            approved=False,
            paragraphs=paragraphs,
        )
    _enqueue(session, lambda _: [email])


def _order_summary(session: Session, order: CustomerOrder) -> dict:
    restaurant = session.execute(
        select(Restaurant.name).where(Restaurant.id == order.restaurant_id)
    ).scalar_one()
    items = session.execute(
        select(OrderItem.item_name_snapshot, OrderItem.quantity, OrderItem.unit_price_snapshot)
        .where(OrderItem.order_id == order.id)
        .order_by(OrderItem.id)
    ).all()
    delivery = "Saver" if order.delivery_type == "SAVER" else "Express"
    total = (
        order.subtotal_amount
        + order.delivery_fee
        + (order.tax_amount or 0)
        - (order.discount_amount or 0)
    )
    return {
        "restaurant": restaurant,
        "line_items": [
            {"name": name, "quantity": quantity, "line_total": f"{quantity * price:.2f}"}
            for name, quantity, price in items
        ],
        "delivery_label": f"Delivery ({delivery})",
        "delivery_fee": f"{order.delivery_fee:.2f}",
        "total": f"{total:.2f}",
    }


def _payment_description(session: Session, order_id: int) -> str | None:
    payment = session.execute(
        select(Payment.payment_method, Payment.payment_status, Payment.amount).where(
            Payment.order_id == order_id
        )
    ).first()
    if payment is None:
        return None
    method, status, amount = payment
    if status == "REFUNDED":
        return f"Payment: INR {amount:.2f} refunded."
    if status == "PAID":
        return f"Payment: INR {amount:.2f} paid."
    if status == "CANCELLED":
        return "Payment: cancelled."
    if method == "COD":
        return f"Payment: INR {amount:.2f} to be paid on delivery."
    return f"Payment: INR {amount:.2f} online payment is pending."


ORDER_EMAIL_FORMAT = {
    "PLACED": (
        "Order placed",
        "The restaurant has received your order and will confirm it shortly.",
    ),
    "ACCEPTED": (
        "Accepted",
        "The restaurant accepted your order and will start preparing your food.",
    ),
    "PREPARING": ("Preparing your food", "The kitchen is preparing your food now."),
    "PREPARED": (
        "Ready for pickup",
        "Your food has been prepared and is waiting for the rider to pick it up.",
    ),
    "ASSIGNED": ("Rider assigned", "A rider has been assigned to your order."),
    "OUT_FOR_DELIVERY": (
        "On the way",
        "Your rider has picked up the order and is on the way to you.",
    ),
    "DELIVERED": ("Delivered", "Your order has been delivered."),
    "CANCELLED": ("Cancelled", None),
}


def _order_status_copy(status: str, *, rejected_by_restaurant: bool) -> tuple[str, str | None, str]:
    if rejected_by_restaurant:
        return "Rejected", "The restaurant could not accept this order.", "danger"
    label, detail = ORDER_EMAIL_FORMAT.get(status, ("Order update", None))
    tone = "danger" if status == "CANCELLED" else "success"
    return label, detail, tone


def _build_order_emails(
    session: Session,
    order_id: int,
    recipient_ids: tuple[int, ...],
    status: str,
    description: str,
    rejected_by_restaurant: bool = False,
) -> list[Email]:
    order = session.get(CustomerOrder, order_id)
    if order is None:
        return []
    users = (
        session.execute(select(User).where(User.id.in_(recipient_ids)).order_by(User.id))
        .scalars()
        .all()
    )
    summary = _order_summary(session, order)
    payment = _payment_description(session, order.id)
    status_label, detail, status_tone = _order_status_copy(
        status, rejected_by_restaurant=rejected_by_restaurant
    )
    emails = []
    for user in users:
        if not user.is_active or user.approval_status != "APPROVED":
            continue
        is_customer = user.id == order.customer_user_id
        intro = f"Order {order.order_number} {description}."
        closing = None
        if is_customer:
            intro = f"Your order {order.order_number} {description}."
            if status == "ASSIGNED":
                intro = f"A rider has been assigned to your order {order.order_number}."
            if status == "DELIVERED":
                closing = "Thank you for ordering with Food Delivery."
        elif status == "ASSIGNED":
            intro = f"A rider has been assigned to order {order.order_number}."
        emails.append(
            _email(
                user,
                f"Food Delivery: order {order.order_number} {description}",
                "order_update",
                f"/orders/{order.id}" if is_customer else "/",
                intro=intro,
                status_label=status_label,
                status_tone=status_tone,
                detail=detail if is_customer else None,
                order_number=order.order_number,
                summary=summary if is_customer else None,
                payment=payment if is_customer else None,
                closing=closing,
            )
        )
    return emails


def queue_order_emails(
    session: Session,
    *,
    order_id: int,
    customer_id: int,
    recipient_ids: set[int],
    status: str,
    description: str,
    rider_id: int | None,
    rejected_by_restaurant: bool = False,
) -> None:
    if not notification_emails_enabled():
        return
    selected = {customer_id}
    for user_id in recipient_ids - {customer_id}:
        if user_id == rider_id:
            if status in {"ASSIGNED", "CANCELLED"}:
                selected.add(user_id)
        elif status == "PLACED" or (status == "CANCELLED" and not rejected_by_restaurant):
            selected.add(user_id)
    _enqueue(
        session,
        partial(
            _build_order_emails,
            order_id=order_id,
            recipient_ids=tuple(sorted(selected)),
            status=status,
            description=description,
            rejected_by_restaurant=rejected_by_restaurant,
        ),
    )


PERSISTED_EMAILS = "persisted_notification_emails"

_jobs: queue.Queue = queue.Queue()
_worker_lock = threading.Lock()
_worker: threading.Thread | None = None


def _run_worker() -> None:
    while True:
        logger, engine, settings, email_ids = _jobs.get()
        try:
            from .email_outbox import deliver_outbox

            deliver_outbox(engine, settings, email_ids)
        except Exception as error:
            # Persisted messages remain available for the maintenance worker.
            logger.error("Notification email worker failed (%s).", type(error).__name__)
        finally:
            _jobs.task_done()


def _dispatch(engine, settings: dict, email_ids: list[int]) -> None:
    global _worker
    from .email_outbox import deliver_outbox

    logger = current_app.logger
    if not current_app.config.get("NOTIFICATION_EMAIL_ASYNC", not current_app.testing):
        try:
            deliver_outbox(engine, settings, email_ids)
        except SQLAlchemyError as error:
            logger.error("Notification email worker failed (%s).", type(error).__name__)
        return
    try:
        with _worker_lock:
            if _worker is None or not _worker.is_alive():
                _worker = threading.Thread(
                    target=_run_worker, name="notification-email", daemon=True
                )
                _worker.start()
            _jobs.put((logger, engine, settings, email_ids))
    except RuntimeError as error:
        logger.error("Notification email worker could not start (%s).", type(error).__name__)


@event.listens_for(Session, "before_commit")
def prepare_notification_emails(session: Session) -> None:
    if session.in_nested_transaction() or not notification_emails_enabled():
        return
    # Flush so that order notifications created by this commit are included.
    session.flush()
    builders = session.info.get(PENDING_EMAILS)
    if builders:
        from .email_outbox import save_emails

        emails = [email for builder in builders for email in builder(session)]
        rows = save_emails(session, emails)
        session.info.setdefault(PERSISTED_EMAILS, []).extend(row.id for row in rows)
        session.info.pop(PENDING_EMAILS, None)


@event.listens_for(Session, "after_commit")
def send_committed_notification_emails(session: Session) -> None:
    if session.in_nested_transaction():
        return
    email_ids = session.info.pop(PERSISTED_EMAILS, None)
    if not email_ids or not has_app_context():
        return
    settings = smtp_settings()
    if settings is None:
        return
    from .extensions import db

    _dispatch(db.engine, settings, email_ids)


@event.listens_for(Session, "after_transaction_end")
def clear_notification_emails(session: Session, transaction) -> None:
    if transaction.parent is None:
        session.info.pop(PENDING_EMAILS, None)
        session.info.pop(PERSISTED_EMAILS, None)
