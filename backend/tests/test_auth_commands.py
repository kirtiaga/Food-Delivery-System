from datetime import UTC, datetime, timedelta

from backend.app.extensions import db
from backend.app.models import AuthRateLimit


def test_purge_expired_auth_rate_limits_uses_longest_configured_window(app):
    app.config["AUTH_RATE_LIMITS"] = {"login": (5, 30), "register": (10, 60)}
    now = datetime.now(UTC).replace(tzinfo=None)
    with app.app_context():
        db.session.add_all(
            [
                AuthRateLimit(
                    key="expired-login-key",
                    window_started_at=now - timedelta(seconds=61),
                    request_count=5,
                ),
                AuthRateLimit(
                    key="active-register-key",
                    window_started_at=now - timedelta(seconds=59),
                    request_count=2,
                ),
            ]
        )
        db.session.commit()

    result = app.test_cli_runner().invoke(args=["purge-expired-auth-rate-limits"])

    assert result.exit_code == 0, result.output
    assert "Purged 1 expired authentication rate-limit row(s)." in result.output
    with app.app_context():
        assert db.session.get(AuthRateLimit, "expired-login-key") is None
        assert db.session.get(AuthRateLimit, "active-register-key") is not None


def test_purge_expired_auth_rate_limits_is_idempotent(app):
    app.config["AUTH_RATE_LIMITS"] = {"login": (5, 30), "register": (10, 60)}
    result = app.test_cli_runner().invoke(args=["purge-expired-auth-rate-limits"])

    assert result.exit_code == 0, result.output
    assert "Purged 0 expired authentication rate-limit row(s)." in result.output
