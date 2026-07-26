from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.auth import require_user
from app.db import get_db
from app.debts import compute_balances_by_currency
from app.deps import get_group_for_member
from app.models import Group, GroupMember, User
from app.money import CURRENCIES
from app.templates_env import templates
from app.views import build_group_context

router = APIRouter()


@router.get("/")
def dashboard(request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    memberships = db.query(GroupMember).filter_by(user_id=user.id).all()
    groups = []
    for membership in memberships:
        group = membership.group
        balances = compute_balances_by_currency(db, group.id)
        my_balances = {currency: bal.get(user.id) for currency, bal in balances.items() if bal.get(user.id)}
        member_count = db.query(GroupMember).filter_by(group_id=group.id).count()
        groups.append({"group": group, "my_balances": my_balances, "member_count": member_count})

    return templates.TemplateResponse(
        "index.html",
        {"request": request, "user": user, "groups": groups, "currencies": CURRENCIES},
    )


@router.post("/groups")
def create_group(
    request: Request,
    name: str = Form(...),
    default_currency: str = Form("USD"),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    name = name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Group name is required")
    group = Group(name=name, default_currency=default_currency, created_by_id=user.id)
    db.add(group)
    db.flush()
    db.add(GroupMember(group_id=group.id, user_id=user.id))
    db.commit()
    return RedirectResponse(url=f"/groups/{group.id}", status_code=303)


@router.get("/groups/{group_id}")
def group_detail(
    group_id: int, request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)
):
    group = get_group_for_member(db, group_id, user)
    context = build_group_context(db, group, user)
    invite_url = f"{request.base_url}join/{group.invite_token}"
    return templates.TemplateResponse(
        "group.html",
        {"request": request, "invite_url": invite_url, "currencies": CURRENCIES, **context},
    )


@router.get("/groups/{group_id}/content")
def group_content(
    group_id: int, request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)
):
    group = get_group_for_member(db, group_id, user)
    context = build_group_context(db, group, user)
    return templates.TemplateResponse(
        "partials/group_content.html", {"request": request, "currencies": CURRENCIES, **context}
    )


@router.post("/groups/{group_id}/invite/regenerate")
def regenerate_invite(
    group_id: int, user: User = Depends(require_user), db: Session = Depends(get_db)
):
    group = get_group_for_member(db, group_id, user)
    group.regenerate_invite_token()
    db.commit()
    return RedirectResponse(url=f"/groups/{group_id}", status_code=303)


@router.get("/join/{token}")
def join_group(token: str, request: Request, db: Session = Depends(get_db)):
    group = db.query(Group).filter_by(invite_token=token).first()
    if group is None:
        raise HTTPException(status_code=404, detail="Invite link is invalid or has expired")

    user_id = request.session.get("user_id")
    if not user_id:
        request.session["next"] = f"/join/{token}"
        return RedirectResponse(url=f"/login?next=/join/{token}", status_code=303)

    user = db.get(User, user_id)
    if user is None:
        request.session.clear()
        return RedirectResponse(url=f"/login?next=/join/{token}", status_code=303)

    already_member = db.query(GroupMember).filter_by(group_id=group.id, user_id=user.id).first()
    if not already_member:
        db.add(GroupMember(group_id=group.id, user_id=user.id))
        db.commit()

    return RedirectResponse(url=f"/groups/{group.id}", status_code=303)
