import logging
import threading
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import dotenv
import pytest
from sqlalchemy.exc import OperationalError

import backend.app
from backend import scheduler
from backend.app.extensions import db
from backend.app.models import AuthRateLimit, DeliveryTrip, RevokedJWT
from backend.tests.test_scheduler_commands import _create_trips


def test_worker_runs_all_maintenance_tasks(app):
    now = datetime.now(UTC).replace(tzinfo=None)
    with app.app_context():
        db.session.add_all(
            [
                RevokedJWT(jti="expired", expires_at=now - timedelta(hours=1)),
                RevokedJWT(jti="active", expires_at=now + timedelta(hours=1)),
            ]
        )
        db.session.commit()

    assert scheduler.run_tasks(app, cleanup=True)

    with app.app_context():
        assert db.session.get(RevokedJWT, "expired") is None
        assert db.session.get(RevokedJWT, "active") is not None


def _add_cleanup_records(app):
    now = datetime.now(UTC).replace(tzinfo=None)
    with app.app_context():
        db.session.add_all(
            [
                RevokedJWT(jti="expired", expires_at=now - timedelta(hours=1)),
                RevokedJWT(jti="active", expires_at=now + timedelta(hours=1)),
                AuthRateLimit(
                    key="expired", window_started_at=now - timedelta(days=30), request_count=1
                ),
                AuthRateLimit(key="active", window_started_at=now, request_count=1),
            ]
        )
        db.session.commit()


@contextmanager
def _unavailable_table(app, table):
    with app.app_context():
        db.session.execute(db.text(f'ALTER TABLE "{table}" RENAME TO "UnavailableTable"'))
        db.session.commit()
    try:
        yield
    finally:
        with app.app_context():
            db.session.execute(db.text(f'ALTER TABLE "UnavailableTable" RENAME TO "{table}"'))
            db.session.commit()


@pytest.mark.parametrize(
    ("table", "failed_command"),
    [
        ("DeliveryTrips", scheduler.CLOSE_COMMAND),
        ("RevokedJWTs", scheduler.CLEANUP_COMMANDS[0]),
        ("AuthRateLimits", scheduler.CLEANUP_COMMANDS[1]),
    ],
)
def test_worker_logs_database_failure_and_continues(app, caplog, table, failed_command):
    trip_ids = _create_trips(app)
    _add_cleanup_records(app)
    with _unavailable_table(app, table):
        with caplog.at_level(logging.INFO, logger=scheduler.__name__):
            assert not scheduler.run_tasks(app, cleanup=True)

    errors = [record for record in caplog.records if record.name == scheduler.__name__]
    errors = [record for record in errors if record.levelno == logging.ERROR]
    assert len(errors) == 1
    assert failed_command in errors[0].getMessage()
    assert errors[0].exc_info is not None
    assert isinstance(errors[0].exc_info[1], OperationalError)
    assert f"no such table: main.{table}" in caplog.text

    with app.app_context():
        trip = db.session.get(DeliveryTrip, trip_ids["expired_saver"])
        assert trip.trip_status == (
            "OPEN" if failed_command == scheduler.CLOSE_COMMAND else "CLOSED"
        )
        jwt_failed = failed_command == scheduler.CLEANUP_COMMANDS[0]
        limits_failed = failed_command == scheduler.CLEANUP_COMMANDS[1]
        assert (db.session.get(RevokedJWT, "expired") is not None) == jwt_failed
        assert (db.session.get(AuthRateLimit, "expired") is not None) == limits_failed

    assert scheduler.run_tasks(app, cleanup=True)
    with app.app_context():
        assert db.session.get(DeliveryTrip, trip_ids["expired_saver"]).trip_status == "CLOSED"
        assert db.session.get(RevokedJWT, "expired") is None
        assert db.session.get(AuthRateLimit, "expired") is None


def test_main_once_runs_all_maintenance_tasks(app, monkeypatch, caplog):
    trip_ids = _create_trips(app)
    _add_cleanup_records(app)
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setattr(backend.app, "create_app", lambda: app)

    with caplog.at_level(logging.INFO, logger=scheduler.__name__):
        assert scheduler.main(["--once"]) == 0

    with app.app_context():
        assert db.session.get(DeliveryTrip, trip_ids["expired_saver"]).trip_status == "CLOSED"
        assert db.session.get(DeliveryTrip, trip_ids["future_saver"]).trip_status == "OPEN"
        assert db.session.get(RevokedJWT, "expired") is None
        assert db.session.get(RevokedJWT, "active") is not None
        assert db.session.get(AuthRateLimit, "expired") is None
        assert db.session.get(AuthRateLimit, "active") is not None
    messages = [record.getMessage() for record in caplog.records]
    assert "Closed 1 expired Saver trip(s)." in messages
    assert "Purged 1 expired JWT revocation records." in messages
    assert "Purged 1 expired authentication rate-limit row(s)." in messages


def test_main_once_returns_failure_when_maintenance_fails(app, monkeypatch):
    _add_cleanup_records(app)
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setattr(backend.app, "create_app", lambda: app)
    with _unavailable_table(app, "RevokedJWTs"):
        assert scheduler.main(["--once"]) == 1

    with app.app_context():
        assert db.session.get(RevokedJWT, "expired") is not None
        assert db.session.get(AuthRateLimit, "expired") is None


def test_worker_without_cleanup_only_closes_expired_trips(app):
    trip_ids = _create_trips(app)
    _add_cleanup_records(app)

    assert scheduler.run_tasks(app, cleanup=False)

    with app.app_context():
        assert db.session.get(DeliveryTrip, trip_ids["expired_saver"]).trip_status == "CLOSED"
        assert db.session.get(RevokedJWT, "expired") is not None
        assert db.session.get(AuthRateLimit, "expired") is not None


def test_worker_schedules_cleanup_less_frequently_and_stops(app, monkeypatch):
    now = [0]
    calls = []
    stop = threading.Event()

    def run(_app, *, cleanup):
        calls.append((now[0], cleanup))
        return True

    def wait(seconds):
        now[0] += seconds
        if now[0] >= 90:
            stop.set()

    monkeypatch.setattr(scheduler, "run_tasks", run)
    monkeypatch.setattr(stop, "wait", wait)
    scheduler.run_scheduler(app, stop, interval=30, cleanup_interval=60, clock=lambda: now[0])

    assert calls == [(0, True), (30, False), (60, True)]


@pytest.mark.parametrize("value", ["0", "-1", "abc"])
def test_worker_rejects_invalid_intervals(value):
    with pytest.raises(SystemExit) as error:
        scheduler.main(["--once", "--interval", value])
    assert error.value.code == 2
