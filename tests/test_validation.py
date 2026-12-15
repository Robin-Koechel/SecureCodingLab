# tests/test_validation.py
# Regression tests for the request-boundary input contracts (Task 5, SECURITY.md
# R-14, R-15, R-17, R-20). Every abuse case here was accepted by the old
# query-parameter endpoints and must now be rejected.
import pytest

from app.models import MAX_RECEIPT_BYTES
from app.routers import expenses

pytestmark = pytest.mark.security

CYRILLIC_A = "\u0430"  # looks exactly like Latin "a"

VALID_EXPENSE = {
    "amount": "12.50",
    "payer": "alice",
    "payer_email": "alice@example.com",
    "description": "Pizza on Friday",
    "currency": "EUR",
}


def post_expense(client, **overrides):
    return client.post("/api/groups/1/expenses", json=VALID_EXPENSE | overrides)


@pytest.fixture
def no_fx_calls(monkeypatch):
    """Fail the test if the FX service would be contacted."""

    def forbidden(*args, **kwargs):
        raise AssertionError("no outbound FX request expected")

    monkeypatch.setattr(expenses.requests, "get", forbidden)


# --- Money ------------------------------------------------------------------


@pytest.mark.parametrize(
    "amount",
    [
        -500,  # the classic: a negative expense reverses debts
        -0.01,
        0,
        "0.00",
        0.001,  # more than two decimal places
        "12.345",
        10000.01,  # just above the cap
        1_000_000,
        "NaN",
        "Infinity",
        "-Infinity",
        "abc",
        None,
        [],
    ],
)
def test_invalid_amount_rejected(client, amount):
    assert post_expense(client, amount=amount).status_code == 422


@pytest.mark.parametrize("raw", ["1e309", "-1e309", "NaN", "Infinity"])
def test_non_finite_json_number_rejected(client, raw):
    # JSON numbers that Python's json parser turns into inf/nan floats
    body = f'{{"amount": {raw}, "payer": "alice", "payer_email": "alice@example.com"}}'
    r = client.post(
        "/api/groups/1/expenses",
        content=body,
        headers={"Content-Type": "application/json"},
    )
    assert r.status_code == 422


@pytest.mark.parametrize(
    "amount", [0.01, "0.01", 1, "12.5", "9999.99", 10000, "10000.00"]
)
def test_valid_amount_accepted(client, amount):
    assert post_expense(client, amount=amount).status_code == 200


# --- Names, descriptions and emails -----------------------------------------


@pytest.mark.parametrize(
    "payer",
    [
        f"{CYRILLIC_A}lice",  # homoglyph: renders as "alice"
        f"b{CYRILLIC_A}b",
        "alice\n",  # control characters / log injection
        "ali\x00ce",
        "alice\u200b",  # zero-width space
        "Jos\u00e9",  # non-ASCII is outside the allowlist
        "",
        " alice",  # leading / trailing space
        "alice ",
        "-alice",
        "a" * 41,  # one longer than the limit
        "alice'; --",
        "<script>",
        123,  # wrong type, no silent coercion
    ],
)
def test_invalid_payer_rejected(client, payer):
    assert post_expense(client, payer=payer).status_code == 422


@pytest.mark.parametrize("payer", ["a", "Alice", "alice b", "alice.b_c-d", "a" * 40])
def test_valid_payer_accepted(client, payer):
    assert post_expense(client, payer=payer).status_code == 200


@pytest.mark.parametrize(
    "description",
    ["line1\nline2", "caf\u00e9", f"{CYRILLIC_A}pple", "x" * 201, "<b>bold</b>"],
)
def test_invalid_description_rejected(client, description):
    assert post_expense(client, description=description).status_code == 422


@pytest.mark.parametrize("description", ["", "Pizza, drinks and taxi", "x" * 200])
def test_valid_description_accepted(client, description):
    assert post_expense(client, description=description).status_code == 200


@pytest.mark.parametrize(
    "email",
    [
        f"{CYRILLIC_A}lice@example.com",
        f"alice@ex{CYRILLIC_A}mple.com",
        "alice",
        "alice@",
        "@example.com",
        "alice@example.com\n",
        "a" * 250 + "@example.com",
        "",
    ],
)
def test_invalid_email_rejected(client, email):
    assert post_expense(client, payer_email=email).status_code == 422


# --- Currency ---------------------------------------------------------------


@pytest.mark.parametrize(
    "currency", ["JPY", "eur", "EUR ", "", "USD&to=EUR", "../admin", None]
)
def test_invalid_currency_rejected_without_fx_call(client, no_fx_calls, currency):
    assert post_expense(client, currency=currency).status_code == 422


def test_allowed_currency_converted(client, monkeypatch):
    class FakeResponse:
        def json(self):
            return {"rate": 1.1}

    monkeypatch.setattr(expenses.requests, "get", lambda *a, **kw: FakeResponse())
    assert post_expense(client, currency="USD").status_code == 200


# --- Request shape and identifiers ------------------------------------------


def test_unknown_field_rejected(client):
    assert post_expense(client, is_admin=True).status_code == 422


def test_query_parameters_no_longer_accepted(client):
    r = client.post(
        "/api/groups/1/expenses",
        params={"amount": -500, "payer": "alice", "payer_email": "alice@example.com"},
    )
    assert r.status_code == 422


@pytest.mark.parametrize("group_id", ["0", "-1", str(2**31), "abc", "1.5"])
def test_invalid_group_id_rejected(client, group_id):
    r = client.post(f"/api/groups/{group_id}/expenses", json=VALID_EXPENSE)
    assert r.status_code == 422


# --- Other endpoints using the same types -----------------------------------


@pytest.mark.parametrize(
    ("path", "body"),
    [
        (
            "/api/groups/1/settle",
            {"from_user": "a@example.com", "to_user": "b@example.com", "amount": -500},
        ),
        (
            "/api/groups/1/settle",
            {
                "from_user": f"{CYRILLIC_A}@example.com",
                "to_user": "b@example.com",
                "amount": 5,
            },
        ),
        ("/admin/refund", {"user_email": "a@example.com", "amount": "NaN"}),
        ("/admin/refund", {"user_email": "a@example.com", "amount": 10000.01}),
        ("/api/groups", {"name": f"Fl{CYRILLIC_A}tmates"}),
        ("/api/groups", {"name": "x" * 41}),
        ("/api/register", {"email": "a@example.com", "password": "short"}),
        ("/api/register", {"email": "a@example.com", "password": "x" * 129}),
        ("/api/register", {"email": "a@example.com", "password": "pass\nword123"}),
        ("/api/login", {"email": "not-an-email", "password": "whatever123"}),
    ],
)
def test_other_endpoints_reject_invalid_input(client, path, body):
    assert client.post(path, json=body).status_code == 422


def test_password_characters_not_restricted(client):
    # Passwords only have a length range; restricting characters would weaken them.
    r = client.post(
        "/api/register",
        json={"email": "a@example.com", "password": "p\u00e4ss w\u00f6rd \u20ac!"},
    )
    assert r.status_code == 200


# --- Receipt uploads ----------------------------------------------------------

PNG = b"\x89PNG\r\n\x1a\n"
JPEG = b"\xff\xd8\xff\xe0"
PDF = b"%PDF-1.7\n"


def upload(client, content, filename="receipt.png", content_type="image/png"):
    return client.post(
        "/api/groups/1/receipt", files={"file": (filename, content, content_type)}
    )


@pytest.mark.parametrize(
    ("content", "filename"),
    [(PNG + b"data", "r.png"), (JPEG + b"data", "r.jpg"), (PDF + b"data", "r.pdf")],
)
def test_allowed_receipt_types_accepted(client, content, filename):
    assert upload(client, content, filename).status_code == 200


def test_receipt_at_size_limit_accepted(client):
    assert (
        upload(client, PNG + b"\0" * (MAX_RECEIPT_BYTES - len(PNG))).status_code == 200
    )


def test_oversized_receipt_rejected_with_413(client):
    r = upload(client, PNG + b"\0" * (MAX_RECEIPT_BYTES - len(PNG) + 1))
    assert r.status_code == 413


@pytest.mark.parametrize(
    ("content", "filename", "content_type"),
    [
        (b"<html><script>alert(1)</script>", "receipt.png", "image/png"),  # lies
        (b"<html><script>alert(1)</script>", "receipt.html", "text/html"),
        (b"MZ\x90\x00", "receipt.pdf", "application/pdf"),  # Windows executable
        (
            b"receipt.txt\0" + b"\0" * 500 + b"ustar",
            "receipts.tar",
            "application/x-tar",
        ),
        (b"PK\x03\x04", "receipts.zip", "application/zip"),
        (b"", "empty.png", "image/png"),
    ],
)
def test_inappropriate_receipt_rejected_with_422(
    client, content, filename, content_type
):
    assert upload(client, content, filename, content_type).status_code == 422


def test_validation_error_does_not_echo_input(client):
    secret = "hunter2"  # too short, so it is rejected
    r = client.post(
        "/api/register", json={"email": "a@example.com", "password": secret}
    )
    assert r.status_code == 422
    assert secret not in r.text
