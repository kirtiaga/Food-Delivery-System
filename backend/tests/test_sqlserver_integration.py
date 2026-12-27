"""Run selected API tests against a disposable, migrated SQL Server database."""

import os

import pytest
from sqlalchemy.engine import make_url

from backend.app import create_app
from backend.app.extensions import db
from backend.tests import test_account_notifications_payments as account
from backend.tests import test_delivery_workflow_improvements as workflow
from backend.tests import test_email_outbox as outbox
from backend.tests import test_full_order_lifecycle as lifecycle
from backend.tests import test_location_precision as precision
from backend.tests import test_ordering as ordering
from backend.tests import test_payment_expiry as expiry
from backend.tests import test_rider_verification as verification

world = workflow.world
mailbox = account.mailbox
stripe = account.stripe
test_password_reset_is_generic_single_use_and_revokes_sessions = (
    account.test_password_reset_is_generic_single_use_and_revokes_sessions
)
test_expired_and_superseded_reset_tokens_and_pending_account = (
    account.test_expired_and_superseded_reset_tokens_and_pending_account
)
test_notifications_follow_order_lifecycle_and_are_private = (
    account.test_notifications_follow_order_lifecycle_and_are_private
)
test_webhook_verification_and_paid_online_delivery = (
    account.test_webhook_verification_and_paid_online_delivery
)
test_paid_cancellation_refunds_once_and_retries_failures = (
    account.test_paid_cancellation_refunds_once_and_retries_failures
)
test_removed_menu_item_name_can_be_reused_and_history_is_preserved = (
    account.test_removed_menu_item_name_can_be_reused_and_history_is_preserved
)
test_cancelling_assigned_express_order_releases_rider = (
    workflow.test_cancelling_assigned_express_order_releases_rider
)
test_restaurant_rejection_cancels_only_trip_without_remaining_orders = (
    workflow.test_restaurant_rejection_cancels_only_trip_without_remaining_orders
)
test_restaurant_soft_deletes_menu_item_and_preserves_order_history = (
    workflow.test_restaurant_soft_deletes_menu_item_and_preserves_order_history
)
test_order_lifecycle_from_customer_checkout_to_review = (
    lifecycle.test_order_lifecycle_from_customer_checkout_to_review
)
test_cancelled_saver_member_does_not_use_batch_capacity = (
    ordering.test_cancelled_saver_member_does_not_use_batch_capacity
)
test_saver_batch_closes_at_four_orders_and_fifth_starts_another = (
    ordering.test_saver_batch_closes_at_four_orders_and_fifth_starts_another
)

setup = verification.setup
test_pending_rider_is_restricted_until_documents_are_verified = (
    verification.test_pending_rider_is_restricted_until_documents_are_verified
)
test_documents_are_private_and_uploads_are_validated = (
    verification.test_documents_are_private_and_uploads_are_validated
)
test_rejected_bicycle_rider_can_resubmit_and_history_is_retained = (
    verification.test_rejected_bicycle_rider_can_resubmit_and_history_is_retained
)
test_admin_history_includes_legacy_accounts_and_filters_roles = (
    verification.test_admin_history_includes_legacy_accounts_and_filters_roles
)

smtp = outbox.smtp
service = precision.service
test_failed_order_email_is_persisted_and_retried_once = (
    outbox.test_failed_order_email_is_persisted_and_retried_once
)
test_claimed_email_is_recovered_after_worker_stops = (
    outbox.test_claimed_email_is_recovered_after_worker_stops
)
test_unpaid_online_order_expires_and_releases_trip = (
    expiry.test_unpaid_online_order_expires_and_releases_trip
)
test_expiry_preserves_paid_orders_with_or_without_webhook = (
    expiry.test_expiry_preserves_paid_orders_with_or_without_webhook
)
test_approximate_locations_are_excluded_from_saver_batches = (
    precision.test_approximate_locations_are_excluded_from_saver_batches
)
test_shared_rate_limit_waits_and_times_out = precision.test_shared_rate_limit_waits_and_times_out


def test_sqlserver_shared_geocoding_cache(app):
    from decimal import Decimal

    from backend.app import geocoding_store

    key = ("https://geocoder.example.test/search", "test address")
    with app.app_context():
        point = geocoding_store.Location(Decimal("26.910000"), Decimal("75.780000"), "APPROXIMATE")
        geocoding_store.write_cache(key, point, 60)
        found, cached = geocoding_store.read_cache(key)
        assert found and cached == point
        assert cached.precision == "APPROXIMATE"
        geocoding_store.wait_for_request(key[0])
        geocoding_store.wait_for_request(key[0])


SQLSERVER_TEST_URL = os.environ.get("SQLSERVER_TEST_URL", "")

pytestmark = pytest.mark.skipif(
    not SQLSERVER_TEST_URL, reason="SQLSERVER_TEST_URL is not configured"
)


def _clear_database() -> None:
    db.session.rollback()
    db.session.remove()
    # Disable constraints only while clearing this dedicated test database.
    tables = list(reversed(db.metadata.sorted_tables))
    with db.engine.begin() as connection:
        for table in tables:
            connection.exec_driver_sql(f"ALTER TABLE dbo.[{table.name}] NOCHECK CONSTRAINT ALL")
        for table in tables:
            connection.exec_driver_sql(f"DELETE FROM dbo.[{table.name}]")
        for table in tables:
            connection.exec_driver_sql(
                f"ALTER TABLE dbo.[{table.name}] WITH CHECK CHECK CONSTRAINT ALL"
            )


@pytest.fixture
def app():
    url = make_url(SQLSERVER_TEST_URL)
    if url.get_backend_name() != "mssql" or not (url.database or "").startswith("FoodDelivery_CI"):
        pytest.fail("SQL Server integration tests require a dedicated FoodDelivery_CI database.")

    application = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": SQLSERVER_TEST_URL,
            "JWT_SECRET_KEY": "test-secret-key-long-enough-for-hs256-tests",
            "JWT_COOKIE_SECURE": False,
            "SMTP_HOST": "",
            "SMTP_FROM": "",
            "GEOCODING_URL": "",
            "GOOGLE_MAPS_SERVER_API_KEY": "",
            "GOOGLE_MAPS_BROWSER_API_KEY": "",
        }
    )
    with application.app_context():
        _clear_database()
    try:
        yield application
    finally:
        with application.app_context():
            _clear_database()
            db.engine.dispose()
