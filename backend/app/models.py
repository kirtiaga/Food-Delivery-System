from datetime import UTC, datetime

from .extensions import db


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
