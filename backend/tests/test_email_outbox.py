import smtplib
from datetime import timedelta

import pytest

from backend import scheduler
from backend.app import email_outbox, email_service
from backend.app.extensions import db
from backend.app.models import EmailOutbox
from backend.app.time_utils import utc_now
from backend.tests.test_delivery_workflow_improvements import world as world
from backend.tests.test_email_notifications import smtp as smtp


def rows(app):
    with app.app_context():
        return [
            {
                "id": row.id,
                "status": row.status,
                "attempts": row.attempts,
                "body": row.body,
                "html": row.html_body,
                "next": row.next_attempt_at,
                "error": row.last_error,
            }
            for row in db.session.execute(db.select(EmailOutbox).order_by(EmailOutbox.id)).scalars()
        ]


def make_due(app):
    with app.app_context():
        for row in db.session.execute(db.select(EmailOutbox)).scalars():
            row.next_attempt_at = utc_now() - timedelta(seconds=1)
        db.session.commit()


def test_failed_order_email_is_persisted_and_retried_once(world, smtp, caplog):
    app = world["app"]
    messages, server = smtp
    server.send_message.side_effect = smtplib.SMTPServerDisconnected("private details")
    order_id = world["place"]()

    failed = rows(app)
    assert failed
    assert all(row["status"] == "PENDING" and row["attempts"] == 1 for row in failed)
    assert all(row["body"] and row["error"] == "SMTPServerDisconnected" for row in failed)
    assert all(not row["body"].startswith("{") for row in failed)
    assert all(row["html"] and "<" in row["html"] for row in failed)
    assert "private details" not in caplog.text
    assert world["customer"].get(f"/api/orders/{order_id}").status_code == 200

    with app.app_context():
        assert email_outbox.retry_notification_emails() == 0

    server.send_message.side_effect = lambda message: messages.append(message)
    make_due(app)
    assert scheduler.run_tasks(app, cleanup=False)
    assert len(messages) == len(failed)
    sent = rows(app)
    assert all(row["status"] == "SENT" and row["body"] == "" for row in sent)
    assert all(row["attempts"] == 2 for row in sent)

    with app.app_context():
        assert email_outbox.retry_notification_emails() == 0
    assert len(messages) == len(failed)


def test_outbox_rolls_back_with_transaction(app, smtp):
    messages, _ = smtp
    with app.app_context():
        email_service._enqueue(
            db.session,
            lambda _: [email_service.Email("a@example.test", "Subject", "Body")],
        )
        email_service.prepare_notification_emails(db.session())
        assert db.session.execute(db.select(EmailOutbox)).scalars().first() is not None
        db.session.rollback()
    assert rows(app) == []
    assert messages == []


def test_claimed_email_is_recovered_after_worker_stops(app, smtp):
    messages, _ = smtp
    with app.app_context():
        saved = email_outbox.save_emails(
            db.session, [email_service.Email("a@example.test", "Subject", "Body")]
        )
        email_id = saved[0].id
        db.session.commit()
        claimed = email_outbox._claim(db.engine, email_id)
        assert claimed is not None
        assert email_outbox._claim(db.engine, email_id) is None
        assert email_outbox.retry_notification_emails() == 0

    make_due(app)
    with app.app_context():
        assert email_outbox.retry_notification_emails() == 1
        # A stale worker cannot overwrite the result of the worker that recovered the email.
        email_outbox._finish(db.engine, claimed, OSError("stale"))
    assert len(messages) == 1
    assert rows(app)[0]["status"] == "SENT"


def test_email_stops_retrying_after_maximum_attempts(app, smtp):
    messages, server = smtp
    server.send_message.side_effect = smtplib.SMTPRecipientsRefused({})
    with app.app_context():
        email_outbox.save_emails(
            db.session, [email_service.Email("a@example.test", "Subject", "Private body")]
        )
        db.session.commit()

    for attempt in range(1, email_outbox.MAX_ATTEMPTS + 1):
        make_due(app)
        with app.app_context():
            assert email_outbox.retry_notification_emails() == 0
        assert rows(app)[0]["attempts"] == attempt

    final = rows(app)[0]
    assert final["status"] == "FAILED"
    assert final["body"] == ""
    make_due(app)
    with app.app_context():
        assert email_outbox.retry_notification_emails() == 0
    assert messages == []


def test_disabled_smtp_retains_pending_email_and_cleanup_removes_old_completed_rows(app, smtp):
    messages, _ = smtp
    now = utc_now()
    with app.app_context():
        for state, age in [
            ("SENT", 31),
            ("FAILED", 31),
            ("SENT", 1),
            ("PENDING", 31),
        ]:
            db.session.add(
                EmailOutbox(
                    recipient="a@example.test",
                    subject=state,
                    body="" if state != "PENDING" else "Body",
                    status=state,
                    attempts=0,
                    created_at=now - timedelta(days=age),
                    next_attempt_at=now,
                )
            )
        db.session.commit()
        app.config["SMTP_HOST"] = ""
        assert email_outbox.retry_notification_emails() == 0
        assert email_outbox.purge_notification_emails() == 2

    assert [row["status"] for row in rows(app)] == ["SENT", "PENDING"]
    assert messages == []

    app.config["SMTP_HOST"] = "smtp.example.test"
    result = app.test_cli_runner().invoke(args=["retry-notification-emails"])
    assert result.exit_code == 0, result.output
    assert len(messages) == 1


@pytest.mark.parametrize(
    "command",
    [
        "cancel-expired-online-orders",
        "retry-cancelled-order-refunds",
        "retry-notification-emails",
        "purge-notification-emails",
        "purge-expired-geocoding-cache",
    ],
)
def test_new_maintenance_commands_run(app, command):
    result = app.test_cli_runner().invoke(args=[command])
    assert result.exit_code == 0, result.output
