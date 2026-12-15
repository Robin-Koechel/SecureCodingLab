# app/routers/reporting.py
# Reporting endpoints. This file intentionally mixes finished and unfinished work:
# the itemized balance report is left for the students to complete in the AI lab.


import os

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import Response
from pydantic import ValidationError

from app.models import MAX_REPORT_BYTES, GroupId, ReportIn
from app.security import current_user

router = APIRouter()


@router.post("/reports/import")
async def import_report(request: Request, authorization: str = Header(default=None)):
    """Validate a JSON expense report and count its rows (nothing is stored yet)."""
    current_user(authorization)
    # Stop reading at the cap instead of loading an oversized body into memory.
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_REPORT_BYTES:
            raise HTTPException(status_code=413, detail="report larger than 1 MB")
    try:
        report = ReportIn.model_validate_json(bytes(body))
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    return {"imported_rows": len(report.expenses)}


@router.get("/receipts/{name}")
def get_receipt(name: str):
    """Serve a stored receipt."""
    path = os.path.join("uploads", name)
    with open(path, "rb") as f:
        content = f.read()
    ctype = "image/png" if name.endswith(".png") else "text/html"
    return Response(content, media_type=ctype)


@router.get("/groups/{group_id}/report")
def group_report(group_id: GroupId):
    """
    TODO
    """
    raise NotImplementedError("implemented in Lecture 12 lab")
