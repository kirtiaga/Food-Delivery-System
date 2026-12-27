from flask import Blueprint, jsonify
from sqlalchemy import func, true
from sqlalchemy.exc import IntegrityError

from .authorization import customer_required
from .extensions import db
from .models import City, CustomerAddress, User
from .order_support import (
    _address_fields,
    _address_payload,
    _error,
    _json_object,
    _set_default_address,
    get_or_create_customer_city,
)

customer_addresses_blueprint = Blueprint("customer_addresses", __name__)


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
    fields, error = _address_fields(payload)
    if error is not None:
        return _error(error, 400)
    assert fields is not None

    existing = db.session.execute(
        db.select(CustomerAddress).where(
            CustomerAddress.customer_user_id == customer.id,
            func.lower(CustomerAddress.label) == fields["label"].lower(),
        )
    ).scalar_one_or_none()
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
    if "latitude" not in payload and "longitude" not in payload:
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
        if not unchanged:
            return _error(
                "Capture a new delivery location because the address changed.",
                400,
            )
        payload = {
            **payload,
            "latitude": address.latitude,
            "longitude": address.longitude,
        }
        if "isDefault" not in payload:
            payload["isDefault"] = bool(address.is_default)
    fields, error = _address_fields(payload)
    if error is not None:
        return _error(error, 400)
    assert fields is not None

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
