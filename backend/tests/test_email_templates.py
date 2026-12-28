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


def test_password_reset_template_keeps_plain_link_and_html_button():
    text, html = render_email(
        "password_reset",
        subject="Reset your Food Delivery password",
        preview="Reset your password",
        user_name=None,
        action_url="https://food.example.test/reset-password#token=abc",
        action_label="Reset your password",
        reset_url="https://food.example.test/reset-password#token=abc",
    )
    assert "expires in 30 minutes" in text
    assert "https://food.example.test/reset-password#token=abc" in text
    assert "Reset your password" in html
    assert "https://food.example.test/reset-password#token=abc" in html
    assert "Hello," not in text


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
