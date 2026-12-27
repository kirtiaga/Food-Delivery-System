from datetime import UTC, datetime
from decimal import Decimal

import pytest
from flask_jwt_extended import create_access_token
from sqlalchemy import true
from sqlalchemy.dialects import mssql
from sqlalchemy.schema import CreateIndex
from werkzeug.security import generate_password_hash

from backend.app.extensions import db
from backend.app.models import (
    City,
    CustomerOrder,
    CustomerReview,
    MenuItem,
    Restaurant,
    User,
)


def _create_user(app, *, role="CUSTOMER", approval_status="APPROVED", is_active=True):
    with app.app_context():
        user = User(
            full_name=f"Test {role.title()}",
            email=f"{role.lower()}-{approval_status.lower()}@example.com",
            password_hash=generate_password_hash("correct-horse-7"),
            role=role,
            approval_status=approval_status,
            is_active=is_active,
        )
        db.session.add(user)
        db.session.commit()
        return user.id


def _login(client, *, role="CUSTOMER"):
    response = client.post(
        "/api/auth/login",
        json={
            "email": f"{role.lower()}-approved@example.com",
            "password": "correct-horse-7",
        },
    )
    assert response.status_code == 200


def _create_restaurant(app, name, *, city_active=True, restaurant_active=True):
    with app.app_context():
        city = City(
            name=f"{name} City",
            state_province="Karnataka",
            country_code="IN",
            is_active=city_active,
        )
        db.session.add(city)
        db.session.flush()
        restaurant = Restaurant(
            city_id=city.id,
            name=name,
            address_text=f"1 {name} Road",
            is_active=restaurant_active,
        )
        db.session.add(restaurant)
        db.session.commit()
        return restaurant.id


def _add_restaurant_review(app, customer_id, restaurant_id, rating, suffix):
    with app.app_context():
        order = CustomerOrder(
            order_number=f"RATING-TEST-{suffix}",
            customer_user_id=customer_id,
            restaurant_id=restaurant_id,
            delivery_type="EXPRESS",
            order_status="DELIVERED",
            subtotal_amount=Decimal("100.00"),
            delivery_fee=Decimal("40.00"),
            tax_amount=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            delivery_address_snapshot="1 Test Road",
            delivery_city_snapshot="Test City",
            delivery_latitude=Decimal("12.000000"),
            delivery_longitude=Decimal("77.000000"),
            placed_at=datetime.now(UTC).replace(tzinfo=None),
        )
        db.session.add(order)
        db.session.flush()
        db.session.add(
            CustomerReview(
                order_id=order.id,
                customer_user_id=customer_id,
                restaurant_id=restaurant_id,
                rating=rating,
            )
        )
        db.session.commit()


def test_customer_can_page_through_active_restaurants(client, app):
    _create_user(app)
    _login(client)
    _create_restaurant(app, "Curry Corner")
    _create_restaurant(app, "Green Bowl")
    _create_restaurant(app, "Inactive Restaurant", restaurant_active=False)
    _create_restaurant(app, "Inactive City Restaurant", city_active=False)

    first_page = client.get("/api/restaurants?limit=1")
    second_page = client.get("/api/restaurants?limit=1&offset=1")
    last_page = client.get("/api/restaurants?limit=1&offset=2")

    assert first_page.status_code == 200
    assert first_page.headers["Cache-Control"] == "no-store"
    assert first_page.json["restaurants"][0]["name"] == "Curry Corner"
    assert first_page.json["restaurants"][0]["city"] == "Curry Corner City"
    assert first_page.json["pagination"] == {"limit": 1, "offset": 0, "hasMore": True}
    assert second_page.json["restaurants"][0]["name"] == "Green Bowl"
    assert second_page.json["pagination"]["hasMore"] is False
    assert last_page.json["restaurants"] == []

    city_page = client.get(
        "/api/restaurants",
        query_string={"city": "curry corner city", "limit": 1},
    )

    assert [restaurant["name"] for restaurant in city_page.json["restaurants"]] == [
        "Curry Corner"
    ]
    assert city_page.json["pagination"]["hasMore"] is False


def test_restaurant_list_includes_current_rating_averages_and_review_counts(
    client, app
):
    customer_id = _create_user(app)
    _login(client)
    curry_corner_id = _create_restaurant(app, "Curry Corner")
    green_bowl_id = _create_restaurant(app, "Green Bowl")
    new_cafe_id = _create_restaurant(app, "New Cafe")
    _add_restaurant_review(app, customer_id, curry_corner_id, 5, "curry-1")
    _add_restaurant_review(app, customer_id, curry_corner_id, 4, "curry-2")
    _add_restaurant_review(app, customer_id, green_bowl_id, 3, "green-1")

    response = client.get("/api/restaurants")

    assert response.status_code == 200
    summaries = {
        restaurant["id"]: restaurant for restaurant in response.json["restaurants"]
    }
    assert summaries[curry_corner_id]["averageRating"] == "4.50"
    assert summaries[curry_corner_id]["reviewCount"] == 2
    assert summaries[green_bowl_id]["averageRating"] == "3.00"
    assert summaries[green_bowl_id]["reviewCount"] == 1
    assert summaries[new_cafe_id]["averageRating"] is None
    assert summaries[new_cafe_id]["reviewCount"] == 0


def test_customer_review_restaurant_index_compiles_for_sql_server():
    index = next(
        index
        for index in CustomerReview.__table__.indexes
        if index.name == "IX_CustomerReviews_RestaurantId"
    )
    sql = " ".join(str(CreateIndex(index).compile(dialect=mssql.dialect())).split())

    assert sql == (
        "CREATE INDEX [IX_CustomerReviews_RestaurantId] "
        "ON dbo.[CustomerReviews] ([RestaurantId]) INCLUDE ([Rating])"
    )


def test_catalog_active_filters_compile_for_sql_server_bit_columns():
    statement = (
        db.select(Restaurant, City, MenuItem)
        .join(City, Restaurant.city_id == City.id)
        .join(MenuItem, MenuItem.restaurant_id == Restaurant.id)
        .where(
            Restaurant.is_active == true(),
            City.is_active == true(),
            MenuItem.is_active == true(),
        )
    )

    sql = str(statement.compile(dialect=mssql.dialect()))

    assert sql.count("= 1") == 3
    assert " IS 1" not in sql


@pytest.mark.parametrize(
    "query",
    ["?limit=0", "?limit=101", "?offset=-1", "?limit=invalid", "?offset=invalid"],
)
def test_restaurant_list_rejects_invalid_pagination(client, app, query):
    _create_user(app)
    _login(client)

    response = client.get(f"/api/restaurants{query}")

    assert response.status_code == 400
    assert response.json["error"]


def test_restaurant_list_rejects_city_filter_longer_than_schema_limit(client, app):
    _create_user(app)
    _login(client)

    response = client.get("/api/restaurants", query_string={"city": "x" * 101})

    assert response.status_code == 400
    assert "City" in response.json["error"]


def test_only_customers_can_browse_and_unapproved_users_are_rejected(client, app):
    _create_user(app, role="RESTAURANT")
    _create_user(app, role="CUSTOMER", approval_status="PENDING", is_active=False)

    assert client.get("/api/restaurants").status_code == 401

    _login(client, role="RESTAURANT")
    assert client.get("/api/restaurants").status_code == 403

    with app.app_context():
        pending_user = db.session.execute(
            db.select(User).where(User.approval_status == "PENDING")
        ).scalar_one()
        token = create_access_token(identity=str(pending_user.id))
    client.set_cookie("access_token_cookie", token)

    response = client.get("/api/restaurants")

    assert response.status_code == 401
    assert client.get("/api/restaurants/999/menu").status_code == 401


def test_customer_menu_includes_active_items_and_availability(client, app):
    _create_user(app)
    _login(client)
    restaurant_id = _create_restaurant(app, "Curry Corner")
    with app.app_context():
        db.session.add_all(
            [
                MenuItem(
                    restaurant_id=restaurant_id,
                    name="Paneer Bowl",
                    description="Fresh paneer with rice",
                    current_price=Decimal("240.00"),
                    is_available=True,
                ),
                MenuItem(
                    restaurant_id=restaurant_id,
                    name="Sold Out Dosa",
                    current_price=Decimal("90.00"),
                    is_available=False,
                ),
                MenuItem(
                    restaurant_id=restaurant_id,
                    name="Archived Item",
                    current_price=Decimal("50.00"),
                    is_active=False,
                ),
            ]
        )
        db.session.commit()

    response = client.get(f"/api/restaurants/{restaurant_id}/menu")

    assert response.status_code == 200
    assert response.json["restaurant"]["name"] == "Curry Corner"
    assert "averageRating" not in response.json["restaurant"]
    assert "reviewCount" not in response.json["restaurant"]
    assert [item["name"] for item in response.json["items"]] == [
        "Paneer Bowl",
        "Sold Out Dosa",
    ]
    assert response.json["items"][0]["description"] == "Fresh paneer with rice"
    assert response.json["items"][0]["price"] == "240.00"
    assert response.json["items"][0]["available"] is True
    assert response.json["items"][1]["price"] == "90.00"
    assert response.json["items"][1]["available"] is False


def test_menu_is_not_exposed_for_missing_or_inactive_restaurants(client, app):
    _create_user(app)
    _login(client)
    inactive_restaurant_id = _create_restaurant(
        app,
        "Closed Restaurant",
        restaurant_active=False,
    )
    inactive_city_restaurant_id = _create_restaurant(
        app,
        "Inactive City Restaurant",
        city_active=False,
    )

    assert client.get("/api/restaurants/999/menu").status_code == 404
    assert (
        client.get(f"/api/restaurants/{inactive_restaurant_id}/menu").status_code == 404
    )
    assert (
        client.get(f"/api/restaurants/{inactive_city_restaurant_id}/menu").status_code
        == 404
    )


def test_menu_requires_customer_authentication(client, app):
    restaurant_id = _create_restaurant(app, "Curry Corner")

    response = client.get(f"/api/restaurants/{restaurant_id}/menu")

    assert response.status_code == 401


def test_non_customer_cannot_view_restaurant_menu(client, app):
    _create_user(app, role="RIDER")
    _login(client, role="RIDER")
    restaurant_id = _create_restaurant(app, "Curry Corner")

    response = client.get(f"/api/restaurants/{restaurant_id}/menu")

    assert response.status_code == 403
