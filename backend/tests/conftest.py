import pytest

from backend.app import create_app
from backend.app.extensions import db


@pytest.fixture
def app():
    application = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "SQLALCHEMY_ENGINE_OPTIONS": {
                "execution_options": {"schema_translate_map": {"dbo": None}}
            },
            "JWT_SECRET_KEY": "test-secret-key-long-enough-for-hs256-tests",
            "JWT_COOKIE_SECURE": False,
            "SMTP_HOST": "",
            "SMTP_FROM": "",
            "GEOCODING_URL": "",
            "GOOGLE_MAPS_SERVER_API_KEY": "",
            "GOOGLE_MAPS_BROWSER_API_KEY": "",
        }
    )
    with application.app_context():
        db.create_all()

    yield application

    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()
