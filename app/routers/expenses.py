from datetime import date
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.auth import require_user
from app.db import get_db
from app.deps import get_group_for_member
from app.models import Expense, ExpenseParticipant, GroupMember, User
from app.money import CURRENCIES, split_equally
from app.templates_env import templates
from app.views import build_group_context

router = APIRouter()


def _get_expense_for_member(db: Session, group_id: int, expense_id: int, user: User) -> Expense:
    get_group_for_member(db, group_id, user)
    expense = db.query(Expense).filter_by(id=expense_id, group_id=group_id).first()
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    return expense


def _parse_expense_form(form, member_ids: set[int]) -> dict:
    description = (form.get("description") or "").strip()
    currency = form.get("currency") or ""
    paid_by_raw = form.get("paid_by_id") or ""
    expense_date_raw = form.get("expense_date") or date.today().isoformat()
    participant_ids = [int(x) for x in form.getlist("participant_ids") if x]

    if not description:
        raise HTTPException(status_code=400, detail="Description is required")
    if currency not in CURRENCIES:
        raise HTTPException(status_code=400, detail="Invalid currency")
    if not participant_ids:
        raise HTTPException(status_code=400, detail="Select at least one participant")

    try:
        amount = Decimal(form.get("amount") or "")
    except InvalidOperation:
        raise HTTPException(status_code=400, detail="Invalid amount")
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")

    try:
        paid_by_id = int(paid_by_raw)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid payer")

    if paid_by_id not in member_ids or not set(participant_ids) <= member_ids:
        raise HTTPException(status_code=400, detail="Invalid participant selection")

    try:
        expense_date = date.fromisoformat(expense_date_raw)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date")

    return {
        "description": description,
        "amount": amount,
        "currency": currency,
        "paid_by_id": paid_by_id,
        "participant_ids": participant_ids,
        "expense_date": expense_date,
    }


def _render_group_content(request: Request, db: Session, group, user: User):
    context = build_group_context(db, group, user)
    return templates.TemplateResponse(
        "partials/group_content.html", {"request": request, "currencies": CURRENCIES, **context}
    )


@router.get("/groups/{group_id}/expenses/new")
def new_expense_form(
    group_id: int, request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)
):
    group = get_group_for_member(db, group_id, user)
    context = build_group_context(db, group, user)
    return templates.TemplateResponse(
        "partials/expense_form.html",
        {
            "request": request,
            "currencies": CURRENCIES,
            "expense": None,
            "today": date.today().isoformat(),
            "selected_participant_ids": {m.id for m in context["members"]},
            **context,
        },
    )


@router.post("/groups/{group_id}/expenses")
async def create_expense(
    group_id: int, request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)
):
    group = get_group_for_member(db, group_id, user)
    member_ids = {m.user_id for m in db.query(GroupMember).filter_by(group_id=group_id).all()}
    form = await request.form()
    data = _parse_expense_form(form, member_ids)

    expense = Expense(
        group_id=group_id,
        description=data["description"],
        amount=data["amount"],
        currency=data["currency"],
        paid_by_id=data["paid_by_id"],
        created_by_id=user.id,
        expense_date=data["expense_date"],
    )
    db.add(expense)
    db.flush()
    shares = split_equally(data["amount"], data["participant_ids"])
    for uid, share in shares.items():
        db.add(ExpenseParticipant(expense_id=expense.id, user_id=uid, share_amount=share))
    db.commit()

    return _render_group_content(request, db, group, user)


@router.get("/groups/{group_id}/expenses/{expense_id}/edit")
def edit_expense_form(
    group_id: int,
    expense_id: int,
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    group = get_group_for_member(db, group_id, user)
    expense = _get_expense_for_member(db, group_id, expense_id, user)
    context = build_group_context(db, group, user)
    return templates.TemplateResponse(
        "partials/expense_form.html",
        {
            "request": request,
            "currencies": CURRENCIES,
            "expense": expense,
            "today": date.today().isoformat(),
            "selected_participant_ids": {p.user_id for p in expense.participants},
            **context,
        },
    )


@router.post("/groups/{group_id}/expenses/{expense_id}")
async def update_expense(
    group_id: int,
    expense_id: int,
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    group = get_group_for_member(db, group_id, user)
    expense = _get_expense_for_member(db, group_id, expense_id, user)
    member_ids = {m.user_id for m in db.query(GroupMember).filter_by(group_id=group_id).all()}
    form = await request.form()
    data = _parse_expense_form(form, member_ids)

    expense.description = data["description"]
    expense.amount = data["amount"]
    expense.currency = data["currency"]
    expense.paid_by_id = data["paid_by_id"]
    expense.expense_date = data["expense_date"]

    db.query(ExpenseParticipant).filter_by(expense_id=expense.id).delete()
    shares = split_equally(data["amount"], data["participant_ids"])
    for uid, share in shares.items():
        db.add(ExpenseParticipant(expense_id=expense.id, user_id=uid, share_amount=share))
    db.commit()

    return _render_group_content(request, db, group, user)


@router.post("/groups/{group_id}/expenses/{expense_id}/delete")
def delete_expense(
    group_id: int,
    expense_id: int,
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    group = get_group_for_member(db, group_id, user)
    expense = _get_expense_for_member(db, group_id, expense_id, user)
    db.delete(expense)
    db.commit()
    return _render_group_content(request, db, group, user)
