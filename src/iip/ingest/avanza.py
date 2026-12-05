"""Parser for Avanza's transaction export (CSV).

The format was confirmed on 2026-12-05 from masked rows of a real export: UTF-8, semicolons,
ISO dates, a decimal comma, no thousands separators, a leading minus sign and empty fields for
missing values.

The parser is strict. An unexpected header, an unknown transaction type or a value that does not
parse stops the import and names the line, so nothing is stored from a file that was misread.
Values that parse but look wrong, such as a purchase with a positive amount, are kept and reported
as issues for the data-quality page.

The account column is read only to check that the file covers a single account. Its value is
never returned, put in an error message or included in row hashes.
"""

import csv
import hashlib
import io
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from iip.decimals import DecimalFormatError, parse_swedish_decimal
from iip.identifiers import is_valid_isin

PARSER_VERSION = "avanza-transactions-v1"

EXPECTED_HEADER = (
    "Datum",
    "Konto",
    "Typ av transaktion",
    "Värdepapper/beskrivning",
    "Antal",
    "Kurs",
    "Belopp",
    "Transaktionsvaluta",
    "Courtage",
    "Valutakurs",
    "Instrumentvaluta",
    "ISIN",
    "Resultat",
)

_ACCOUNT_COLUMN = EXPECTED_HEADER.index("Konto")
_NUMERIC_COLUMNS = frozenset(
    EXPECTED_HEADER.index(name)
    for name in ("Antal", "Kurs", "Belopp", "Courtage", "Valutakurs", "Resultat")
)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_CURRENCY = re.compile(r"[A-Z]{3}")


class TransactionKind(StrEnum):
    """Transaction types used by the platform, independent of Avanza's wording."""

    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    TRANSFER_IN = "transfer_in"
    TRANSFER_OUT = "transfer_out"
    BUY = "buy"
    SELL = "sell"
    DIVIDEND = "dividend"
    WITHHOLDING_TAX = "withholding_tax"
    INTEREST_PAID = "interest_paid"


_KINDS = {
    "Insättning": TransactionKind.DEPOSIT,
    "Uttag": TransactionKind.WITHDRAWAL,
    "Köp": TransactionKind.BUY,
    "Sälj": TransactionKind.SELL,
    "Utdelning": TransactionKind.DIVIDEND,
    "Utländsk källskatt": TransactionKind.WITHHOLDING_TAX,
    "Utlåningsränta": TransactionKind.INTEREST_PAID,
}
_INTERNAL_TRANSFER = "Intern överföring"

_POSITIVE_AMOUNT = {TransactionKind.DEPOSIT, TransactionKind.DIVIDEND, TransactionKind.SELL}
_NEGATIVE_AMOUNT = {
    TransactionKind.WITHDRAWAL,
    TransactionKind.WITHHOLDING_TAX,
    TransactionKind.INTEREST_PAID,
    TransactionKind.BUY,
}
_NEEDS_ISIN = {TransactionKind.BUY, TransactionKind.SELL, TransactionKind.DIVIDEND}


class AvanzaImportError(ValueError):
    """The file cannot be imported. Nothing from it should be stored."""

    def __init__(self, message: str, line: int | None = None) -> None:
        self.line = line
        super().__init__(message if line is None else f"line {line}: {message}")


@dataclass(frozen=True, slots=True)
class Issue:
    """A row that parsed but looks wrong. The row is kept and the issue is shown to the owner."""

    line: int
    message: str


@dataclass(frozen=True, slots=True)
class Transaction:
    """One row of the export. Empty fields are None, never zero."""

    line: int
    trade_date: date
    kind: TransactionKind
    description: str
    quantity: Decimal | None
    price: Decimal | None
    amount: Decimal
    currency: str
    fee: Decimal | None
    fx_rate: Decimal | None
    instrument_currency: str | None
    isin: str | None
    avanza_result: Decimal | None
    row_hash: str


@dataclass(frozen=True, slots=True)
class ParseResult:
    transactions: tuple[Transaction, ...]
    issues: tuple[Issue, ...]
    parser_version: str = PARSER_VERSION


def parse_transactions(data: bytes) -> ParseResult:
    """Parse the bytes of a transaction export, or raise AvanzaImportError."""
    rows = _read_rows(data)
    if not rows:
        raise AvanzaImportError("the file is empty")
    if tuple(cell.strip() for cell in rows[0]) != EXPECTED_HEADER:
        raise AvanzaImportError("the header does not match Avanza's transaction export", line=1)

    accounts = {row[1].strip() for row in rows[1:] if len(row) > 1}
    if len(accounts) > 1:
        raise AvanzaImportError("the file covers more than one account")

    transactions: list[Transaction] = []
    issues: list[Issue] = []
    seen: Counter[str] = Counter()
    for line, row in enumerate(rows[1:], start=2):
        transaction, row_issues = _parse_row(row, line, seen)
        transactions.append(transaction)
        issues.extend(row_issues)
    return ParseResult(transactions=tuple(transactions), issues=tuple(issues))


def _read_rows(data: bytes) -> list[list[str]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise AvanzaImportError("the file is not UTF-8") from error
    rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=";"))
    while rows and not any(cell.strip() for cell in rows[-1]):
        rows.pop()
    return rows


def _parse_row(row: list[str], line: int, seen: Counter[str]) -> tuple[Transaction, list[Issue]]:
    if len(row) != len(EXPECTED_HEADER):
        raise AvanzaImportError(f"expected {len(EXPECTED_HEADER)} fields, got {len(row)}", line)
    cells = [cell.strip() for cell in row]
    (
        raw_date,
        _account,
        raw_kind,
        description,
        raw_quantity,
        raw_price,
        raw_amount,
        currency,
        raw_fee,
        raw_fx_rate,
        instrument_currency,
        isin,
        raw_result,
    ) = cells

    trade_date = _parse_date(raw_date, line)
    amount = _decimal(raw_amount, "Belopp", line)
    if amount is None:
        raise AvanzaImportError("the amount is missing", line)
    kind = _parse_kind(raw_kind, amount, line)
    if not _CURRENCY.fullmatch(currency):
        raise AvanzaImportError(f"transaction currency {currency!r} is not a currency code", line)
    if instrument_currency and not _CURRENCY.fullmatch(instrument_currency):
        raise AvanzaImportError(
            f"instrument currency {instrument_currency!r} is not a currency code", line
        )

    quantity = _decimal(raw_quantity, "Antal", line)
    transaction = Transaction(
        line=line,
        trade_date=trade_date,
        kind=kind,
        description=description,
        quantity=quantity,
        price=_decimal(raw_price, "Kurs", line),
        amount=amount,
        currency=currency,
        fee=_decimal(raw_fee, "Courtage", line),
        fx_rate=_decimal(raw_fx_rate, "Valutakurs", line),
        instrument_currency=instrument_currency or None,
        isin=isin or None,
        avanza_result=_decimal(raw_result, "Resultat", line),
        row_hash=_row_hash(cells, seen),
    )
    return transaction, _check(transaction)


def _parse_date(text: str, line: int) -> date:
    if not _DATE.fullmatch(text):
        raise AvanzaImportError(f"date {text!r} is not YYYY-MM-DD", line)
    try:
        return date.fromisoformat(text)
    except ValueError as error:
        raise AvanzaImportError(f"date {text!r} does not exist", line) from error


def _parse_kind(text: str, amount: Decimal, line: int) -> TransactionKind:
    if text == _INTERNAL_TRANSFER:
        if amount > 0:
            return TransactionKind.TRANSFER_IN
        if amount < 0:
            return TransactionKind.TRANSFER_OUT
        raise AvanzaImportError("an internal transfer of zero has no direction", line)
    try:
        return _KINDS[text]
    except KeyError as error:
        raise AvanzaImportError(f"unknown transaction type {text!r}", line) from error


def _decimal(text: str, column: str, line: int) -> Decimal | None:
    try:
        return parse_swedish_decimal(text)
    except DecimalFormatError as error:
        raise AvanzaImportError(f"{column}: {error}", line) from error


def _check(transaction: Transaction) -> list[Issue]:
    """Flag values that parse but contradict what the transaction type implies."""
    kind, line = transaction.kind, transaction.line
    issues = []
    if kind in _POSITIVE_AMOUNT and transaction.amount <= 0:
        issues.append(Issue(line, f"{kind} should have a positive amount"))
    if kind in _NEGATIVE_AMOUNT and transaction.amount >= 0:
        issues.append(Issue(line, f"{kind} should have a negative amount"))
    if kind is TransactionKind.BUY and (transaction.quantity is None or transaction.quantity <= 0):
        issues.append(Issue(line, "a purchase should have a positive quantity"))
    if kind is TransactionKind.SELL and (transaction.quantity is None or transaction.quantity >= 0):
        issues.append(Issue(line, "a sale should have a negative quantity"))
    if kind in _NEEDS_ISIN and transaction.isin is None:
        issues.append(Issue(line, f"{kind} has no ISIN"))
    if transaction.isin is not None and not is_valid_isin(transaction.isin):
        issues.append(Issue(line, f"ISIN {transaction.isin!r} has a wrong format or check digit"))
    return issues


def _row_hash(cells: list[str], seen: Counter[str]) -> str:
    """Hash the row without the account column, so a re-import recognises rows it already has.

    Two identical rows on the same day are both real, so each copy gets its occurrence number.
    Numbers are normalised first, so `10,50` and `10,5` hash the same.
    """
    normalised = [
        _normalise(cell) if index in _NUMERIC_COLUMNS else cell
        for index, cell in enumerate(cells)
        if index != _ACCOUNT_COLUMN
    ]
    content = "\x1f".join(normalised)
    seen[content] += 1
    return hashlib.sha256(f"{content}\x1e{seen[content]}".encode()).hexdigest()


def _normalise(text: str) -> str:
    value = parse_swedish_decimal(text)
    return "" if value is None else format(value.normalize(), "f")
