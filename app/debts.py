from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models import Expense, ExpenseParticipant, Settlement

ZERO_TOLERANCE = Decimal("0.01")


@dataclass
class Transaction:
    from_user_id: int
    to_user_id: int
    amount: Decimal


def compute_balances_by_currency(db: Session, group_id: int) -> dict[str, dict[int, Decimal]]:
    """Net balance per user per currency. Positive = owed money, negative = owes money."""
    balances: dict[str, dict[int, Decimal]] = defaultdict(lambda: defaultdict(Decimal))

    expenses = db.query(Expense).filter(Expense.group_id == group_id).all()
    for expense in expenses:
        balances[expense.currency][expense.paid_by_id] += expense.amount
        for participant in expense.participants:
            balances[expense.currency][participant.user_id] -= participant.share_amount

    settlements = db.query(Settlement).filter(Settlement.group_id == group_id).all()
    for settlement in settlements:
        balances[settlement.currency][settlement.from_user_id] += settlement.amount
        balances[settlement.currency][settlement.to_user_id] -= settlement.amount

    return balances


def simplify_debts(balances: dict[int, Decimal]) -> list[Transaction]:
    """Greedy min-cash-flow simplification: match the largest debtor against the
    largest creditor repeatedly, so the number of settling transactions is minimized.
    """
    creditors = sorted(
        ([user_id, bal] for user_id, bal in balances.items() if bal > ZERO_TOLERANCE),
        key=lambda x: -x[1],
    )
    debtors = sorted(
        ([user_id, -bal] for user_id, bal in balances.items() if bal < -ZERO_TOLERANCE),
        key=lambda x: -x[1],
    )

    transactions: list[Transaction] = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        debtor = debtors[i]
        creditor = creditors[j]
        amount = min(debtor[1], creditor[1])
        transactions.append(Transaction(from_user_id=debtor[0], to_user_id=creditor[0], amount=amount))
        debtor[1] -= amount
        creditor[1] -= amount
        if debtor[1] <= ZERO_TOLERANCE:
            i += 1
        if creditor[1] <= ZERO_TOLERANCE:
            j += 1
    return transactions
