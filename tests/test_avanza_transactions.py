"""Tests for the Avanza transaction parser. All data is invented (see tests/fixtures/README.md)."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from iip.ingest.avanza import (
    EXPECTED_HEADER,
    PARSER_VERSION,
    AvanzaImportError,
    TransactionKind,
    parse_transactions,
)

FIXTURE = Path(__file__).parent / "fixtures" / "avanza" / "transaktioner_syntetiska.csv"
HEADER = ";".join(EXPECTED_HEADER)


def csv_bytes(*rows: str, header: str = HEADER) -> bytes:
    return "\n".join([header, *rows]).encode("utf-8")


def row(
    kind: str = "Insättning",
    amount: str = "100",
    *,
    day: str = "2026-01-02",
    account: str = "1111111",
    description: str = "Test",
    quantity: str = "",
    price: str = "",
    currency: str = "SEK",
    isin: str = "",
) -> str:
    return ";".join(
        [day, account, kind, description, quantity, price, amount, currency, "", "", "", isin, ""]
    )


def test_parses_every_transaction_type_in_the_fixture() -> None:
    result = parse_transactions(FIXTURE.read_bytes())

    assert result.parser_version == PARSER_VERSION
    assert result.issues == ()
    assert [transaction.kind for transaction in result.transactions] == [
        TransactionKind.BUY,
        TransactionKind.SELL,
        TransactionKind.DIVIDEND,
        TransactionKind.WITHHOLDING_TAX,
        TransactionKind.DEPOSIT,
        TransactionKind.TRANSFER_OUT,
        TransactionKind.TRANSFER_IN,
        TransactionKind.WITHDRAWAL,
        TransactionKind.INTEREST_PAID,
    ]


def test_a_purchase_keeps_exact_decimals_and_its_currencies() -> None:
    purchase = parse_transactions(FIXTURE.read_bytes()).transactions[0]

    assert purchase.line == 2
    assert purchase.trade_date == date(2026, 11, 20)
    assert purchase.description == "Testbolaget Inc"
    assert purchase.quantity == Decimal("10")
    assert purchase.price == Decimal("101.5")
    assert purchase.amount == Decimal("-10627.39")
    assert purchase.currency == "SEK"
    assert purchase.fee == Decimal("48.67")
    assert purchase.fx_rate == Decimal("10.422385")
    assert purchase.instrument_currency == "USD"
    assert purchase.isin == "US00000000A7"
    assert purchase.avanza_result is None


def test_a_sale_has_a_negative_quantity_and_avanzas_result() -> None:
    sale = parse_transactions(FIXTURE.read_bytes()).transactions[1]

    assert sale.quantity == Decimal("-50")
    assert sale.amount == Decimal("8337.92")
    assert sale.avanza_result == Decimal("1234.567891")


def test_empty_fields_are_missing_not_zero() -> None:
    dividend = parse_transactions(FIXTURE.read_bytes()).transactions[2]

    assert dividend.price == Decimal("3.25")
    assert dividend.fee is None
    assert dividend.fx_rate is None
    assert dividend.avanza_result is None


def test_internal_transfers_get_their_direction_from_the_amount() -> None:
    transactions = parse_transactions(
        csv_bytes(row("Intern överföring", "2500"), row("Intern överföring", "-1000"))
    ).transactions

    assert [t.kind for t in transactions] == [
        TransactionKind.TRANSFER_IN,
        TransactionKind.TRANSFER_OUT,
    ]


def test_a_byte_order_mark_is_accepted() -> None:
    data = chr(0xFEFF).encode() + csv_bytes(row())

    assert len(parse_transactions(data).transactions) == 1


def test_trailing_blank_lines_are_ignored() -> None:
    assert len(parse_transactions(csv_bytes(row(), "", ";;;")).transactions) == 1


def test_the_account_number_never_leaves_the_parser() -> None:
    result = parse_transactions(csv_bytes(row(account="5550001")))

    assert "5550001" not in repr(result)


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "the file is empty"),
        ("å".encode("latin-1"), "the file is not UTF-8"),
        (csv_bytes(row(), header=HEADER.replace("Kurs", "Pris")), "line 1: the header"),
        (csv_bytes(row("Fusion")), "line 2: unknown transaction type 'Fusion'"),
        (csv_bytes(row(day="05/01/2026")), "line 2: date '05/01/2026' is not YYYY-MM-DD"),
        (csv_bytes(row(day="2026-02-30")), "line 2: date '2026-02-30' does not exist"),
        (csv_bytes(row(amount="")), "line 2: the amount is missing"),
        (csv_bytes(row(amount="1.5")), "line 2: Belopp: unexpected decimal point"),
        (csv_bytes(row(currency="kr")), "line 2: transaction currency 'kr'"),
        (csv_bytes(row("Intern överföring", "0")), "line 2: an internal transfer of zero"),
        (csv_bytes("2026-01-02;1111111;Insättning"), "line 2: expected 13 fields, got 3"),
        (csv_bytes(row(), row(account="2222222")), "the file covers more than one account"),
    ],
)
def test_a_file_that_cannot_be_read_safely_stops_the_import(data: bytes, message: str) -> None:
    with pytest.raises(AvanzaImportError, match="^" + message.replace("(", r"\(")):
        parse_transactions(data)


def test_errors_do_not_reveal_account_numbers() -> None:
    with pytest.raises(AvanzaImportError) as error:
        parse_transactions(csv_bytes(row(account="5550001"), row(account="5550002")))

    assert "555000" not in str(error.value)


def test_suspicious_values_are_kept_and_reported() -> None:
    result = parse_transactions(
        csv_bytes(
            row("Köp", "100", quantity="5", price="20", isin="SE0000000010"),
            row("Sälj", "250", quantity="5", price="50", isin="SE0000000011"),
            row("Utdelning", "40"),
        )
    )

    assert len(result.transactions) == 3
    assert [(issue.line, issue.message) for issue in result.issues] == [
        (2, "buy should have a negative amount"),
        (3, "a sale should have a negative quantity"),
        (3, "ISIN 'SE0000000011' has a wrong format or check digit"),
        (4, "dividend has no ISIN"),
    ]


def test_row_hashes_are_stable_and_ignore_the_account() -> None:
    first = parse_transactions(csv_bytes(row(account="1111111", amount="10,50")))
    second = parse_transactions(csv_bytes(row(account="3333333", amount="10,5")))

    assert first.transactions[0].row_hash == second.transactions[0].row_hash


def test_identical_rows_get_different_hashes() -> None:
    transactions = parse_transactions(csv_bytes(row(), row())).transactions

    assert transactions[0].row_hash != transactions[1].row_hash


def test_reimporting_a_file_gives_the_same_hashes() -> None:
    first = parse_transactions(FIXTURE.read_bytes())
    second = parse_transactions(FIXTURE.read_bytes())

    assert [t.row_hash for t in first.transactions] == [t.row_hash for t in second.transactions]
