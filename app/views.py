from datetime import date

from sqlalchemy.orm import Session

from app.debts import compute_balances_by_currency, simplify_debts
from app.models import Expense, Group, GroupMember, User


def build_group_context(db: Session, group: Group, user: User) -> dict:
    members = db.query(GroupMember).filter_by(group_id=group.id).all()
    member_users = [m.user for m in members]
    member_by_id = {u.id: u for u in member_users}

    expenses = (
        db.query(Expense)
        .filter_by(group_id=group.id)
        .order_by(Expense.expense_date.desc(), Expense.id.desc())
        .all()
    )

    balances = compute_balances_by_currency(db, group.id)
    simplified = {currency: simplify_debts(bal) for currency, bal in balances.items()}

    return {
        "group": group,
        "members": member_users,
        "member_by_id": member_by_id,
        "expenses": expenses,
        "balances": balances,
        "simplified": simplified,
        "user": user,
        "today": date.today().isoformat(),
    }
