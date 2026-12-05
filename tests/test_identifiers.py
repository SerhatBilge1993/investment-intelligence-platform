import pytest

from iip.identifiers import is_valid_isin


@pytest.mark.parametrize("isin", ["US0378331005", "NO0000000013", "US00000000A7", "SE0000000010"])
def test_accepts_isins_with_correct_check_digits(isin: str) -> None:
    assert is_valid_isin(isin)


@pytest.mark.parametrize(
    "isin",
    ["US0378331006", "NO0000000014", "us0378331005", "US037833100", "US03783310055", ""],
)
def test_rejects_wrong_check_digits_and_formats(isin: str) -> None:
    assert not is_valid_isin(isin)
