# app/models.py
# Input contracts for every request that crosses the client -> API boundary (TB1).
#
# Rules (see SECURITY.md R-14, R-15, R-17, R-20):
#   - Money: Decimal, > 0, <= 10000.00, at most 2 decimal places, no NaN/Infinity.
#   - Currency: closed set, never free text (it becomes part of the FX URL).
#   - Names and descriptions: ASCII allowlist, so homoglyphs (e.g. Cyrillic U+0430)
#     and control characters are rejected by construction.
#   - Emails: RFC-aware EmailStr, ASCII only.
#   - Passwords: length range only; characters are deliberately NOT restricted.
# Schema violations become HTTP 422 through FastAPI's normal validation handling.

from decimal import Decimal
from typing import Annotated, Literal

from fastapi import Path
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)

MAX_AMOUNT = Decimal("10000.00")

Money = Annotated[
    Decimal,
    Field(gt=0, le=MAX_AMOUNT, decimal_places=2, allow_inf_nan=False),
]

Currency = Literal["EUR", "USD", "GBP"]

# 1-40 chars, starts and ends with a letter or digit; inside also space . _ -
NAME_PATTERN = r"^[A-Za-z0-9](?:[A-Za-z0-9 ._-]{0,38}[A-Za-z0-9])?$"
MemberName = Annotated[str, StringConstraints(strict=True, pattern=NAME_PATTERN)]
GroupName = MemberName

# 0-200 chars from the same restrictive alphabet, plus comma
Description = Annotated[
    str, StringConstraints(strict=True, max_length=200, pattern=r"^[A-Za-z0-9 .,_-]*$")
]


def _ascii_only(value: str) -> str:
    if not value.isascii():
        raise ValueError("only ASCII characters are allowed")
    return value


Email = Annotated[EmailStr, Field(max_length=254), AfterValidator(_ascii_only)]


def _no_control_chars(value: str) -> str:
    if any(not ch.isprintable() for ch in value):
        raise ValueError("control characters are not allowed")
    return value


Password = Annotated[
    str,
    StringConstraints(strict=True, min_length=8, max_length=128),
    AfterValidator(_no_control_chars),
]

# Path parameter: positive, fits a signed 32-bit integer
GroupId = Annotated[int, Path(gt=0, le=2**31 - 1)]


class _Request(BaseModel):
    # Unknown fields are an error, and validated input cannot be changed later.
    model_config = ConfigDict(extra="forbid", frozen=True)


class CredentialsIn(_Request):
    email: Email
    password: Password


class GroupIn(_Request):
    name: GroupName


class ExpenseIn(_Request):
    amount: Money
    payer: MemberName
    payer_email: Email
    description: Description = ""
    currency: Currency = "EUR"


class SettlementIn(_Request):
    from_user: Email
    to_user: Email
    amount: Money
    webhook_url: str = ""


class RefundIn(_Request):
    user_email: Email
    amount: Money


# Report import: the raw body is capped before it is parsed
MAX_REPORT_BYTES = 1024 * 1024
MAX_REPORT_ROWS = 500


class ReportIn(_Request):
    expenses: Annotated[list[ExpenseIn], Field(max_length=MAX_REPORT_ROWS)]


# Receipt uploads (checked in the handler, since the bytes are not a JSON schema)
MAX_RECEIPT_BYTES = 5 * 1024 * 1024
RECEIPT_MAGIC = {
    b"\x89PNG\r\n\x1a\n": "png",
    b"\xff\xd8\xff": "jpg",
    b"%PDF-": "pdf",
}


def sniff_receipt_type(head: bytes) -> str | None:
    """Return the receipt type from its magic bytes, or None if not allowed.

    Needs the first 512 bytes: a tar starts with its first member's name, so a
    member called "%PDF-x" looks like a PDF until the tar signature is checked.
    """
    if head[257:262] == b"ustar":
        return None
    for magic, kind in RECEIPT_MAGIC.items():
        if head.startswith(magic):
            return kind
    return None
