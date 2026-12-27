import re
from collections.abc import Callable, Iterable
from typing import Any

TAB_ID = re.compile(r"[a-f0-9]{32}")
TAB_PATH = re.compile(r"^/api/tabs/([^/]+)(/.*)$")
TOKEN_COOKIES = ("access_token_cookie", "refresh_token_cookie")
CSRF_COOKIES = ("csrf_access_token", "csrf_refresh_token")
AUTH_COOKIES = TOKEN_COOKIES + CSRF_COOKIES


def tab_cookie_header(header: str, tab_id: str) -> str:
    """Scope an authentication cookie to one browser tab."""
    name, separator, rest = header.partition("=")
    if not separator or name not in AUTH_COOKIES:
        return header
    parts = rest.split(";")
    if name in TOKEN_COOKIES:
        path = f"/api/tabs/{tab_id}"
        if name == "refresh_token_cookie":
            path += "/auth"
        for index in range(1, len(parts)):
            if parts[index].strip().lower().startswith("path="):
                parts[index] = f" Path={path}"
                break
        else:
            parts.append(f" Path={path}")
    return f"{name}_{tab_id}=" + ";".join(parts)


class TabSessionMiddleware:
    """Map tab-specific HttpOnly cookies onto the existing JWT cookie authentication."""

    def __init__(self, app: Callable[..., Iterable[bytes]]) -> None:
        self.app = app

    def __call__(
        self, environ: dict[str, Any], start_response: Callable[..., Any]
    ) -> Iterable[bytes]:
        path = environ.get("PATH_INFO", "")
        match = TAB_PATH.match(path)
        if match is None:
            return self.app(environ, start_response)

        tab_id, rest = match.groups()
        if not TAB_ID.fullmatch(tab_id):
            start_response(
                "400 Bad Request",
                [("Content-Type", "application/json"), ("Cache-Control", "no-store")],
            )
            return [b'{"error":"Invalid tab session."}']

        scoped = dict(environ)
        scoped["PATH_INFO"] = f"/api{rest}"
        scoped["food_delivery.tab_id"] = tab_id

        cookies: list[str] = []
        suffix = f"_{tab_id}"
        for part in environ.get("HTTP_COOKIE", "").split(";"):
            part = part.strip()
            if not part:
                continue
            name, separator, value = part.partition("=")
            if name in AUTH_COOKIES:
                continue
            if name.endswith(suffix) and name[: -len(suffix)] in AUTH_COOKIES:
                cookies.append(f"{name[: -len(suffix)]}{separator}{value}")
            else:
                cookies.append(part)
        if cookies:
            scoped["HTTP_COOKIE"] = "; ".join(cookies)
        else:
            scoped.pop("HTTP_COOKIE", None)

        def scoped_start_response(
            status: str, headers: list[tuple[str, str]], exc_info: Any = None
        ) -> Any:
            rewritten = [
                (key, tab_cookie_header(value, tab_id) if key.lower() == "set-cookie" else value)
                for key, value in headers
            ]
            return start_response(status, rewritten, exc_info)

        return self.app(scoped, scoped_start_response)
