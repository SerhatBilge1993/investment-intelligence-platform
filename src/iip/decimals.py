"""Exact decimal parsing for broker exports. Money and quantities never pass through floats."""

import re
from decimal import Decimal

# Space, no-break space, narrow no-break space and thin space, used as thousands separators.
_THOUSANDS_SEPARATORS = str.maketrans("", "", " " + chr(0x00A0) + chr(0x202F) + chr(0x2009))
_UNICODE_MINUS = chr(0x2212)
_NUMBER = re.compile(r"-?\d+(\.\d+)?")


class DecimalFormatError(ValueError):
    """A value that is not a number written the Swedish way."""


def parse_swedish_decimal(text: str) -> Decimal | None:
    """Parse a number written with a decimal comma, as in Swedish exports.

    An empty field is missing data and returns None, never zero. Spaces used as thousands
    separators and the Unicode minus sign are accepted. A decimal point is rejected: in a Swedish
    export it means the file is not in the expected format, and guessing could misread the value.
    """
    cleaned = text.strip().translate(_THOUSANDS_SEPARATORS).replace(_UNICODE_MINUS, "-")
    if cleaned == "":
        return None
    if "." in cleaned:
        raise DecimalFormatError(f"unexpected decimal point in {text!r}")
    normalised = cleaned.replace(",", ".", 1)
    if not _NUMBER.fullmatch(normalised):
        raise DecimalFormatError(f"not a number: {text!r}")
    return Decimal(normalised)
