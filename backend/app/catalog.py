from decimal import Decimal

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import Numeric, cast, func, true

from .auth import current_user_from_token
from .extensions import db
from .models import City, CustomerReview, MenuItem, Restaurant, User

catalog_blueprint = Blueprint("catalog", __name__)
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100
MAX_CITY_FILTER_LENGTH = 100
PAGINATION_ERROR = (
    "Limit must be between 1 and {maximum} and offset cannot be negative."
)


def _customer_access_error() -> tuple[Response, int] | None:
    user: User | None = current_user_from_token()
    if user is None:
        return jsonify(error="The account is unavailable."), 401
    if user.role != "CUSTOMER":
        return jsonify(error="Customer access is required."), 403
    return None


def _restaurant_payload(
    restaurant: Restaurant,
    city: City,
    average_rating: Decimal | None = None,
    review_count: int | None = None,
) -> dict[str, int | str | None]:
    payload: dict[str, int | str | None] = {
        "id": restaurant.id,
        "name": restaurant.name,
        "address": restaurant.address_text,
        "city": city.name,
        "stateProvince": city.state_province,
    }
    if review_count is not None:
        payload["averageRating"] = (
            f"{average_rating:.2f}" if average_rating is not None else None
        )
        payload["reviewCount"] = review_count
    return payload


def _parse_pagination(
    limit_value: str,
    offset_value: str,
) -> tuple[tuple[int, int] | None, tuple[Response, int] | None]:
    try:
        limit = int(limit_value)
        offset = int(offset_value)
    except ValueError:
        return None, (jsonify(error="Limit and offset must be integers."), 400)
    if not 1 <= limit <= MAX_PAGE_SIZE or offset < 0:
        return None, (
            jsonify(error=PAGINATION_ERROR.format(maximum=MAX_PAGE_SIZE)),
            400,
        )
    return (limit, offset), None


def _active_restaurant_statement():
    return (
        db.select(Restaurant, City)
        .join(City, Restaurant.city_id == City.id)
        .where(Restaurant.is_active == true(), City.is_active == true())
    )


def _menu_item_payload(item: MenuItem) -> dict[str, int | str | bool | None]:
    return {
        "id": item.id,
        "name": item.name,
        "description": item.description,
        "price": f"{item.current_price:.2f}",
        "available": item.is_available,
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

    pagination, pagination_error = _parse_pagination(
        request.args.get("limit", str(DEFAULT_PAGE_SIZE)),
        request.args.get("offset", "0"),
    )
    if pagination_error is not None:
        return pagination_error
    limit, offset = pagination
    city_filter = request.args.get("city", "").strip()
    if len(city_filter) > MAX_CITY_FILTER_LENGTH:
        return (
            jsonify(
                error=f"City must be {MAX_CITY_FILTER_LENGTH} characters or fewer."
            ),
            400,
        )

    review_summary = (
        db.select(
            CustomerReview.restaurant_id.label("restaurant_id"),
            func.avg(cast(CustomerReview.rating, Numeric(5, 2))).label(
                "average_rating"
            ),
            func.count(CustomerReview.id).label("review_count"),
        )
        .group_by(CustomerReview.restaurant_id)
        .subquery()
    )
    statement = (
        db.select(
            Restaurant,
            City,
            review_summary.c.average_rating,
            func.coalesce(review_summary.c.review_count, 0),
        )
        .join(City, Restaurant.city_id == City.id)
        .outerjoin(review_summary, review_summary.c.restaurant_id == Restaurant.id)
        .where(Restaurant.is_active == true(), City.is_active == true())
    )
    if city_filter:
        statement = statement.where(func.lower(City.name) == city_filter.lower())
    rows = db.session.execute(
        statement.order_by(
            func.lower(City.name), func.lower(Restaurant.name), Restaurant.id
        )
        .offset(offset)
        .limit(limit + 1)
    ).all()
    has_more = len(rows) > limit
    restaurants = [
        _restaurant_payload(restaurant, city, average_rating, review_count)
        for restaurant, city, average_rating, review_count in rows[:limit]
    ]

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
        _active_restaurant_statement().where(Restaurant.id == restaurant_id)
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
        items=[_menu_item_payload(item) for item in menu_items],
    )
