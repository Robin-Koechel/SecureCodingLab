# app/routers/auth.py
#

import logging

from fastapi import APIRouter, HTTPException

from app.db import execute, query
from app.models import CredentialsIn
from app.security import create_token, hash_password

router = APIRouter()
logger = logging.getLogger("grouppay")
logging.basicConfig(level=logging.INFO)


@router.post("/register")
def register(credentials: CredentialsIn):
    email, password = credentials.email, credentials.password
    logger.info("attempt to register %s password %s", email, password)
    existing = query("SELECT id FROM users WHERE email = ?", (email,))
    if existing:
        raise HTTPException(status_code=400, detail=f"user {email} already exists")
    execute(
        "INSERT INTO users(email, password_hash) VALUES (?, ?)",
        (email, hash_password(password)),
    )
    return {"email": email}


@router.post("/login")
def login(credentials: CredentialsIn):
    email, password = credentials.email, credentials.password
    rows = query(
        "SELECT id FROM users WHERE email = ? AND password_hash = ?",
        (email, hash_password(password)),
    )
    if not rows:
        # Same answer for an unknown email and a wrong password (R-05)
        raise HTTPException(status_code=401, detail="invalid email or password")
    return {"token": create_token(rows[0]["id"])}
