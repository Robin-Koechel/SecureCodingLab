# tests/test_report_import.py
# Report import accepts schema-checked JSON only (Task 7, SECURITY.md R-22).
# The attack evidence is in docs/lab7.md.
import pickle

import pytest

from app.models import MAX_REPORT_BYTES, MAX_REPORT_ROWS

pytestmark = pytest.mark.security

ROW = {"amount": "12.50", "payer": "alice", "payer_email": "alice@example.com"}


def import_json(client, body):
    return client.post("/api/reports/import", json=body)


class WritesProofFile:
    """Pickles to a call that creates a file and returns a valid-looking report."""

    def __init__(self, path):
        self.path = str(path)

    def __reduce__(self):
        code = f"(open({self.path!r}, 'w').close(), {{'expenses': []}})[1]"
        return (eval, (code,))


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_pickle_rejected_and_not_executed(client, tmp_path, protocol):
    proof = tmp_path / "grouppay-lab7-proof"
    payload = pickle.dumps(WritesProofFile(proof), protocol=protocol)
    r = client.post("/api/reports/import", content=payload)
    assert not proof.exists()
    assert r.status_code == 422


def test_valid_report_accepted(client):
    r = import_json(client, {"expenses": [ROW, ROW]})
    assert r.status_code == 200
    assert r.json() == {"imported_rows": 2}


@pytest.mark.parametrize(
    "body",
    [
        {},
        [],
        None,
        {"expenses": None},
        {"expenses": [ROW], "extra": 1},
        {"expenses": [ROW | {"amount": -500}]},
        {"expenses": [ROW, ROW | {"payer": "аlice"}]},  # one bad row of two
        {"expenses": [ROW | {"is_admin": True}]},
    ],
)
def test_schema_violation_rejected(client, body):
    assert import_json(client, body).status_code == 422


@pytest.mark.parametrize("raw", [b"", b"{", b"\xff\xfe", b"[" * 100_000])
def test_malformed_json_rejected(client, raw):
    assert client.post("/api/reports/import", content=raw).status_code == 422


def test_row_limit(client):
    assert import_json(client, {"expenses": [ROW] * MAX_REPORT_ROWS}).status_code == 200
    too_many = {"expenses": [ROW] * (MAX_REPORT_ROWS + 1)}
    assert import_json(client, too_many).status_code == 422


def test_size_limit(client):
    # Whitespace is valid JSON padding, so only the size differs
    report = b'{"expenses": []}'
    at_limit = report.ljust(MAX_REPORT_BYTES)
    assert client.post("/api/reports/import", content=at_limit).status_code == 200
    assert (
        client.post("/api/reports/import", content=at_limit + b" ").status_code == 413
    )


def test_size_limit_without_content_length(client):
    chunks = (b" " * 64 * 1024 for _ in range(17))  # sent chunked, just over 1 MB
    assert client.post("/api/reports/import", content=chunks).status_code == 413
