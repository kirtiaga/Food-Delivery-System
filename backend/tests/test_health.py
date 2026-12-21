import pytest
from sqlalchemy.exc import OperationalError

from backend.app import create_app
from backend.app.extensions import db


@pytest.fixture
def client():
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
        }
    )
    return app.test_client()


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
