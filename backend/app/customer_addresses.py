from decimal import Decimal

from flask import Blueprint, current_app, jsonify
from sqlalchemy import func, true
from sqlalchemy.exc import IntegrityError

from .authorization import customer_required
from .extensions import db
from .geocoding import GeocodingError, geocode_address, geocode_city
from .geocoding_store import precision_of
from .models import City, CustomerAddress, User
from .order_support import (
    _address_fields,
    _address_payload,
    _coordinate,
    _error,
    _json_object,
    _set_default_address,
    get_or_create_customer_city,
)

customer_addresses_blueprint = Blueprint("customer_addresses", __name__)


def _needs_lookup(payload: dict) -> bool:
    return "latitude" not in payload and "longitude" not in payload


def _supports_addresses_without_coordinates() -> bool:
    if db.session.get_bind().dialect.name != "mssql":
        return True
    count = db.session.execute(db.text("""
            SELECT COUNT(*) FROM sys.columns
            WHERE is_nullable = 1 AND (
                (object_id = OBJECT_ID(N'dbo.CustomerAddresses')
                    AND name IN (N'Latitude', N'Longitude'))
                OR (object_id = OBJECT_ID(N'dbo.Orders')
                    AND name IN (N'DeliveryLatitude', N'DeliveryLongitude'))
            )
            """)).scalar_one()
    db.session.rollback()
    return count == 4


def _locate_address(fields: dict) -> None:
    try:
        point = geocode_address(
            fields["address_text"], fields["city_name"], fields["state_province"]
        )
        latitude, longitude = point
        fields["location_precision"] = precision_of(point)
    except GeocodingError as lookup_error:
        if _supports_addresses_without_coordinates():
            # Preserve the customer's written address; the rider delivers to that text.
            current_app.logger.info("Saving a delivery address without map coordinates.")
            fields["latitude"] = None
            fields["longitude"] = None
            fields["location_precision"] = "NONE"
            return
        # Databases before migration 014 still require coordinates.
        try:
            city_location = geocode_city(fields["city_name"], fields["state_province"])
        except GeocodingError:
            raise lookup_error from None
        if city_location is None:
            raise lookup_error from None
        latitude, longitude = city_location
        fields["location_precision"] = "APPROXIMATE"
    fields["latitude"] = _coordinate(latitude, minimum=Decimal("-90"), maximum=Decimal("90"))
    fields["longitude"] = _coordinate(longitude, minimum=Decimal("-180"), maximum=Decimal("180"))


@customer_addresses_blueprint.get("/addresses")
@customer_required
def list_customer_addresses(customer: User):
    rows = db.session.execute(
        db.select(CustomerAddress, City)
        .join(City, CustomerAddress.city_id == City.id)
        .where(
            CustomerAddress.customer_user_id == customer.id,
            CustomerAddress.is_active == true(),
        )
        .order_by(CustomerAddress.is_default.desc(), CustomerAddress.created_at, CustomerAddress.id)
    ).all()
    return jsonify(addresses=[_address_payload(address, city) for address, city in rows])


@customer_addresses_blueprint.post("/addresses")
@customer_required
def create_customer_address(customer: User):
    payload = _json_object()
    if payload is None:
        return _error("A JSON object is required.", 400)
    lookup = _needs_lookup(payload)
    fields, error = _address_fields(payload, lookup_location=lookup)
    if error is not None:
        return _error(error, 400)
    assert fields is not None

    existing_query = db.select(CustomerAddress).where(
        CustomerAddress.customer_user_id == customer.id,
        func.lower(CustomerAddress.label) == fields["label"].lower(),
    )
    existing = db.session.execute(existing_query).scalar_one_or_none()
    if existing is not None and existing.is_active:
        return _error("An active address already uses that label.", 409)

    if lookup:
        # Release the database transaction while contacting the address service.
        db.session.rollback()
        try:
            _locate_address(fields)
        except GeocodingError as lookup_error:
            return _error(lookup_error.message, lookup_error.status)
        existing = db.session.execute(existing_query).scalar_one_or_none()
        if existing is not None and existing.is_active:
            return _error("An active address already uses that label.", 409)

    try:
        city = get_or_create_customer_city(fields["city_name"], fields["state_province"])
        if city is None:
            return _error("This city is not currently accepting delivery addresses.", 400)
        if fields["is_default"]:
            _set_default_address(customer.id, None)
        if existing is None:
            address = CustomerAddress(
                customer_user_id=customer.id,
                city_id=city.id,
                label=fields["label"],
                address_text=fields["address_text"],
                latitude=fields["latitude"],
                longitude=fields["longitude"],
                location_precision=fields["location_precision"],
                is_default=fields["is_default"],
                is_active=True,
            )
            db.session.add(address)
        else:
            address = existing
            address.city_id = city.id
            address.address_text = fields["address_text"]
            address.latitude = fields["latitude"]
            address.longitude = fields["longitude"]
            address.location_precision = fields["location_precision"]
            address.is_default = fields["is_default"]
            address.is_active = True
        db.session.flush()
        if fields["is_default"]:
            _set_default_address(customer.id, address.id)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return (
            jsonify(error="The address could not be saved because its label is already in use."),
            409,
        )

    return jsonify(address=_address_payload(address, city)), 201


@customer_addresses_blueprint.put("/addresses/<int:address_id>")
@customer_required
def update_customer_address(address_id: int, customer: User):
    address = db.session.execute(
        db.select(CustomerAddress)
        .where(
            CustomerAddress.id == address_id,
            CustomerAddress.customer_user_id == customer.id,
            CustomerAddress.is_active == true(),
        )
        .with_hint(CustomerAddress, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if address is None:
        return _error("Address not found.", 404)
    payload = _json_object()
    if payload is None:
        return _error("A JSON object is required.", 400)
    preserve_missing_location = False
    preserve_location = False
    refresh_location = payload.get("refreshLocation", False)
    if not isinstance(refresh_location, bool):
        return _error("Refresh location must be true or false.", 400)
    if refresh_location and ("latitude" in payload or "longitude" in payload):
        return _error("Choose either a new map location or a new address lookup.", 400)
    if not refresh_location and "latitude" not in payload and "longitude" not in payload:
        existing_city = db.session.get(City, address.city_id)
        city_name = payload.get("city")
        state_province = payload.get("stateProvince")
        address_text = payload.get("addressText")
        unchanged = (
            isinstance(address_text, str)
            and address_text.strip() == address.address_text
            and existing_city is not None
            and isinstance(city_name, str)
            and city_name.strip().casefold() == existing_city.name.strip().casefold()
            and isinstance(state_province, str)
            and state_province.strip().casefold() == existing_city.state_province.strip().casefold()
        )
        if unchanged:
            if address.latitude is None and address.longitude is None:
                preserve_missing_location = True
            else:
                preserve_location = True
                payload = {
                    **payload,
                    "latitude": address.latitude,
                    "longitude": address.longitude,
                }
                payload.pop("locationPrecision", None)
        if "isDefault" not in payload:
            payload["isDefault"] = bool(address.is_default)
    lookup = _needs_lookup(payload)
    fields, error = _address_fields(payload, lookup_location=lookup)
    if error is not None:
        return _error(error, 400)
    assert fields is not None

    if preserve_location:
        fields["location_precision"] = address.location_precision
    if preserve_missing_location:
        fields["latitude"] = None
        fields["longitude"] = None
        fields["location_precision"] = "NONE"
    elif lookup:
        db.session.rollback()
        try:
            _locate_address(fields)
        except GeocodingError as lookup_error:
            return _error(lookup_error.message, lookup_error.status)
        address = db.session.execute(
            db.select(CustomerAddress)
            .where(
                CustomerAddress.id == address_id,
                CustomerAddress.customer_user_id == customer.id,
                CustomerAddress.is_active == true(),
            )
            .with_hint(CustomerAddress, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if address is None:
            return _error("Address not found.", 404)

    duplicate = db.session.execute(
        db.select(CustomerAddress.id).where(
            CustomerAddress.customer_user_id == customer.id,
            func.lower(CustomerAddress.label) == fields["label"].lower(),
            CustomerAddress.id != address.id,
        )
    ).scalar_one_or_none()
    if duplicate is not None:
        return _error("An address already uses that label.", 409)
    try:
        city = get_or_create_customer_city(fields["city_name"], fields["state_province"])
        if city is None:
            return _error("This city is not currently accepting delivery addresses.", 400)
        address.label = fields["label"]
        address.address_text = fields["address_text"]
        address.city_id = city.id
        address.latitude = fields["latitude"]
        address.longitude = fields["longitude"]
        address.location_precision = fields["location_precision"]
        if fields["is_default"]:
            _set_default_address(customer.id, address.id)
        else:
            address.is_default = False
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return (
            jsonify(error="The address could not be updated because its label is already in use."),
            409,
        )
    return jsonify(address=_address_payload(address, city))


@customer_addresses_blueprint.delete("/addresses/<int:address_id>")
@customer_required
def deactivate_customer_address(address_id: int, customer: User):
    address = db.session.execute(
        db.select(CustomerAddress)
        .where(
            CustomerAddress.id == address_id,
            CustomerAddress.customer_user_id == customer.id,
            CustomerAddress.is_active == true(),
        )
        .with_hint(CustomerAddress, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if address is None:
        return _error("Address not found.", 404)

    was_default = address.is_default
    address.is_active = False
    address.is_default = False
    if was_default:
        next_address = (
            db.session.execute(
                db.select(CustomerAddress)
                .where(
                    CustomerAddress.customer_user_id == customer.id,
                    CustomerAddress.id != address.id,
                    CustomerAddress.is_active == true(),
                )
                .order_by(CustomerAddress.created_at, CustomerAddress.id)
            )
            .scalars()
            .first()
        )
        if next_address is not None:
            next_address.is_default = True
    db.session.commit()
    return jsonify(message="Address removed.")
