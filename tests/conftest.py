# tests/conftest.py — shared fixtures
# TODO: add an authorized-client fixture once auth lands.
import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.routers import expenses


@pytest.fixture(autouse=True)
def clean_db(tmp_path, monkeypatch):
    """Every test gets its own empty database and upload directory."""
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    monkeypatch.setattr(expenses, "UPLOAD_DIR", str(upload_dir))
    db.init_db()
    yield


@pytest.fixture
def client():
    return TestClient(app)
