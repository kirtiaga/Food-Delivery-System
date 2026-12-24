from decimal import Decimal, InvalidOperation
from typing import Any

MAX_MENU_PRICE = Decimal("99999999.99")
CENT = Decimal("0.01")


def menu_price(value: object) -> Decimal | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        price = Decimal(str(value))
        if not price.is_finite() or price < 0 or price > MAX_MENU_PRICE:
            return None
        quantized_price = price.quantize(CENT)
    except (InvalidOperation, ValueError):
        return None
    return quantized_price if price == quantized_price else None


def menu_item_fields(
    payload: dict[str, Any], *, include_restaurant_id: bool = False
) -> tuple[dict[str, Any] | None, str | None]:
    fields: dict[str, Any] = {}
    if include_restaurant_id:
        restaurant_id = payload.get("restaurantId")
        if (
            isinstance(restaurant_id, bool)
            or not isinstance(restaurant_id, int)
            or restaurant_id <= 0
        ):
            return None, "Choose a valid restaurant."
        fields["restaurant_id"] = restaurant_id

    name = payload.get("name")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 150:
        return None, "Menu item name must be between 1 and 150 characters."
    description = payload.get("description", "")
    if description is None:
        description = ""
    if not isinstance(description, str) or len(description.strip()) > 500:
        return None, "Menu item description must be 500 characters or fewer."
    price = menu_price(payload.get("price"))
    if price is None:
        return None, "Enter a valid price with up to two decimal places."
    fields.update(name=name.strip(), description=description.strip() or None, price=price)
    return fields, None
