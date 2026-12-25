from datetime import UTC, datetime

from .extensions import db


class City(db.Model):
    __tablename__ = "Cities"
    __table_args__ = {"schema": "dbo"}

    id = db.Column(
        "CityId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    name = db.Column("Name", db.Unicode(100), nullable=False)
    state_province = db.Column("StateProvince", db.Unicode(100), nullable=False)
    country_code = db.Column("CountryCode", db.String(2), nullable=False)
    is_active = db.Column("IsActive", db.Boolean, nullable=False, default=True)


class User(db.Model):
    __tablename__ = "Users"
    __table_args__ = {"schema": "dbo"}

    id = db.Column(
        "UserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    full_name = db.Column("FullName", db.Unicode(120), nullable=False)
    email = db.Column("Email", db.Unicode(254), nullable=False, unique=True)
    phone = db.Column("Phone", db.Unicode(20))
    password_hash = db.Column("PasswordHash", db.Unicode(255), nullable=False)
    role = db.Column("UserRole", db.String(12), nullable=False)
    is_active = db.Column("IsActive", db.Boolean, nullable=False, default=True)
    approval_status = db.Column("ApprovalStatus", db.String(10), nullable=False, default="APPROVED")
    created_at = db.Column(
        "CreatedAt",
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
    )

    def to_public_dict(self) -> dict[str, int | str]:
        return {
            "id": self.id,
            "fullName": self.full_name,
            "email": self.email,
            "role": self.role,
        }


class Restaurant(db.Model):
    __tablename__ = "Restaurants"
    __table_args__ = {"schema": "dbo"}

    id = db.Column(
        "RestaurantId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    city_id = db.Column(
        "CityId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Cities.CityId"),
        nullable=False,
    )
    name = db.Column("Name", db.Unicode(150), nullable=False)
    address_text = db.Column("AddressText", db.Unicode(500), nullable=False)
    is_active = db.Column("IsActive", db.Boolean, nullable=False, default=True)


class MenuItem(db.Model):
    __tablename__ = "MenuItems"
    __table_args__ = {"schema": "dbo"}

    id = db.Column(
        "MenuItemId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    restaurant_id = db.Column(
        "RestaurantId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Restaurants.RestaurantId"),
        nullable=False,
    )
    name = db.Column("Name", db.Unicode(150), nullable=False)
    description = db.Column("Description", db.Unicode(500))
    current_price = db.Column("CurrentPrice", db.Numeric(10, 2), nullable=False)
    is_available = db.Column("IsAvailable", db.Boolean, nullable=False, default=True)
    is_active = db.Column("IsActive", db.Boolean, nullable=False, default=True)


class RestaurantUser(db.Model):
    __tablename__ = "RestaurantUsers"
    __table_args__ = {"schema": "dbo"}

    restaurant_id = db.Column(
        "RestaurantId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Restaurants.RestaurantId"),
        primary_key=True,
    )
    user_id = db.Column(
        "UserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Users.UserId"),
        primary_key=True,
    )
    staff_role = db.Column("StaffRole", db.String(20), nullable=False)


class RiderProfile(db.Model):
    __tablename__ = "RiderProfiles"
    __table_args__ = {"schema": "dbo"}

    user_id = db.Column(
        "UserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Users.UserId"),
        primary_key=True,
    )
    vehicle_type = db.Column("VehicleType", db.String(30))
    is_available = db.Column("IsAvailable", db.Boolean, nullable=False, default=False)


class AuthRateLimit(db.Model):
    __tablename__ = "AuthRateLimits"
    __table_args__ = (
        db.CheckConstraint("RequestCount >= 0", name="CK_AuthRateLimits_RequestCount"),
        {"schema": "dbo"},
    )

    key = db.Column("RateLimitKey", db.String(64), primary_key=True)
    window_started_at = db.Column("WindowStartedAt", db.DateTime, nullable=False)
    request_count = db.Column("RequestCount", db.Integer, nullable=False)
