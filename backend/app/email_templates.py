"""Render branded HTML and plain-text email templates."""

from __future__ import annotations

import json
from email.message import EmailMessage
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates" / "emails"
ENVELOPE_VERSION = 1

_env = Environment(
    loader=FileSystemLoader(TEMPLATES_DIR),
    autoescape=select_autoescape(enabled_extensions=("html",)),
    trim_blocks=True,
    lstrip_blocks=True,
)


def render_email(name: str, **context) -> tuple[str, str]:
    html = _env.get_template(f"{name}.html").render(**context)
    text = _env.get_template(f"{name}.txt").render(**context).strip() + "\n"
    return text, html


def pack_bodies(text: str, html: str | None) -> str:
    if not html:
        return text
    return json.dumps({"v": ENVELOPE_VERSION, "text": text, "html": html}, ensure_ascii=False)


def unpack_bodies(body: str) -> tuple[str, str | None]:
    if not body.startswith("{"):
        return body, None
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return body, None
    if (
        not isinstance(payload, dict)
        or payload.get("v") != ENVELOPE_VERSION
        or not isinstance(payload.get("text"), str)
    ):
        return body, None
    html = payload.get("html")
    return payload["text"], html if isinstance(html, str) and html else None


def fallback_html(subject: str, body: str) -> str:
    paragraphs = [part for part in body.strip().split("\n\n") if part]
    return _env.get_template("layout.html").render(
        subject=subject,
        preview=paragraphs[0] if paragraphs else subject,
        user_name=None,
        action_url=None,
        action_label="Open Food Delivery",
        paragraphs=paragraphs,
    )


def build_email_message(
    *, sender: str, recipient: str, subject: str, body: str, html: str | None = None
) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = recipient
    message.set_content(body)
    message.add_alternative(html or fallback_html(subject, body), subtype="html")
    return message
