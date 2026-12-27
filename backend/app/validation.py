import re

EMAIL_MAX_LENGTH = 254
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_valid_email(value: str) -> bool:
    return len(value) <= EMAIL_MAX_LENGTH and EMAIL_PATTERN.fullmatch(value) is not None


def utf16_length(value: str) -> int | None:
    """Return the number of UTF-16 code units, or None for invalid Unicode."""
    try:
        return len(value.encode("utf-16-le")) // 2
    except UnicodeEncodeError:
        return None
