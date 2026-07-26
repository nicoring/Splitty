from decimal import ROUND_HALF_UP, Decimal

CURRENCIES = ["USD", "EUR", "GBP", "CHF", "JPY", "CAD", "AUD", "INR", "SEK", "NOK"]

CURRENCY_SYMBOLS = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "CHF": "CHF",
    "JPY": "¥",
    "CAD": "CA$",
    "AUD": "A$",
    "INR": "₹",
    "SEK": "kr",
    "NOK": "kr",
}


def currency_symbol(code: str) -> str:
    return CURRENCY_SYMBOLS.get(code, code)


def split_equally(amount: Decimal, participant_ids: list[int]) -> dict[int, Decimal]:
    """Split `amount` into exact-cent shares across participants, summing back to `amount`.

    Any leftover cent(s) from the division go to the first participants in the
    list so the shares always add up exactly (no drift from rounding).
    """
    n = len(participant_ids)
    if n == 0:
        return {}
    cents = int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))
    base, remainder = divmod(cents, n)
    shares: dict[int, Decimal] = {}
    for i, user_id in enumerate(participant_ids):
        share_cents = base + (1 if i < remainder else 0)
        shares[user_id] = Decimal(share_cents) / 100
    return shares
