from flask import Blueprint, Response, current_app, jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .extensions import db

health_blueprint = Blueprint("health", __name__)


@health_blueprint.get("/health")
def health_check() -> tuple[Response, int]:
    try:
        db.session.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        current_app.logger.error("Database health check failed (%s)", type(error).__name__)
        return jsonify({"status": "unavailable"}), 503

    return jsonify({"status": "ok"}), 200
