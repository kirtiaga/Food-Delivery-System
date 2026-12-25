from datetime import UTC, datetime, timedelta

from backend.app.extensions import db
from backend.app.models import City, DeliveryTrip, Restaurant


def _create_trips(app) -> dict[str, int]:
    now = datetime.now(UTC).replace(tzinfo=None)
    with app.app_context():
        city = City(
            name="Jaipur",
            state_province="Rajasthan",
            country_code="IN",
            is_active=True,
        )
        db.session.add(city)
        db.session.flush()
        restaurant = Restaurant(
            city_id=city.id,
            name="Curry Corner",
            address_text="1 Restaurant Road",
            is_active=True,
        )
        db.session.add(restaurant)
        db.session.flush()

        trips = {
            "expired_saver": DeliveryTrip(
                restaurant_id=restaurant.id,
                delivery_type="SAVER",
                trip_status="OPEN",
                opened_at=now - timedelta(minutes=11),
                closes_at=now - timedelta(seconds=1),
            ),
            "future_saver": DeliveryTrip(
                restaurant_id=restaurant.id,
                delivery_type="SAVER",
                trip_status="OPEN",
                opened_at=now,
                closes_at=now + timedelta(minutes=10),
            ),
            "expired_express": DeliveryTrip(
                restaurant_id=restaurant.id,
                delivery_type="EXPRESS",
                trip_status="OPEN",
                opened_at=now - timedelta(minutes=1),
                closes_at=now - timedelta(seconds=1),
            ),
            "already_closed": DeliveryTrip(
                restaurant_id=restaurant.id,
                delivery_type="SAVER",
                trip_status="CLOSED",
                opened_at=now - timedelta(minutes=11),
                closes_at=now - timedelta(minutes=1),
                closed_at=now - timedelta(minutes=1),
            ),
        }
        db.session.add_all(trips.values())
        db.session.commit()
        return {name: trip.id for name, trip in trips.items()}


def test_cli_closes_only_expired_open_saver_trips_and_is_idempotent(app):
    trip_ids = _create_trips(app)
    with app.app_context():
        expired_at = db.session.get(DeliveryTrip, trip_ids["expired_saver"]).closes_at

    runner = app.test_cli_runner()
    first_run = runner.invoke(args=["close-expired-saver-trips"])

    assert first_run.exit_code == 0, first_run.output
    assert first_run.output.strip() == "Closed 1 expired Saver trip(s)."
    with app.app_context():
        expired_saver = db.session.get(DeliveryTrip, trip_ids["expired_saver"])
        assert expired_saver.trip_status == "CLOSED"
        assert expired_saver.closed_at == expired_at
        assert db.session.get(DeliveryTrip, trip_ids["future_saver"]).trip_status == "OPEN"
        assert db.session.get(DeliveryTrip, trip_ids["expired_express"]).trip_status == "OPEN"
        assert db.session.get(DeliveryTrip, trip_ids["already_closed"]).trip_status == "CLOSED"

    second_run = runner.invoke(args=["close-expired-saver-trips"])

    assert second_run.exit_code == 0, second_run.output
    assert second_run.output.strip() == "Closed 0 expired Saver trip(s)."
