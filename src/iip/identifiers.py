"""Checks for security identifiers."""

import re

_ISIN = re.compile(r"[A-Z]{2}[A-Z0-9]{9}[0-9]")


def is_valid_isin(value: str) -> bool:
    """Return whether `value` is an ISIN with a correct check digit (ISO 6166)."""
    if not _ISIN.fullmatch(value):
        return False
    digits = "".join(str(int(character, 36)) for character in value[:-1])
    total = 0
    for position, character in enumerate(reversed(digits)):
        digit = int(character)
        if position % 2 == 0:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return (10 - total % 10) % 10 == int(value[-1])
