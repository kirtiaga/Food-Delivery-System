import logging
import queue
import smtplib
import ssl
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from email.message import EmailMessage
from functools import partial

from flask import current_app, has_app_context
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from .models import CustomerOrder, OrderItem, Payment, Restaurant, User

PENDING_EMAILS = "pending_notification_emails"


@dataclass(frozen=True)
class Email:
    recipient: str
    subject: str
    body: str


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


def _message(user: User, subject: str, paragraphs: list[str], path: str = "/") -> Email:
    body = "\n\n".join(
        [f"Hello {user.full_name},", *paragraphs, f"Open Food Delivery: {frontend_url()}{path}"]
    )
    return Email(
        recipient=user.email,
        subject=" ".join(subject.splitlines()),
        body=body + "\n",
    )


def _enqueue(session: Session, builder: Callable[[Session], list[Email]]) -> None:
    if notification_emails_enabled():
        session.info.setdefault(PENDING_EMAILS, []).append(builder)


def queue_registration_email(session: Session, user: User) -> None:
    if not notification_emails_enabled():
        return
    if user.role == "RIDER":
        subject = "Your Food Delivery rider application was received"
        paragraphs = [
            "Your rider application is awaiting admin approval.",
            "Sign in to upload and submit your verification documents.",
        ]
    elif user.role == "RESTAURANT":
        subject = "Your Food Delivery restaurant application was received"
        paragraphs = [
            "Your restaurant application is awaiting admin approval.",
            "We will email you when an administrator reviews your application.",
        ]
    else:
        subject = "Welcome to Food Delivery"
        paragraphs = [
            "Your account has been created. You can now browse restaurants and order food."
        ]
    email = _message(user, subject, paragraphs)
    _enqueue(session, lambda _: [email])


def queue_application_decision_email(
    session: Session, user: User, *, approved: bool, reason: str | None
) -> None:
    if not notification_emails_enabled():
        return
    kind = "rider" if user.role == "RIDER" else "restaurant"
    if approved:
        subject = f"Your Food Delivery {kind} application was approved"
        paragraphs = [
            f"Your {kind} application has been approved. You can now sign in and use your account."
        ]
    else:
        subject = f"Your Food Delivery {kind} application was rejected"
        paragraphs = [f"Your {kind} application was not approved."]
        if reason:
            paragraphs.append(f"Reason: {reason}")
        if user.role == "RIDER":
            paragraphs.append("Sign in to reopen your application and submit updated documents.")
        else:
            paragraphs.append("You can register again with the same email address to reapply.")
    email = _message(user, subject, paragraphs)
    _enqueue(session, lambda _: [email])


def _order_summary(session: Session, order: CustomerOrder) -> str:
    restaurant = session.execute(
        select(Restaurant.name).where(Restaurant.id == order.restaurant_id)
    ).scalar_one()
    items = session.execute(
        select(OrderItem.item_name_snapshot, OrderItem.quantity, OrderItem.unit_price_snapshot)
        .where(OrderItem.order_id == order.id)
        .order_by(OrderItem.id)
    ).all()
    lines = [f"Restaurant: {restaurant}", "Items:"]
    for name, quantity, price in items:
        lines.append(f"- {quantity} x {name}: INR {quantity * price:.2f}")
    delivery = "Saver" if order.delivery_type == "SAVER" else "Express"
    lines.append(f"Delivery ({delivery}): INR {order.delivery_fee:.2f}")
    total = (
        order.subtotal_amount
        + order.delivery_fee
        + (order.tax_amount or 0)
        - (order.discount_amount or 0)
    )
    lines.append(f"Total: INR {total:.2f}")
    return "\n".join(lines)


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


def _build_order_emails(
    session: Session,
    order_id: int,
    recipient_ids: tuple[int, ...],
    status: str,
    description: str,
) -> list[Email]:
    order = session.get(CustomerOrder, order_id)
    if order is None:
        return []
    users = (
        session.execute(select(User).where(User.id.in_(recipient_ids)).order_by(User.id))
        .scalars()
        .all()
    )
    emails = []
    summary = None
    payment = None
    for user in users:
        if not user.is_active or user.approval_status != "APPROVED":
            continue
        is_customer = user.id == order.customer_user_id
        paragraphs = [f"Order {order.order_number} {description}."]
        if is_customer:
            paragraphs = [f"Your order {order.order_number} {description}."]
            if status == "ASSIGNED":
                paragraphs = [f"A rider has been assigned to your order {order.order_number}."]
            if status in {"PLACED", "DELIVERED", "CANCELLED"}:
                if summary is None:
                    summary = _order_summary(session, order)
                    payment = _payment_description(session, order.id)
                paragraphs.append(summary)
                if payment:
                    paragraphs.append(payment)
            if status == "DELIVERED":
                paragraphs.append("Thank you for ordering with Food Delivery.")
        elif status == "ASSIGNED":
            paragraphs = [f"A rider has been assigned to order {order.order_number}."]
        emails.append(
            _message(
                user,
                f"Food Delivery: order {order.order_number} {description}",
                paragraphs,
                f"/orders/{order.id}" if is_customer else "/",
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
        ),
    )


def _deliver(logger: logging.Logger, settings: dict, emails: list[Email]) -> None:
    try:
        with smtp_connection(settings) as server:
            for email in emails:
                try:
                    message = EmailMessage()
                    message["Subject"] = email.subject
                    message["From"] = settings["sender"]
                    message["To"] = email.recipient
                    message.set_content(email.body)
                    server.send_message(message)
                except smtplib.SMTPServerDisconnected:
                    raise
                except (smtplib.SMTPException, ValueError) as error:
                    logger.error("Notification email could not be sent (%s).", type(error).__name__)
    except (smtplib.SMTPException, OSError, ValueError) as error:
        logger.error("Notification emails could not be sent (%s).", type(error).__name__)


_jobs: queue.Queue = queue.Queue()
_worker_lock = threading.Lock()
_worker: threading.Thread | None = None


def _run_worker() -> None:
    while True:
        logger, settings, emails = _jobs.get()
        try:
            _deliver(logger, settings, emails)
        except Exception as error:
            # Keep the worker alive; exception details may contain private email content.
            logger.error("Notification email worker failed (%s).", type(error).__name__)
        finally:
            _jobs.task_done()


def _dispatch(settings: dict, emails: list[Email]) -> None:
    global _worker
    logger = current_app.logger
    if not current_app.config.get("NOTIFICATION_EMAIL_ASYNC", not current_app.testing):
        _deliver(logger, settings, emails)
        return
    try:
        with _worker_lock:
            if _worker is None or not _worker.is_alive():
                _worker = threading.Thread(
                    target=_run_worker, name="notification-email", daemon=True
                )
                _worker.start()
            _jobs.put((logger, settings, emails))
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
        emails = [email for builder in builders for email in builder(session)]
        session.info[PENDING_EMAILS] = [lambda _, emails=emails: emails]


@event.listens_for(Session, "after_commit")
def send_committed_notification_emails(session: Session) -> None:
    if session.in_nested_transaction():
        return
    builders = session.info.pop(PENDING_EMAILS, None)
    if not builders or not has_app_context():
        return
    settings = smtp_settings()
    if settings is None:
        return
    # Prepared messages are plain snapshots and do not query the database.
    emails = [email for builder in builders for email in builder(session)]
    if emails:
        _dispatch(settings, emails)


@event.listens_for(Session, "after_transaction_end")
def clear_notification_emails(session: Session, transaction) -> None:
    if transaction.parent is None:
        session.info.pop(PENDING_EMAILS, None)
