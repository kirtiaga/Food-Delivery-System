import pytest
from sqlalchemy.dialects import mssql, sqlite
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateIndex

from backend.app import rider
from backend.app.extensions import db
from backend.app.models import CustomerOrder, DeliveryTrip, RiderProfile, TripOrder, User
from backend.app.time_utils import utc_now
from backend.tests.test_rider import _csrf_headers, _login, _setup_trip


def _create_trip(app, source_trip_id, *, status="CLOSED", rider_id=None) -> int:
    now = utc_now()
    with app.app_context():
        source = db.session.get(DeliveryTrip, source_trip_id)
        trip = DeliveryTrip(
            restaurant_id=source.restaurant_id,
            rider_user_id=rider_id,
            delivery_type="SAVER",
            trip_status=status,
            opened_at=now,
            closes_at=now,
            closed_at=now,
        )
        db.session.add(trip)
        db.session.commit()
        return trip.id


@pytest.mark.parametrize("status", ["ASSIGNED", "IN_PROGRESS"])
def test_database_allows_only_one_active_trip_per_rider(app, status):
    rider_id, trip_id, _ = _setup_trip(app)
    _create_trip(app, trip_id, status="ASSIGNED", rider_id=rider_id)

    with pytest.raises(IntegrityError):
        _create_trip(app, trip_id, status=status, rider_id=rider_id)


def test_database_allows_finished_trips_and_active_trips_of_different_riders(app):
    rider_id, trip_id, _ = _setup_trip(app)
    with app.app_context():
        other = User(
            full_name="Other Rider",
            email="other-rider@example.test",
            password_hash="unused",
            role="RIDER",
        )
        db.session.add(other)
        db.session.flush()
        db.session.add(RiderProfile(user_id=other.id, vehicle_type="BICYCLE"))
        db.session.commit()
        other_id = other.id

    for status in ("COMPLETED", "COMPLETED", "CANCELLED", "CANCELLED"):
        _create_trip(app, trip_id, status=status, rider_id=rider_id)
    _create_trip(app, trip_id, status="ASSIGNED")
    _create_trip(app, trip_id, status="ASSIGNED")
    _create_trip(app, trip_id, status="ASSIGNED", rider_id=rider_id)
    _create_trip(app, trip_id, status="IN_PROGRESS", rider_id=other_id)

    with app.app_context():
        assert db.session.execute(db.select(db.func.count(DeliveryTrip.id))).scalar_one() == 9


@pytest.mark.parametrize("dialect", [mssql.dialect(), sqlite.dialect()])
def test_active_rider_index_is_filtered_on_supported_databases(dialect):
    index = next(
        index
        for index in DeliveryTrip.__table__.indexes
        if index.name == "UX_DeliveryTrips_Rider_Active"
    )
    sql = str(CreateIndex(index).compile(dialect=dialect))

    assert "CREATE UNIQUE INDEX" in sql
    assert "RiderUserId IS NOT NULL AND TripStatus IN ('ASSIGNED', 'IN_PROGRESS')" in sql


def test_accepting_trip_returns_conflict_when_database_rejects_second_active_trip(
    client, app, monkeypatch
):
    rider_id, trip_id, _ = _setup_trip(app)
    existing_id = _create_trip(app, trip_id, status="ASSIGNED", rider_id=rider_id)
    with app.app_context():
        db.session.get(RiderProfile, rider_id).is_available = True
        db.session.commit()
    _login(client)

    # Simulate a concurrent assignment that occurred after the application's check.
    monkeypatch.setattr(
        rider, "_release_finished_trips_and_get_active", lambda user_id: (None, False)
    )
    response = client.post(f"/api/trips/{trip_id}/accept", headers=_csrf_headers(client))

    assert response.status_code == 409
    assert response.json == {"error": "This trip could not be accepted. Refresh and try again."}
    with app.app_context():
        trip = db.session.get(DeliveryTrip, trip_id)
        assert trip.trip_status == "CLOSED"
        assert trip.rider_user_id is None
        assert trip.assigned_at is None
        existing = db.session.get(DeliveryTrip, existing_id)
        assert existing.trip_status == "ASSIGNED"
        assert existing.rider_user_id == rider_id
        assert db.session.get(RiderProfile, rider_id).is_available is True


@pytest.mark.parametrize("has_anchor", [True, False])
def test_rider_displays_and_delivers_drops_in_the_same_route_order(client, app, has_anchor):
    rider_id, trip_id, order_ids = _setup_trip(app)
    with app.app_context():
        first = db.session.get(CustomerOrder, order_ids[0])
        second = db.session.get(CustomerOrder, order_ids[1])
        if has_anchor:
            # Equal distances are resolved by the stored drop sequence.
            second.delivery_latitude = first.delivery_latitude
            db.session.get(TripOrder, (trip_id, first.id)).drop_sequence = 3
            db.session.flush()
            db.session.get(TripOrder, (trip_id, second.id)).drop_sequence = 1
            expected = [second.id, first.id]
        else:
            trip = db.session.get(DeliveryTrip, trip_id)
            trip.anchor_latitude = None
            trip.anchor_longitude = None
            expected = [first.id, second.id]
        db.session.get(RiderProfile, rider_id).is_available = True
        db.session.commit()
    _login(client)

    available = client.get("/api/trips/available").json["trips"][0]
    assert [order["id"] for order in available["orders"]] == expected
    assert [order["dropSequence"] for order in available["orders"]] == [1, 2]

    accepted = client.post(f"/api/trips/{trip_id}/accept", headers=_csrf_headers(client))
    assert accepted.status_code == 200
    assert (
        client.post(f"/api/trips/{trip_id}/pickup", headers=_csrf_headers(client)).status_code
        == 200
    )
    current = client.get("/api/trips/current").json["trip"]
    assert [order["id"] for order in current["orders"]] == expected

    wrong = client.post(
        f"/api/trips/{trip_id}/deliver",
        json={"orderId": expected[1]},
        headers=_csrf_headers(client),
    )
    assert wrong.status_code == 409
    for order_id in expected:
        response = client.post(
            f"/api/trips/{trip_id}/deliver",
            json={"orderId": order_id},
            headers=_csrf_headers(client),
        )
        assert response.status_code == 200, response.json
    assert response.json["trip"]["status"] == "COMPLETED"
