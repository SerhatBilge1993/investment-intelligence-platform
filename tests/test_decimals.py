from decimal import Decimal

import pytest

from iip.decimals import DecimalFormatError, parse_swedish_decimal


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1234,56", Decimal("1234.56")),
        ("-0,5", Decimal("-0.5")),
        ("5000", Decimal("5000")),
        ("10,422385", Decimal("10.422385")),
        (" 42 ", Decimal("42")),
        ("1 234,5", Decimal("1234.5")),
        ("1" + chr(0x00A0) + "234,5", Decimal("1234.5")),
        (chr(0x2212) + "3", Decimal("-3")),
    ],
)
def test_parses_swedish_numbers_exactly(text: str, expected: Decimal) -> None:
    value = parse_swedish_decimal(text)

    assert value == expected
    assert isinstance(value, Decimal)


@pytest.mark.parametrize("text", ["", "   "])
def test_empty_is_missing_not_zero(text: str) -> None:
    assert parse_swedish_decimal(text) is None


@pytest.mark.parametrize("text", ["1.5", "1,234,5", "abc", "1,", ",5", "--1", "1e3"])
def test_rejects_anything_else(text: str) -> None:
    with pytest.raises(DecimalFormatError):
        parse_swedish_decimal(text)
