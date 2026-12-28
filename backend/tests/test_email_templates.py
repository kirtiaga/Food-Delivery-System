from backend.app.email_templates import (
    build_email_message,
    fallback_html,
    pack_bodies,
    render_email,
    unpack_bodies,
)


def test_templates_escape_user_content_in_html_but_not_plain_text():
    text, html = render_email(
        "order_update",
        subject="Order update",
        preview="Order update",
        user_name='<script>alert("xss")</script>',
        action_url="https://food.example.test/orders/1",
        action_label="Open Food Delivery",
        intro="Your order FD-1 has been placed.",
        status_label="Order placed",
        detail="The restaurant has received your order and will confirm it shortly.",
        order_number="FD-1",
        summary={
            "restaurant": "<b>Evil Kitchen</b>",
            "line_items": [{"name": "Soup <img>", "quantity": 1, "line_total": "10.00"}],
            "delivery_label": "Delivery (Express)",
            "delivery_fee": "40.00",
            "total": "50.00",
        },
        payment="Payment: INR 50.00 to be paid on delivery.",
        closing=None,
    )
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "&lt;b&gt;Evil Kitchen&lt;/b&gt;" in html
    assert "&lt;img&gt;" in html
    assert '<script>alert("xss")</script>' in text
    assert "Soup <img>" in text
    assert "Open Food Delivery: https://food.example.test/orders/1" in text
    assert 'href="https://food.example.test/orders/1"' in html
    assert "Order placed" in html
    assert "The restaurant has received your order" in html


def test_preparing_and_prepared_emails_use_the_shared_order_format():
    summary = {
        "restaurant": "Jaipur Spice House",
        "line_items": [{"name": "Paneer Bowl", "quantity": 1, "line_total": "180.00"}],
        "delivery_label": "Delivery (Express)",
        "delivery_fee": "40.00",
        "total": "220.00",
    }
    for status_label, intro, detail in (
        (
            "Preparing your food",
            "Your order FD-1042 is being prepared.",
            "The kitchen is preparing your food now.",
        ),
        (
            "Ready for pickup",
            "Your order FD-1042 has been prepared and is ready for pickup.",
            "Your food has been prepared and is waiting for the rider to pick it up.",
        ),
    ):
        text, html = render_email(
            "order_update",
            subject=f"Food Delivery: {intro}",
            preview=intro,
            user_name="Kirti",
            action_url="https://food.example.test/orders/42",
            action_label="Open Food Delivery",
            intro=intro,
            status_label=status_label,
            detail=detail,
            order_number="FD-1042",
            summary=summary,
            payment="Payment: INR 220.00 to be paid on delivery.",
            closing=None,
        )
        assert status_label in text
        assert status_label in html
        assert intro in text
        assert detail in html
        assert "Paneer Bowl" in text
        assert "Total: INR 220.00" in text
        assert "Jaipur Spice House" in html


def test_password_reset_template_keeps_plain_link_and_html_button():
    paragraphs = [
        (
            "Use the following link to reset your password. "
            "This link expires in 30 minutes and can be used only once."
        ),
        "If you did not request a password reset, you can ignore this email.",
    ]
    text, html = render_email(
        "password_reset",
        subject="Reset your Food Delivery password",
        preview="Reset your password",
        user_name=None,
        action_url="https://food.example.test/reset-password#token=abc",
        action_label="Reset your password",
        paragraphs=paragraphs,
    )
    for paragraph in paragraphs:
        assert paragraph in text
        assert paragraph in html
    assert "https://food.example.test/reset-password#token=abc" in text
    assert "Reset your password" in html
    assert "https://food.example.test/reset-password#token=abc" in html
    assert "Hello," not in text


def test_html_and_plain_application_copy_match():
    paragraphs = [
        "Thank you for applying to Food Delivery as a rider.",
        "Your rider application is awaiting admin approval.",
        "Sign in to upload and submit your verification documents.",
    ]
    text, html = render_email(
        "application_received",
        subject="Application received",
        preview="Application received",
        user_name="Kirti",
        action_url="https://food.example.test/",
        action_label="Open Food Delivery",
        paragraphs=paragraphs,
    )
    for paragraph in paragraphs:
        assert paragraph in text
        assert paragraph in html


def test_cancelled_and_rejected_badges_use_danger_colour():
    _, html = render_email(
        "order_update",
        subject="Cancelled",
        preview="Cancelled",
        user_name="Kirti",
        action_url="https://food.example.test/orders/1",
        action_label="Open Food Delivery",
        intro="Your order FD-1 has been cancelled.",
        status_label="Cancelled",
        status_tone="danger",
        detail=None,
        order_number="FD-1",
        summary=None,
        payment="Payment: cancelled.",
        closing=None,
    )
    assert "#b42318" in html
    assert "#e7f6f1" not in html


def test_outbox_envelope_round_trips_html_and_legacy_plain_text():
    packed = pack_bodies("Hello\n", "<p>Hello</p>")
    text, html = unpack_bodies(packed)
    assert text == "Hello\n"
    assert html == "<p>Hello</p>"
    assert unpack_bodies("legacy body") == ("legacy body", None)
    assert unpack_bodies("{not-json") == ("{not-json", None)


def test_build_email_message_is_multipart_and_wraps_legacy_plain_text():
    message = build_email_message(
        sender="noreply@example.test",
        recipient="customer@example.test",
        subject="Subject",
        body="Hello there.\n",
    )
    assert message.get_content_type() == "multipart/alternative"
    assert message.get_body(preferencelist=("plain",)).get_content() == "Hello there.\n"
    html = message.get_body(preferencelist=("html",)).get_content()
    assert "Hello there." in html
    assert "Food Delivery" in html
    assert "<script>" not in fallback_html("Subject", "<script>x</script>")
    assert "&lt;script&gt;" in fallback_html("Subject", "<script>x</script>")
