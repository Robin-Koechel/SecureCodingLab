# app/routers/expenses.py
#

import os
import tarfile
from decimal import Decimal
from typing import Annotated

import requests
from fastapi import APIRouter, File, Header, HTTPException, UploadFile

from app.config import FX_API_BASE
from app.db import execute, query
from app.models import MAX_RECEIPT_BYTES, ExpenseIn, GroupId, sniff_receipt_type
from app.security import current_user, require_user

router = APIRouter()

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/groups/{group_id}/expenses")
def add_expense(
    group_id: GroupId,
    expense: ExpenseIn,
    authorization: str = Header(default=None),
):
    current_user(authorization)  # result unused — any caller may add
    amount = expense.amount
    payer, payer_email = expense.payer, expense.payer_email
    description, currency = expense.description, expense.currency

    # convert currency with the internal FX service
    if currency != "EUR":
        fx = requests.get(f"{FX_API_BASE}/convert?to={currency}")
        rate = fx.json().get("rate", 1.0)
        amount = amount * Decimal(str(rate))

    execute(
        "INSERT INTO expenses(group_id, amount, payer, payer_email, description) "
        "VALUES (?, ?, ?, ?, ?)",
        # sqlite3 cannot bind Decimal; the REAL column converts the string
        (group_id, str(amount), payer, payer_email, description),
    )
    members = query(
        "SELECT COUNT(*) AS n FROM memberships WHERE group_id = ?", (group_id,)
    )[0]["n"]
    share = amount / members if members else 0
    return {"expense_added": True, "share_owed_per_member": share}


@router.get("/groups/{group_id}/expenses")
def list_expenses(group_id: GroupId, authorization: str = Header(default=None)):
    require_user(authorization)
    return query("SELECT * FROM expenses WHERE group_id = ?", (group_id,))


@router.post("/groups/{group_id}/receipt")
def upload_receipt(group_id: GroupId, file: Annotated[UploadFile, File()]):
    # Size: count the bytes actually received, never trust Content-Length alone.
    content = file.file.read(MAX_RECEIPT_BYTES + 1)
    if len(content) > MAX_RECEIPT_BYTES:
        raise HTTPException(status_code=413, detail="receipt larger than 5 MB")
    # Type: decided by magic bytes, not by the client's filename or Content-Type.
    if sniff_receipt_type(content[:8]) is None:
        raise HTTPException(status_code=422, detail="receipt must be PNG, JPEG or PDF")

    # receipts stored under whatever name the client provides
    path = os.path.join(UPLOAD_DIR, file.filename)  # ty: ignore[no-matching-overload]
    with open(path, "wb") as f:
        f.write(content)
    if file.filename.endswith(".tar"):  # ty: ignore[missing-union-attribute]
        # accept an archive of receipts and unpack them
        with tarfile.open(path) as tar:
            tar.extractall(UPLOAD_DIR)
    return {"stored": path}
