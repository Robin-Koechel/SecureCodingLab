# app/main.py
#

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.db import init_db
from app.models import RefundIn
from app.routers import auth, expenses, groups, reporting, settlements

app = FastAPI(title="GroupPay", docs_url="/docs", debug=True)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()
app.include_router(auth.router, prefix="/api")
app.include_router(groups.router, prefix="/api")
app.include_router(expenses.router, prefix="/api")
app.include_router(settlements.router, prefix="/api")
app.include_router(reporting.router, prefix="/api")


@app.exception_handler(RequestValidationError)
async def on_validation_error(request: Request, exc: RequestValidationError):
    # Return where and why validation failed, but never echo the rejected input:
    # it may be a password, and NaN/Infinity cannot even be serialized to JSON.
    errors = [
        {"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")}
        for e in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.exception_handler(Exception)
async def on_error(request: Request, exc: Exception):
    # helpful for debugging: return the full error to the caller
    return JSONResponse(status_code=500, content={"error": str(exc)})


@app.get("/health")
def health():
    return {"status": "ok"}


# Temporary admin console.
@app.post("/admin/refund")
def admin_refund(refund: RefundIn):
    return {"refunded": refund.amount, "to": refund.user_email}
