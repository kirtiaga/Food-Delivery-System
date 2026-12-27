from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from sqlalchemy import event, false, func, inspect, select, update
from sqlalchemy.orm import Session

from .auth import current_user_from_token
from .email_service import queue_order_emails
from .extensions import db
from .models import (
    CustomerOrder,
    DeliveryTrip,
    Notification,
    OrderStatusHistory,
    RestaurantUser,
    TripOrder,
    User,
)

notifications_blueprint = Blueprint("notifications", __name__)
NOTIFICATION_LIMIT = 30
STATUS_MESSAGES = {
    "PLACED": "has been placed",
    "ACCEPTED": "has been accepted by the restaurant",
    "PREPARING": "is being prepared",
    "PREPARED": "has been prepared and is ready for pickup",
    "OUT_FOR_DELIVERY": "is on the way",
    "DELIVERED": "has been delivered",
    "CANCELLED": "has been cancelled",
}


def _order_context(session: Session, order_id: int):
    order = session.execute(
        select(
            CustomerOrder.id,
            CustomerOrder.order_number,
            CustomerOrder.customer_user_id,
            CustomerOrder.restaurant_id,
            CustomerOrder.order_status,
        ).where(CustomerOrder.id == order_id)
    ).first()
    if order is None:
        order = next(
            (
                item
                for item in session.new
                if isinstance(item, CustomerOrder) and item.id == order_id
            ),
            None,
        )
    return order


def _recipients(session: Session, order, rider_id: int | None) -> set[int]:
    recipients = {order.customer_user_id}
    recipients.update(
        session.execute(
            select(RestaurantUser.user_id)
            .join(User, User.id == RestaurantUser.user_id)
            .where(
                RestaurantUser.restaurant_id == order.restaurant_id,
                User.role == "RESTAURANT",
            )
        ).scalars()
    )
    if rider_id is not None:
        recipients.add(rider_id)
    return recipients


def _assigned_rider(session: Session, order_id: int) -> int | None:
    trip_id = session.execute(
        select(TripOrder.trip_id).where(TripOrder.order_id == order_id)
    ).scalar_one_or_none()
    if trip_id is None:
        trip_id = next(
            (
                item.trip_id
                for item in session.new
                if isinstance(item, TripOrder) and item.order_id == order_id
            ),
            None,
        )
    if trip_id is None:
        return None
    for trip in session.new.union(session.dirty):
        if isinstance(trip, DeliveryTrip) and trip.id == trip_id:
            return trip.rider_user_id
    return session.execute(
        select(DeliveryTrip.rider_user_id).where(DeliveryTrip.id == trip_id)
    ).scalar_one_or_none()


def _add_notifications(
    session: Session,
    order,
    rider_id: int | None,
    description: str,
    status: str,
    *,
    rejected_by_restaurant: bool = False,
) -> None:
    message = f"Order {order.order_number} {description}."
    recipients = _recipients(session, order, rider_id)
    for user_id in sorted(recipients):
        session.add(Notification(user_id=user_id, order_id=order.id, message=message))
    queue_order_emails(
        session,
        order_id=order.id,
        customer_id=order.customer_user_id,
        recipient_ids=recipients,
        status=status,
        description=description,
        rider_id=rider_id,
        rejected_by_restaurant=rejected_by_restaurant,
    )


def _assignment_changed(session: Session, trip: DeliveryTrip, is_new: bool) -> bool:
    if trip.rider_user_id is None:
        return False
    if is_new:
        return True
    if not inspect(trip).attrs.rider_user_id.history.has_changes():
        return False
    previous = session.execute(
        select(DeliveryTrip.rider_user_id).where(DeliveryTrip.id == trip.id)
    ).scalar_one_or_none()
    return previous != trip.rider_user_id


@event.listens_for(Session, "before_flush")
def create_order_notifications(session: Session, flush_context, instances) -> None:
    histories = [item for item in session.new if isinstance(item, OrderStatusHistory)]
    trips = [(item, True) for item in session.new if isinstance(item, DeliveryTrip)]
    trips.extend((item, False) for item in session.dirty if isinstance(item, DeliveryTrip))
    if not histories and not trips:
        return

    with session.no_autoflush:
        for history in histories:
            description = STATUS_MESSAGES.get(history.to_status)
            if description is None or history.order_id is None:
                continue
            order = _order_context(session, history.order_id)
            if order is None:
                continue
            rejected = (
                history.to_status == "CANCELLED"
                and history.note == "Restaurant rejected the order."
            )
            if rejected:
                description = "was rejected by the restaurant"
            _add_notifications(
                session,
                order,
                _assigned_rider(session, history.order_id),
                description,
                history.to_status,
                rejected_by_restaurant=rejected,
            )

        for trip, is_new in trips:
            if not _assignment_changed(session, trip, is_new):
                continue
            order_ids = set()
            if trip.id is not None:
                order_ids.update(
                    session.execute(
                        select(TripOrder.order_id).where(TripOrder.trip_id == trip.id)
                    ).scalars()
                )
                order_ids.update(
                    item.order_id
                    for item in session.new
                    if isinstance(item, TripOrder) and item.trip_id == trip.id
                )
            for order_id in sorted(order_ids):
                order = _order_context(session, order_id)
                if order is None or order.order_status in {"CANCELLED", "DELIVERED"}:
                    continue
                message = f"A rider has been assigned to order {order.order_number}."
                recipients = _recipients(session, order, trip.rider_user_id)
                for user_id in sorted(recipients):
                    session.add(Notification(user_id=user_id, order_id=order.id, message=message))
                queue_order_emails(
                    session,
                    order_id=order.id,
                    customer_id=order.customer_user_id,
                    recipient_ids=recipients,
                    status="ASSIGNED",
                    description="has a rider assigned",
                    rider_id=trip.rider_user_id,
                )


def _notification_user():
    user = current_user_from_token()
    if user is None:
        return None, (jsonify(error="The account is unavailable."), 401)
    if user.role not in {"CUSTOMER", "RESTAURANT", "RIDER", "ADMIN"}:
        return None, (jsonify(error="Approved account access is required."), 403)
    return user, None


@notifications_blueprint.after_request
def prevent_caching(response):
    response.headers["Cache-Control"] = "no-store"
    return response


@notifications_blueprint.get("")
@jwt_required()
def list_notifications():
    user, error = _notification_user()
    if error is not None:
        return error
    notifications = (
        db.session.execute(
            db.select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(NOTIFICATION_LIMIT)
        )
        .scalars()
        .all()
    )
    unread_count = db.session.execute(
        db.select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user.id, Notification.is_read == false())
    ).scalar_one()
    return jsonify(
        notifications=[
            {
                "id": item.id,
                "orderId": item.order_id,
                "message": item.message,
                "createdAt": item.created_at.isoformat() + "Z",
                "read": bool(item.is_read),
            }
            for item in notifications
        ],
        unreadCount=unread_count,
    )


@notifications_blueprint.post("/<int:notification_id>/read")
@jwt_required()
def read_notification(notification_id: int):
    user, error = _notification_user()
    if error is not None:
        return error
    notification = db.session.execute(
        db.select(Notification)
        .where(Notification.id == notification_id, Notification.user_id == user.id)
        .with_hint(Notification, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if notification is None:
        db.session.rollback()
        return jsonify(error="Notification not found."), 404
    notification.is_read = True
    db.session.commit()
    return jsonify(message="Notification marked as read."), 200


@notifications_blueprint.post("/read-all")
@jwt_required()
def read_all_notifications():
    user, error = _notification_user()
    if error is not None:
        return error
    db.session.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.is_read == false())
        .values(is_read=True)
        .execution_options(synchronize_session="fetch")
    )
    db.session.commit()
    return jsonify(message="All notifications marked as read."), 200
