import re
from datetime import datetime
from pathlib import Path

import pytest

from backend.app.customer_orders import _parse_review
from backend.app.delivery_estimates import estimated_delivery
from backend.app.extensions import db
from backend.app.models import MAX_COMMENT_LENGTH, CustomerOrder, DeliveryTrip
from backend.app.operations_validation import menu_item_updates
from backend.app.time_utils import iso_utc, utc_now
from backend.app.trip_matching import release_trip_without_remaining_orders
from backend.app.validation import utf16_length
from backend.tests.test_rider import _csrf_headers, _login, _setup_trip

DATABASE_TESTS = Path(__file__).resolve().parents[2] / "database" / "tests"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("", 0),
        ("abc", 3),
        ("é", 1),
        ("😀", 2),
        ("a😀é", 4),
        ("\ud800", None),
        ("a\udfff", None),
    ],
)
def test_utf16_length_counts_code_units_and_rejects_invalid_unicode(value, expected):
    assert utf16_length(value) == expected


@pytest.mark.parametrize("invalid", ["\ud800", "\udfff"])
def test_reviews_and_menu_updates_reject_invalid_unicode(invalid):
    with pytest.raises(ValueError, match="Review comment must contain valid Unicode text."):
        _parse_review({"rating": 5, "comment": f"Good{invalid}"})

    assert menu_item_updates({"name": f"Dish{invalid}"}) == (
        None,
        "Menu item name must be between 1 and 150 characters.",
    )
    assert menu_item_updates({"description": f"Dish{invalid}"}) == (
        None,
        "Menu item description must be 500 characters or fewer.",
    )


def test_reviews_and_menu_updates_enforce_utf16_length_limits():
    comment = "😀" * (MAX_COMMENT_LENGTH // 2)
    assert _parse_review({"rating": 5, "comment": f"  {comment}  "}) == (5, comment)
    assert _parse_review({"rating": 5, "comment": None}) == (5, "")
    with pytest.raises(ValueError, match="characters or fewer"):
        _parse_review({"rating": 5, "comment": comment + "a"})

    assert menu_item_updates({"name": "😀" * 75, "description": "😀" * 250}) == (
        {"name": "😀" * 75, "description": "😀" * 250},
        None,
    )
    assert menu_item_updates({"name": "😀" * 75 + "a"})[0] is None
    assert menu_item_updates({"description": "😀" * 250 + "a"})[0] is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, None),
        (datetime(2026, 1, 2, 3, 4, 5), "2026-01-02T03:04:05Z"),
        (datetime(2026, 1, 2, 3, 4, 5, 123456), "2026-01-02T03:04:05.123456Z"),
    ],
)
def test_iso_utc_serializes_timestamps_and_preserves_missing_values(value, expected):
    assert iso_utc(value) == expected


def test_delivery_estimate_uses_utc_timestamps():
    order = CustomerOrder(
        order_status="PLACED",
        delivery_type="EXPRESS",
        placed_at=datetime(2026, 1, 2, 3, 0, 0),
    )
    assert estimated_delivery(order) == {
        "from": "2026-01-02T03:30:00Z",
        "to": "2026-01-02T03:45:00Z",
    }


@pytest.mark.parametrize(
    "status",
    ["PLACED", "ACCEPTED", "PREPARING", "PREPARED", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"],
)
def test_rider_and_trip_release_agree_on_active_orders(client, app, status):
    rider_id, trip_id, order_ids = _setup_trip(app)
    with app.app_context():
        for order_id in order_ids:
            db.session.get(CustomerOrder, order_id).order_status = status
        db.session.commit()

    _login(client)
    client.put("/api/rider/availability", json={"available": True}, headers=_csrf_headers(client))
    available = client.get("/api/trips/available").json["trips"]
    active = status in {"PLACED", "ACCEPTED", "PREPARING", "PREPARED", "OUT_FOR_DELIVERY"}
    assert [trip["id"] for trip in available] == ([trip_id] if status == "PREPARED" else [])

    with app.app_context():
        trip = db.session.get(DeliveryTrip, trip_id)
        trip.trip_status = "ASSIGNED"
        trip.rider_user_id = rider_id
        db.session.commit()
        assert release_trip_without_remaining_orders(trip, utc_now()) is (not active)
        expected = "ASSIGNED"
        if status == "DELIVERED":
            expected = "COMPLETED"
        elif status == "CANCELLED":
            expected = "CANCELLED"
        assert trip.trip_status == expected
        db.session.rollback()


@pytest.mark.parametrize("script", sorted(DATABASE_TESTS.glob("*.sql")), ids=lambda path: path.name)
def test_database_scripts_enable_quoted_identifiers_before_writing_tables(script):
    sql = script.read_text(encoding="utf-8-sig")
    writes = re.search(
        r"\b(?:INSERT\s+(?:INTO\s+)?|UPDATE\s+|DELETE\s+(?:FROM\s+)?|MERGE\s+(?:INTO\s+)?)"
        r"(?:dbo\.|\[dbo\]\.)",
        sql,
        flags=re.IGNORECASE,
    )
    if writes is None:
        return
    setting = re.search(r"\bSET\s+QUOTED_IDENTIFIER\s+ON\s*;", sql, flags=re.IGNORECASE)
    assert setting is not None, f"{script.name} must enable QUOTED_IDENTIFIER"
    assert setting.start() < writes.start()
    procedure = re.search(r"\bCREATE\s+(?:OR\s+ALTER\s+)?PROC(?:EDURE)?\b", sql, re.IGNORECASE)
    if procedure is not None:
        assert setting.start() < procedure.start()
