import threading
from datetime import UTC, datetime, timedelta

import click
import pytest

from backend import scheduler
from backend.app.extensions import db
from backend.app.models import RevokedJWT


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


def test_worker_continues_after_a_failed_task(app):
    completed = []

    @click.command(scheduler.CLOSE_COMMAND)
    def fail():
        raise click.ClickException("Database unavailable.")

    @click.command(scheduler.CLEANUP_COMMANDS[1])
    def record():
        completed.append(True)

    app.cli.commands[scheduler.CLOSE_COMMAND] = fail
    app.cli.commands[scheduler.CLEANUP_COMMANDS[1]] = record

    assert not scheduler.run_tasks(app, cleanup=True)
    assert completed == [True]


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
