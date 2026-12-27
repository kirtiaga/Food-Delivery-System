from datetime import datetime, timedelta

from .models import City, CustomerOrder

# Fixed estimates: 15 minutes of preparation plus 15-30 minutes of travel.
# Saver orders may wait up to 10 additional minutes for their batch to close.
EXPRESS_MIN_MINUTES = 30
EXPRESS_MAX_MINUTES = 45
SAVER_MAX_BATCH_WAIT_MINUTES = 10


def delivery_estimates() -> dict[str, dict[str, int]]:
    return {
        "EXPRESS": {
            "minMinutes": EXPRESS_MIN_MINUTES,
            "maxMinutes": EXPRESS_MAX_MINUTES,
        },
        "SAVER": {
            "minMinutes": EXPRESS_MIN_MINUTES,
            "maxMinutes": EXPRESS_MAX_MINUTES + SAVER_MAX_BATCH_WAIT_MINUTES,
        },
    }


def iso_utc(value: datetime | None) -> str | None:
    return value.isoformat() + "Z" if value is not None else None


def estimated_delivery(order: CustomerOrder) -> dict[str, str | None] | None:
    if order.order_status in {"DELIVERED", "CANCELLED"}:
        return None
    estimate = delivery_estimates()[order.delivery_type]
    return {
        "from": iso_utc(order.placed_at + timedelta(minutes=estimate["minMinutes"])),
        "to": iso_utc(order.placed_at + timedelta(minutes=estimate["maxMinutes"])),
    }


def same_delivery_city(address_city: City, restaurant_city: City | None) -> bool:
    return restaurant_city is not None and address_city.id == restaurant_city.id
