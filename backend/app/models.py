from datetime import UTC, datetime

from sqlalchemy.dialects import mssql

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
    credential_version = db.Column(
        "CredentialVersion", db.Integer, nullable=False, default=0, server_default="0"
    )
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
    __table_args__ = (
        db.UniqueConstraint(
            "MenuItemId",
            "RestaurantId",
            name="UQ_MenuItems_Id_Restaurant",
        ),
        db.Index(
            "UX_MenuItems_Restaurant_Active_Name",
            "RestaurantId",
            "Name",
            unique=True,
            mssql_where=db.text("IsActive = 1"),
            sqlite_where=db.text("IsActive = 1"),
        ),
        {"schema": "dbo"},
    )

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


class CustomerAddress(db.Model):
    __tablename__ = "CustomerAddresses"
    __table_args__ = (
        db.UniqueConstraint(
            "AddressId",
            "CustomerUserId",
            name="UQ_CustomerAddresses_Id_Customer",
        ),
        {"schema": "dbo"},
    )

    id = db.Column(
        "AddressId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    customer_user_id = db.Column(
        "CustomerUserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Users.UserId"),
        nullable=False,
    )
    city_id = db.Column(
        "CityId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Cities.CityId"),
        nullable=False,
    )
    label = db.Column("Label", db.Unicode(50), nullable=False)
    address_text = db.Column("AddressText", db.Unicode(500), nullable=False)
    latitude = db.Column("Latitude", db.Numeric(9, 6), nullable=True)
    longitude = db.Column("Longitude", db.Numeric(9, 6), nullable=True)
    location_precision = db.Column("LocationPrecision", db.String(12), nullable=True)
    is_default = db.Column("IsDefault", db.Boolean, nullable=False, default=False)
    is_active = db.Column("IsActive", db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        "CreatedAt",
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
    )


class CustomerCart(db.Model):
    __tablename__ = "CustomerCarts"
    __table_args__ = (
        db.UniqueConstraint("CartId", "RestaurantId", name="UQ_CustomerCarts_Id_Restaurant"),
        {"schema": "dbo"},
    )

    id = db.Column(
        "CartId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    customer_user_id = db.Column(
        "CustomerUserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Users.UserId"),
        nullable=False,
        unique=True,
    )
    restaurant_id = db.Column(
        "RestaurantId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Restaurants.RestaurantId"),
        nullable=False,
    )
    created_at = db.Column(
        "CreatedAt",
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
    )
    updated_at = db.Column(
        "UpdatedAt",
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
        onupdate=lambda: datetime.now(UTC).replace(tzinfo=None),
    )


class CustomerCartItem(db.Model):
    __tablename__ = "CustomerCartItems"
    __table_args__ = (
        db.ForeignKeyConstraint(
            ["CartId", "RestaurantId"],
            ["dbo.CustomerCarts.CartId", "dbo.CustomerCarts.RestaurantId"],
            name="FK_CustomerCartItems_Carts",
        ),
        db.ForeignKeyConstraint(
            ["MenuItemId", "RestaurantId"],
            ["dbo.MenuItems.MenuItemId", "dbo.MenuItems.RestaurantId"],
            name="FK_CustomerCartItems_MenuItems",
        ),
        db.UniqueConstraint(
            "CartId",
            "MenuItemId",
            name="UQ_CustomerCartItems_Cart_MenuItem",
        ),
        db.CheckConstraint("Quantity BETWEEN 1 AND 99", name="CK_CustomerCartItems_Quantity"),
        {"schema": "dbo"},
    )

    id = db.Column(
        "CartItemId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    cart_id = db.Column(
        "CartId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        nullable=False,
    )
    restaurant_id = db.Column(
        "RestaurantId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        nullable=False,
    )
    menu_item_id = db.Column(
        "MenuItemId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        nullable=False,
    )
    quantity = db.Column("Quantity", db.Integer, nullable=False)
    created_at = db.Column(
        "CreatedAt",
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
    )
    updated_at = db.Column(
        "UpdatedAt",
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
        onupdate=lambda: datetime.now(UTC).replace(tzinfo=None),
    )


class DeliveryTrip(db.Model):
    __tablename__ = "DeliveryTrips"
    __table_args__ = (
        db.UniqueConstraint(
            "TripId",
            "RestaurantId",
            "DeliveryType",
            name="UQ_DeliveryTrips_Id_Restaurant_Type",
        ),
        db.Index(
            "UX_DeliveryTrips_Rider_Active",
            "RiderUserId",
            unique=True,
            mssql_where=db.text(
                "RiderUserId IS NOT NULL AND TripStatus IN ('ASSIGNED', 'IN_PROGRESS')"
            ),
            sqlite_where=db.text(
                "RiderUserId IS NOT NULL AND TripStatus IN ('ASSIGNED', 'IN_PROGRESS')"
            ),
        ),
        {"schema": "dbo"},
    )

    id = db.Column(
        "TripId",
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
    rider_user_id = db.Column(
        "RiderUserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.RiderProfiles.UserId"),
    )
    delivery_type = db.Column("DeliveryType", db.String(10), nullable=False)
    trip_status = db.Column("TripStatus", db.String(16), nullable=False)
    anchor_latitude = db.Column("AnchorLatitude", db.Numeric(9, 6))
    anchor_longitude = db.Column("AnchorLongitude", db.Numeric(9, 6))
    opened_at = db.Column("OpenedAt", db.DateTime, nullable=False)
    closes_at = db.Column("ClosesAt", db.DateTime, nullable=False)
    closed_at = db.Column("ClosedAt", db.DateTime)
    assigned_at = db.Column("AssignedAt", db.DateTime)
    completed_at = db.Column("CompletedAt", db.DateTime)


class CustomerOrder(db.Model):
    __tablename__ = "Orders"
    __table_args__ = (
        db.UniqueConstraint(
            "OrderId",
            "RestaurantId",
            "DeliveryType",
            name="UQ_Orders_Id_Restaurant_Type",
        ),
        db.UniqueConstraint(
            "OrderId",
            "CustomerUserId",
            "RestaurantId",
            name="UQ_Orders_Id_Customer_Restaurant",
        ),
        db.ForeignKeyConstraint(
            ["CustomerAddressId", "CustomerUserId"],
            ["dbo.CustomerAddresses.AddressId", "dbo.CustomerAddresses.CustomerUserId"],
            name="FK_Orders_CustomerAddressOwner",
        ),
        {"schema": "dbo"},
    )

    id = db.Column(
        "OrderId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    order_number = db.Column("OrderNumber", db.Unicode(40), nullable=False, unique=True)
    customer_user_id = db.Column(
        "CustomerUserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Users.UserId"),
        nullable=False,
    )
    restaurant_id = db.Column(
        "RestaurantId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Restaurants.RestaurantId"),
        nullable=False,
    )
    customer_address_id = db.Column(
        "CustomerAddressId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
    )
    delivery_type = db.Column("DeliveryType", db.String(10), nullable=False)
    order_status = db.Column("OrderStatus", db.String(24), nullable=False)
    subtotal_amount = db.Column("SubtotalAmount", db.Numeric(12, 2), nullable=False)
    delivery_fee = db.Column("DeliveryFee", db.Numeric(12, 2), nullable=False)
    tax_amount = db.Column("TaxAmount", db.Numeric(12, 2), nullable=False, default=0)
    discount_amount = db.Column("DiscountAmount", db.Numeric(12, 2), nullable=False, default=0)
    grand_total = db.Column(
        "GrandTotal",
        db.Numeric(12, 2),
        db.Computed("SubtotalAmount + DeliveryFee + TaxAmount - DiscountAmount", persisted=True),
    )
    delivery_address_snapshot = db.Column(
        "DeliveryAddressSnapshot",
        db.Unicode(500),
        nullable=False,
    )
    delivery_city_snapshot = db.Column("DeliveryCitySnapshot", db.Unicode(100), nullable=False)
    delivery_latitude = db.Column("DeliveryLatitude", db.Numeric(9, 6), nullable=True)
    delivery_longitude = db.Column("DeliveryLongitude", db.Numeric(9, 6), nullable=True)
    delivery_location_precision = db.Column(
        "DeliveryLocationPrecision", db.String(12), nullable=True
    )
    placed_at = db.Column(
        "PlacedAt",
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
    )
    cancelled_at = db.Column("CancelledAt", db.DateTime)
    cancellation_reason = db.Column("CancellationReason", db.Unicode(250))


class OrderItem(db.Model):
    __tablename__ = "OrderItems"
    __table_args__ = {"schema": "dbo"}

    id = db.Column(
        "OrderItemId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    order_id = db.Column(
        "OrderId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Orders.OrderId"),
        nullable=False,
    )
    menu_item_id = db.Column(
        "MenuItemId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.MenuItems.MenuItemId"),
    )
    item_name_snapshot = db.Column("ItemNameSnapshot", db.Unicode(150), nullable=False)
    unit_price_snapshot = db.Column("UnitPriceSnapshot", db.Numeric(10, 2), nullable=False)
    quantity = db.Column("Quantity", db.Integer, nullable=False)
    line_total = db.Column(
        "LineTotal",
        db.Numeric(12, 2),
        db.Computed("UnitPriceSnapshot * Quantity", persisted=True),
    )


MIN_RATING = 1
MAX_RATING = 5
MAX_COMMENT_LENGTH = 1000


class CustomerReview(db.Model):
    __tablename__ = "CustomerReviews"
    __table_args__ = (
        db.UniqueConstraint("OrderId", name="UQ_CustomerReviews_Order"),
        db.ForeignKeyConstraint(
            ["OrderId", "CustomerUserId", "RestaurantId"],
            [
                "dbo.Orders.OrderId",
                "dbo.Orders.CustomerUserId",
                "dbo.Orders.RestaurantId",
            ],
            name="FK_CustomerReviews_OrderOwnerRestaurant",
        ),
        db.CheckConstraint(
            f"Rating BETWEEN {MIN_RATING} AND {MAX_RATING}", name="CK_CustomerReviews_Rating"
        ),
        db.Index(
            "IX_CustomerReviews_RestaurantId",
            "RestaurantId",
            mssql_include=["Rating"],
        ),
        {"schema": "dbo"},
    )

    id = db.Column(
        "ReviewId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    order_id = db.Column(
        "OrderId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        nullable=False,
    )
    customer_user_id = db.Column(
        "CustomerUserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        nullable=False,
    )
    restaurant_id = db.Column(
        "RestaurantId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        nullable=False,
    )
    rating = db.Column("Rating", db.SmallInteger, nullable=False)
    comment = db.Column("Comment", db.Unicode(MAX_COMMENT_LENGTH))
    created_at = db.Column(
        "CreatedAt",
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
    )


class Payment(db.Model):
    __tablename__ = "Payments"
    __table_args__ = {"schema": "dbo"}

    id = db.Column(
        "PaymentId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    order_id = db.Column(
        "OrderId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Orders.OrderId"),
        nullable=False,
    )
    payment_method = db.Column("PaymentMethod", db.String(10), nullable=False)
    payment_status = db.Column("PaymentStatus", db.String(12), nullable=False)
    amount = db.Column("Amount", db.Numeric(12, 2), nullable=False)
    currency_code = db.Column("CurrencyCode", db.String(3), nullable=False, default="INR")
    paid_at = db.Column("PaidAt", db.DateTime)


class TripOrder(db.Model):
    __tablename__ = "TripOrders"
    __table_args__ = (
        db.UniqueConstraint("OrderId", name="UQ_TripOrders_Order"),
        db.UniqueConstraint("TripId", "DropSequence", name="UQ_TripOrders_DropSequence"),
        db.ForeignKeyConstraint(
            ["TripId", "RestaurantId", "DeliveryType"],
            [
                "dbo.DeliveryTrips.TripId",
                "dbo.DeliveryTrips.RestaurantId",
                "dbo.DeliveryTrips.DeliveryType",
            ],
            name="FK_TripOrders_TripRestaurantType",
        ),
        db.ForeignKeyConstraint(
            ["OrderId", "RestaurantId", "DeliveryType"],
            ["dbo.Orders.OrderId", "dbo.Orders.RestaurantId", "dbo.Orders.DeliveryType"],
            name="FK_TripOrders_OrderRestaurantType",
        ),
        {"schema": "dbo"},
    )

    trip_id = db.Column(
        "TripId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
    )
    order_id = db.Column(
        "OrderId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
    )
    restaurant_id = db.Column(
        "RestaurantId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        nullable=False,
    )
    delivery_type = db.Column("DeliveryType", db.String(10), nullable=False)
    drop_sequence = db.Column("DropSequence", db.Integer, nullable=False)


class OrderStatusHistory(db.Model):
    __tablename__ = "OrderStatusHistory"
    __table_args__ = {"schema": "dbo"}

    id = db.Column(
        "HistoryId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    order_id = db.Column(
        "OrderId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Orders.OrderId"),
        nullable=False,
    )
    changed_by_user_id = db.Column(
        "ChangedByUserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Users.UserId"),
    )
    from_status = db.Column("FromStatus", db.String(24))
    to_status = db.Column("ToStatus", db.String(24), nullable=False)
    changed_at = db.Column(
        "ChangedAt",
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
    )
    note = db.Column("Note", db.Unicode(250))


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


class RevokedJWT(db.Model):
    __tablename__ = "RevokedJWTs"
    __table_args__ = {"schema": "dbo"}

    jti = db.Column("Jti", db.String(36), primary_key=True)
    expires_at = db.Column("ExpiresAt", db.DateTime, nullable=False, index=True)


class PasswordResetToken(db.Model):
    __tablename__ = "PasswordResetTokens"
    __table_args__ = (
        db.Index("IX_PasswordResetTokens_UserId", "UserId"),
        {"schema": "dbo"},
    )

    id = db.Column(
        "PasswordResetTokenId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    user_id = db.Column(
        "UserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Users.UserId"),
        nullable=False,
    )
    token_hash = db.Column("TokenHash", db.String(64), nullable=False, unique=True)
    created_at = db.Column("CreatedAt", db.DateTime, nullable=False)
    expires_at = db.Column("ExpiresAt", db.DateTime, nullable=False)
    used_at = db.Column("UsedAt", db.DateTime)


class Notification(db.Model):
    __tablename__ = "Notifications"
    __table_args__ = (
        db.Index("IX_Notifications_User_CreatedAt", "UserId", "CreatedAt", "NotificationId"),
        {"schema": "dbo"},
    )

    id = db.Column(
        "NotificationId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    user_id = db.Column(
        "UserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Users.UserId"),
        nullable=False,
    )
    order_id = db.Column(
        "OrderId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Orders.OrderId"),
        nullable=False,
    )
    message = db.Column("Message", db.Unicode(250), nullable=False)
    is_read = db.Column("IsRead", db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        "CreatedAt",
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
    )


class StripePayment(db.Model):
    __tablename__ = "StripePayments"
    __table_args__ = (
        db.Index(
            "UX_StripePayments_CheckoutSessionId",
            "CheckoutSessionId",
            unique=True,
            mssql_where=db.text("CheckoutSessionId IS NOT NULL"),
            sqlite_where=db.text("CheckoutSessionId IS NOT NULL"),
        ),
        {"schema": "dbo"},
    )

    payment_id = db.Column(
        "PaymentId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Payments.PaymentId"),
        primary_key=True,
        autoincrement=False,
    )
    checkout_attempt_key = db.Column("CheckoutAttemptKey", db.String(64), nullable=False)
    checkout_request = db.Column("CheckoutRequest", db.UnicodeText, nullable=False)
    checkout_session_id = db.Column("CheckoutSessionId", db.Unicode(255))
    checkout_url = db.Column("CheckoutUrl", db.Unicode(2048))
    payment_intent_id = db.Column("PaymentIntentId", db.Unicode(255))
    refund_id = db.Column("RefundId", db.Unicode(255))


class RiderVerification(db.Model):
    __tablename__ = "RiderVerifications"
    __table_args__ = {"schema": "dbo"}

    user_id = db.Column(
        "UserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Users.UserId"),
        primary_key=True,
        autoincrement=False,
    )
    aadhaar_name = db.Column("AadhaarName", db.Unicode(120))
    submitted_at = db.Column("SubmittedAt", db.DateTime)
    consent_at = db.Column("ConsentAt", db.DateTime)
    revision = db.Column("Revision", db.Integer, nullable=False, default=0, server_default="0")


class RiderDocument(db.Model):
    __tablename__ = "RiderDocuments"
    __table_args__ = {"schema": "dbo"}

    user_id = db.Column(
        "UserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Users.UserId"),
        primary_key=True,
        autoincrement=False,
    )
    document_type = db.Column("DocumentType", db.String(30), primary_key=True)
    content_type = db.Column("ContentType", db.String(30), nullable=False)
    content = db.deferred(
        db.Column(
            "Content",
            db.LargeBinary().with_variant(mssql.VARBINARY(None), "mssql"),
            nullable=False,
        )
    )
    uploaded_at = db.Column("UploadedAt", db.DateTime, nullable=False)


class ApplicationReview(db.Model):
    __tablename__ = "ApplicationReviews"
    __table_args__ = (
        db.Index("IX_ApplicationReviews_User_Reviewed", "UserId", "ReviewId"),
        {"schema": "dbo"},
    )

    id = db.Column(
        "ReviewId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    user_id = db.Column(
        "UserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Users.UserId"),
        nullable=False,
    )
    admin_user_id = db.Column(
        "AdminUserId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        db.ForeignKey("dbo.Users.UserId"),
        nullable=False,
    )
    decision = db.Column("Decision", db.String(10), nullable=False)
    reason = db.Column("Reason", db.Unicode(500))
    aadhaar_name = db.Column("AadhaarName", db.Unicode(120))
    reviewed_at = db.Column("ReviewedAt", db.DateTime, nullable=False)


class EmailOutbox(db.Model):
    __tablename__ = "EmailOutbox"
    __table_args__ = (
        db.Index("IX_EmailOutbox_Status_NextAttemptAt", "Status", "NextAttemptAt"),
        {"schema": "dbo"},
    )

    id = db.Column(
        "EmailOutboxId",
        db.BigInteger().with_variant(db.Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    recipient = db.Column("Recipient", db.Unicode(320), nullable=False)
    subject = db.Column("Subject", db.Unicode(500), nullable=False)
    body = db.Column("Body", db.UnicodeText, nullable=False)
    html_body = db.Column("HtmlBody", db.UnicodeText)
    status = db.Column("Status", db.String(12), nullable=False, default="PENDING")
    attempts = db.Column("Attempts", db.Integer, nullable=False, default=0)
    created_at = db.Column("CreatedAt", db.DateTime, nullable=False)
    next_attempt_at = db.Column("NextAttemptAt", db.DateTime, nullable=False)
    sent_at = db.Column("SentAt", db.DateTime)
    lock_token = db.Column("LockToken", db.String(32))
    last_error = db.Column("LastError", db.String(100))


class GeocodingCache(db.Model):
    __tablename__ = "GeocodingCache"
    __table_args__ = (
        db.Index("IX_GeocodingCache_ExpiresAt", "ExpiresAt"),
        {"schema": "dbo"},
    )

    key = db.Column("CacheKey", db.String(64), primary_key=True)
    latitude = db.Column("Latitude", db.Numeric(9, 6))
    longitude = db.Column("Longitude", db.Numeric(9, 6))
    precision = db.Column("Precision", db.String(12), nullable=False)
    expires_at = db.Column("ExpiresAt", db.DateTime, nullable=False)


class GeocodingRateLimit(db.Model):
    __tablename__ = "GeocodingRateLimits"
    __table_args__ = {"schema": "dbo"}

    key = db.Column("ProviderKey", db.String(64), primary_key=True)
    next_request_at = db.Column("NextRequestAt", db.DateTime, nullable=False)
