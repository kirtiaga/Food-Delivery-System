from sqlalchemy import func

from .extensions import db
from .models import City


def get_or_create_city(
    city_name: str,
    state_province: str,
    *,
    new_city_is_active: bool,
    allow_inactive: bool,
) -> City | None:
    city = db.session.execute(
        db.select(City)
        .where(
            func.lower(City.name) == city_name.lower(),
            func.lower(City.state_province) == state_province.lower(),
            City.country_code == "IN",
        )
        .with_hint(City, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).scalar_one_or_none()
    if city is not None:
        return city if allow_inactive or city.is_active else None

    city = City(
        name=city_name,
        state_province=state_province,
        country_code="IN",
        is_active=new_city_is_active,
    )
    db.session.add(city)
    db.session.flush()
    return city
