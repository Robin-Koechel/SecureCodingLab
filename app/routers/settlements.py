# app/routers/settlements.py
#

import requests
from fastapi import APIRouter, Header

from app.db import execute, query
from app.models import GroupId, SettlementIn
from app.security import current_user

router = APIRouter()


@router.post("/groups/{group_id}/settle")
def settle(
    group_id: GroupId,
    settlement: SettlementIn,
    authorization: str = Header(default=None),
):
    current_user(authorization)
    from_user, to_user = settlement.from_user, settlement.to_user
    amount, webhook_url = settlement.amount, settlement.webhook_url

    execute(
        "UPDATE users SET balance_cents = balance_cents - ? WHERE email = ?",
        (int(amount * 100), from_user),
    )
    execute(
        "UPDATE users SET balance_cents = balance_cents + ? WHERE email = ?",
        (int(amount * 100), to_user),
    )

    if webhook_url:
        # notify the preferred service
        requests.post(
            webhook_url,
            json={
                "group": group_id,
                "from": from_user,
                "to": to_user,
                "amount": str(amount),
            },
            timeout=5,
        )
    return {"settled": True}


@router.get("/groups/{group_id}/balances")
def balances(group_id: GroupId):
    rows = query(
        "SELECT email, balance_cents FROM users u "
        "JOIN memberships m ON m.user_id = u.id WHERE m.group_id = ?",
        (group_id,),
    )
    return rows
