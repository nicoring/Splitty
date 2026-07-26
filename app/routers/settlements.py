from datetime import date
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.auth import require_user
from app.db import get_db
from app.deps import get_group_for_member
from app.models import GroupMember, Settlement, User
from app.money import CURRENCIES
from app.templates_env import templates
from app.views import build_group_context

router = APIRouter()


@router.post("/groups/{group_id}/settlements")
async def create_settlement(
    group_id: int, request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)
):
    group = get_group_for_member(db, group_id, user)
    member_ids = {m.user_id for m in db.query(GroupMember).filter_by(group_id=group_id).all()}
    form = await request.form()

    try:
        from_user_id = int(form.get("from_user_id") or "")
        to_user_id = int(form.get("to_user_id") or "")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid participants")

    if from_user_id == to_user_id:
        raise HTTPException(status_code=400, detail="Payer and recipient must differ")
    if from_user_id not in member_ids or to_user_id not in member_ids:
        raise HTTPException(status_code=400, detail="Invalid participant selection")

    currency = form.get("currency") or ""
    if currency not in CURRENCIES:
        raise HTTPException(status_code=400, detail="Invalid currency")

    try:
        amount = Decimal(form.get("amount") or "")
    except InvalidOperation:
        raise HTTPException(status_code=400, detail="Invalid amount")
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")

    settlement_date_raw = form.get("settlement_date") or date.today().isoformat()
    try:
        settlement_date = date.fromisoformat(settlement_date_raw)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date")

    db.add(
        Settlement(
            group_id=group_id,
            from_user_id=from_user_id,
            to_user_id=to_user_id,
            amount=amount,
            currency=currency,
            settlement_date=settlement_date,
            created_by_id=user.id,
        )
    )
    db.commit()

    context = build_group_context(db, group, user)
    return templates.TemplateResponse(
        "partials/group_content.html", {"request": request, "currencies": CURRENCIES, **context}
    )
