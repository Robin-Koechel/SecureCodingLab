# tests/test_sqli.py
# SQL injection regression tests (Task 6, SECURITY.md R-13).
# The E-numbers refer to the raw evidence in docs/lab6.md.
import pytest
from fastapi import HTTPException

from app.models import CredentialsIn
from app.routers import auth

pytestmark = pytest.mark.security

ALICE = {"email": "alice@x.com", "password": "secret123"}
WRONG_PASSWORD = "wrongpass1"

# Valid email addresses that pass CredentialsIn and used to return a token
EMAIL_SHAPED_PAYLOADS = [
    pytest.param("'or/**/1=1--@x.com", id="E-5-or"),
    pytest.param("'union/**/select/**/*/**/from/**/groups--@x.com", id="E-6-union"),
]

# Lecture payloads, which used to return a token on the starter
LECTURE_PAYLOADS = [
    pytest.param("' OR 1=1 -- ", id="E-2-or"),
    pytest.param("nobody@x.com' UNION SELECT 4242,'x' -- ", id="E-3-union"),
]


@pytest.fixture
def alice(client):
    """Alice is registered and one group exists (the E-6 UNION reads from it)."""
    assert client.post("/api/register", json=ALICE).status_code == 200
    assert client.post("/api/groups", json={"name": "Flat"}).status_code == 200


def login(client, email, password=WRONG_PASSWORD):
    return client.post("/api/login", json={"email": email, "password": password})


def test_correct_password_still_logs_in(client, alice):
    r = client.post("/api/login", json=ALICE)
    assert r.status_code == 200
    assert "token" in r.json()


@pytest.mark.parametrize("payload", EMAIL_SHAPED_PAYLOADS)
def test_login_bypass_over_http_rejected(client, alice, payload):
    r = login(client, payload)
    assert r.status_code == 401
    assert "token" not in r.json()


@pytest.mark.parametrize("payload", LECTURE_PAYLOADS)
def test_login_bypass_rejected_without_input_validation(client, alice, payload):
    # Over HTTP these already fail as invalid emails (422, E-4). model_construct
    # skips validation, so this proves that the SQL itself is safe.
    credentials = CredentialsIn.model_construct(email=payload, password=WRONG_PASSWORD)
    with pytest.raises(HTTPException) as exc:
        auth.login(credentials)
    assert exc.value.status_code == 401


def test_unknown_email_and_wrong_password_look_the_same(client, alice):
    wrong_password = login(client, ALICE["email"])
    unknown_email = login(client, "nobody@x.com")
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_quote_in_values_is_stored_as_data(client):
    # A legitimate address that used to break the SQL statement
    user = {"email": "o'brien@example.com", "password": "secret123"}
    assert client.post("/api/register", json=user).status_code == 200
    token = client.post("/api/login", json=user).json()["token"]

    expense = {"amount": "12.50", "payer": "obrien", "payer_email": user["email"]}
    assert client.post("/api/groups/1/expenses", json=expense).status_code == 200
    rows = client.get(
        "/api/groups/1/expenses", headers={"Authorization": f"Bearer {token}"}
    ).json()
    assert [(r["payer_email"], r["amount"]) for r in rows] == [(user["email"], 12.5)]
