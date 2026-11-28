"""Deal math. Pure functions, no I/O.

Formulas come straight from the assessment brief:
  cash_needed  = price*down% + price*closing% + sum(setup)*1.10
  debt_service = yearly payment on a 30-year fixed loan of price*(1-down%)
  cash_flow    = revenue - opex - revenue*cohost% - debt_service
  coc          = cash_flow / cash_needed
"""
from __future__ import annotations

SETUP_BUFFER = 1.10
LOAN_YEARS = 30


def setup_total(deal: dict) -> float:
    return float(sum(i.get("cost", 0) or 0 for i in (deal.get("setup_items") or [])))


def cash_needed(deal: dict, down_payment_pct: float) -> float:
    price = float(deal["purchase_price"])
    return (
        price * down_payment_pct
        + price * float(deal.get("closing_cost_pct") or 0)
        + setup_total(deal) * SETUP_BUFFER
    )


def annual_debt_service(loan: float, annual_rate: float, years: int = LOAN_YEARS) -> float:
    """Yearly payment (12 x standard monthly amortised payment)."""
    n = years * 12
    r = annual_rate / 12
    if loan <= 0:
        return 0.0
    monthly = loan / n if r == 0 else loan * r / (1 - (1 + r) ** -n)
    return monthly * 12


def deal_numbers(deal: dict, client: dict) -> dict:
    """Client-specific numbers for one deal."""
    down = float(client["down_payment_pct"])
    cohost = float(client.get("cohost_fee_pct") or 0)
    price = float(deal["purchase_price"])
    cash = cash_needed(deal, down)
    debt = annual_debt_service(price * (1 - down), float(deal["interest_rate"]))
    opex = float(deal["annual_opex"])

    cash_flow, coc = {}, {}
    for case in ("low", "mid", "high"):
        rev = float(deal["revenue"][case])
        cf = rev - opex - rev * cohost - debt
        cash_flow[case] = round(cf, 2)
        coc[case] = round(cf / cash, 4) if cash else 0.0
    return {
        "cash_needed": round(cash, 2),
        "debt_service": round(debt, 2),
        "cash_flow": cash_flow,
        "coc": coc,
    }
