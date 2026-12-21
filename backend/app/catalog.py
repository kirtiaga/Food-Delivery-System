from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func, true

from .auth import current_user_from_token
from .extensions import db
from .models import City, MenuItem, Restaurant, User

catalog_blueprint = Blueprint("catalog", __name__)
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def _customer_access_error() -> tuple[Response, int] | None:
    user: User | None = current_user_from_token()
    if user is None:
        return jsonify(error="The account is unavailable."), 401
    if user.role != "CUSTOMER":
        return jsonify(error="Customer access is required."), 403
    return None


def _restaurant_payload(restaurant: Restaurant, city: City) -> dict[str, int | str]:
    return {
        "id": restaurant.id,
        "name": restaurant.name,
        "address": restaurant.address_text,
        "city": city.name,
        "stateProvince": city.state_province,
    }


@catalog_blueprint.after_request
def prevent_catalog_response_caching(response: Response) -> Response:
    response.headers["Cache-Control"] = "no-store"
    return response


@catalog_blueprint.get("")
@jwt_required()
def list_restaurants():
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error

    try:
        limit = int(request.args.get("limit", DEFAULT_PAGE_SIZE))
        offset = int(request.args.get("offset", 0))
    except ValueError:
        return jsonify(error="Limit and offset must be integers."), 400
    if not 1 <= limit <= MAX_PAGE_SIZE or offset < 0:
        return jsonify(error="Limit must be between 1 and 100 and offset cannot be negative."), 400
    city_filter = request.args.get("city", "").strip()
    if len(city_filter) > 100:
        return jsonify(error="City must be 100 characters or fewer."), 400

    statement = (
        db.select(Restaurant, City)
        .join(City, Restaurant.city_id == City.id)
        .where(Restaurant.is_active == true(), City.is_active == true())
    )
    if city_filter:
        statement = statement.where(func.lower(City.name) == city_filter.lower())
    rows = db.session.execute(
        statement.order_by(func.lower(City.name), func.lower(Restaurant.name), Restaurant.id)
        .offset(offset)
        .limit(limit + 1)
    ).all()
    has_more = len(rows) > limit
    restaurants = [_restaurant_payload(restaurant, city) for restaurant, city in rows[:limit]]

    return jsonify(
        restaurants=restaurants,
        pagination={"limit": limit, "offset": offset, "hasMore": has_more},
    )


@catalog_blueprint.get("/<int:restaurant_id>/menu")
@jwt_required()
def restaurant_menu(restaurant_id: int):
    access_error = _customer_access_error()
    if access_error is not None:
        return access_error

    restaurant_data = db.session.execute(
        db.select(Restaurant, City)
        .join(City, Restaurant.city_id == City.id)
        .where(
            Restaurant.id == restaurant_id,
            Restaurant.is_active == true(),
            City.is_active == true(),
        )
    ).first()
    if restaurant_data is None:
        return jsonify(error="Restaurant not found."), 404

    restaurant, city = restaurant_data
    menu_items = db.session.execute(
        db.select(MenuItem)
        .where(
            MenuItem.restaurant_id == restaurant.id,
            MenuItem.is_active == true(),
        )
        .order_by(func.lower(MenuItem.name), MenuItem.id)
    ).scalars()

    return jsonify(
        restaurant=_restaurant_payload(restaurant, city),
        items=[
            {
                "id": item.id,
                "name": item.name,
                "description": item.description,
                "price": f"{item.current_price:.2f}",
                "available": item.is_available,
            }
            for item in menu_items
        ],
    )
