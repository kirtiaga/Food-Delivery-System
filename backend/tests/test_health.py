import pytest
from sqlalchemy.exc import OperationalError

from backend.app import create_app
from backend.app.extensions import db


def test_health_check_reports_database_is_available(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_health_check_reports_database_failure(client, monkeypatch):
    def fail_query(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, RuntimeError("database unavailable"))

    monkeypatch.setattr(db.session, "execute", fail_query)

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json == {"status": "unavailable"}


def test_application_requires_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        create_app()


def test_application_requires_jwt_secret(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)

    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        create_app()


def test_cookie_security_defaults_to_secure(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.setenv("JWT_SECRET_KEY", "a-test-secret-key-that-is-at-least-32-bytes")
    monkeypatch.delenv("JWT_COOKIE_SECURE", raising=False)

    app = create_app()

    assert app.config["JWT_COOKIE_SECURE"] is True


def test_cookie_security_rejects_invalid_environment_value(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.setenv("JWT_SECRET_KEY", "a-test-secret-key-that-is-at-least-32-bytes")
    monkeypatch.setenv("JWT_COOKIE_SECURE", "sometimes")

    with pytest.raises(RuntimeError, match="JWT_COOKIE_SECURE"):
        create_app()
