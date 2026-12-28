"""Persist notification emails and retry delivery without blocking user requests."""

import logging
import smtplib
import uuid
from datetime import timedelta

from sqlalchemy import and_, delete, or_, update
from sqlalchemy.orm import Session

from .email_templates import build_email_message, unpack_bodies
from .extensions import db
from .models import EmailOutbox
from .time_utils import utc_now

MAX_ATTEMPTS = 8
LEASE = timedelta(minutes=10)
RETENTION = timedelta(days=30)
BATCH_SIZE = 50
logger = logging.getLogger(__name__)


def save_emails(session: Session, emails: list) -> list[EmailOutbox]:
    now = utc_now()
    rows = [
        EmailOutbox(
            recipient=email.recipient,
            subject=email.subject[:500],
            body=email.body,
            html_body=email.html_body,
            status="PENDING",
            attempts=0,
            created_at=now,
            next_attempt_at=now,
        )
        for email in emails
    ]
    session.add_all(rows)
    session.flush()
    return rows


def _eligible(now):
    return and_(
        EmailOutbox.status.in_(("PENDING", "SENDING")),
        EmailOutbox.next_attempt_at <= now,
    )


def _claim(engine, email_id: int):
    now = utc_now()
    token = uuid.uuid4().hex
    with Session(engine) as session:
        row = session.get(EmailOutbox, email_id)
        if row is None:
            return None
        if row.attempts >= MAX_ATTEMPTS:
            session.execute(
                update(EmailOutbox)
                .where(EmailOutbox.id == email_id, _eligible(now))
                .values(
                    status="FAILED",
                    body="",
                    html_body=None,
                    lock_token=None,
                    last_error="LeaseExpired",
                )
            )
            session.commit()
            return None
        result = session.execute(
            update(EmailOutbox)
            .where(EmailOutbox.id == email_id, _eligible(now))
            .values(
                status="SENDING",
                attempts=EmailOutbox.attempts + 1,
                next_attempt_at=now + LEASE,
                lock_token=token,
            )
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            session.rollback()
            return None
        session.refresh(row)
        claimed = {
            "id": row.id,
            "recipient": row.recipient,
            "subject": row.subject,
            "body": row.body,
            "html_body": row.html_body,
            "attempts": row.attempts,
            "token": token,
        }
        session.commit()
        return claimed


def _finish(engine, claimed: dict, error: Exception | None = None) -> None:
    now = utc_now()
    if error is None:
        values = {
            "status": "SENT",
            "sent_at": now,
            "body": "",
            "html_body": None,
            "lock_token": None,
            "last_error": None,
        }
    else:
        exhausted = claimed["attempts"] >= MAX_ATTEMPTS
        delay = min(60 * (2 ** (claimed["attempts"] - 1)), 3600)
        values = {
            "status": "FAILED" if exhausted else "PENDING",
            "next_attempt_at": now + timedelta(seconds=delay),
            "lock_token": None,
            "last_error": type(error).__name__[:100],
        }
        if exhausted:
            values["body"] = ""
            values["html_body"] = None
    with Session(engine) as session:
        session.execute(
            update(EmailOutbox)
            .where(
                EmailOutbox.id == claimed["id"],
                EmailOutbox.status == "SENDING",
                EmailOutbox.lock_token == claimed["token"],
            )
            .values(**values)
        )
        session.commit()


def deliver_outbox(engine, settings: dict, email_ids: list[int] | None = None) -> int:
    from .email_service import smtp_connection

    if email_ids is None:
        with Session(engine) as session:
            email_ids = list(
                session.execute(
                    db.select(EmailOutbox.id)
                    .where(_eligible(utc_now()))
                    .order_by(EmailOutbox.id)
                    .limit(BATCH_SIZE)
                ).scalars()
            )
    if not email_ids:
        return 0

    sent = 0
    connection = None
    server = None
    current = None
    index = 0
    try:
        while index < len(email_ids):
            current = _claim(engine, email_ids[index])
            index += 1
            if current is None:
                continue
            if server is None:
                connection = smtp_connection(settings)
                server = connection.__enter__()
            try:
                text, html = unpack_bodies(current["body"])
                html = current["html_body"] or html
                message = build_email_message(
                    sender=settings["sender"],
                    recipient=current["recipient"],
                    subject=current["subject"],
                    body=text,
                    html=html,
                )
                server.send_message(message)
            except smtplib.SMTPServerDisconnected:
                raise
            except (smtplib.SMTPException, ValueError) as error:
                logger.error("Notification email could not be sent (%s).", type(error).__name__)
                _finish(engine, current, error)
                current = None
                continue
            _finish(engine, current)
            current = None
            sent += 1
    except (smtplib.SMTPException, OSError, ValueError) as error:
        logger.error("Notification emails could not be sent (%s).", type(error).__name__)
        if current is not None:
            _finish(engine, current, error)
            current = None
        # Record the same connection failure for the remaining messages in this batch.
        for email_id in email_ids[index:]:
            remaining = _claim(engine, email_id)
            if remaining is not None:
                _finish(engine, remaining, error)
    finally:
        if connection is not None and server is not None:
            try:
                connection.__exit__(None, None, None)
            except (smtplib.SMTPException, OSError) as error:
                logger.warning("SMTP connection could not close (%s).", type(error).__name__)
    return sent


def retry_notification_emails() -> int:
    from .email_service import smtp_settings

    settings = smtp_settings()
    if settings is None:
        return 0
    return deliver_outbox(db.engine, settings)


def purge_notification_emails() -> int:
    cutoff = utc_now() - RETENTION
    result = db.session.execute(
        delete(EmailOutbox).where(
            EmailOutbox.created_at < cutoff,
            or_(EmailOutbox.status == "SENT", EmailOutbox.status == "FAILED"),
        )
    )
    db.session.commit()
    return result.rowcount or 0
