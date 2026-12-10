from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable

from schemas import FinancialBreakdown, PenaltyTerms, RateTier

INR_QUANT = Decimal("0.01")


def _dec(val: int | float | str | Decimal) -> Decimal:
    return val if isinstance(val, Decimal) else Decimal(str(val).strip())


def _round_inr(val: Decimal) -> Decimal:
    return val.quantize(INR_QUANT, rounding=ROUND_HALF_UP)


def _tier_for_day(day_num: int, tiers: Iterable[RateTier]) -> Decimal:
    """Return the rate for 1-indexed chargeable day `day_num` (1 = first day after grace/FM)."""
    for tier in tiers:
        upper_ok = tier.to_chargeable_day is None or day_num <= tier.to_chargeable_day
        if day_num >= tier.from_chargeable_day and upper_ok:
            return _dec(tier.rate)
    return Decimal("0")


def calculate_financial_breakdown(
    line_value_inr: int | float | str | Decimal,
    delay_days: int,
    force_majeure_exempt_days: int,
    penalty_terms: PenaltyTerms,
    backup_cost_inr: int | float | str | Decimal = Decimal("0.00"),
) -> FinancialBreakdown:
    line_val = _dec(line_value_inr)
    backup_cost = _round_inr(_dec(backup_cost_inr))

    effective_days = max(
        0,
        int(delay_days) - max(0, int(penalty_terms.grace_days)) - max(0, int(force_majeure_exempt_days)),
    )

    raw_penalty = Decimal("0")
    for day_idx in range(1, effective_days + 1):
        tier_rate = _tier_for_day(day_idx, penalty_terms.tiers)
        if penalty_terms.basis == "percent_of_line_value":
            raw_penalty += line_val * tier_rate
        elif penalty_terms.basis == "flat_inr_per_day":
            raw_penalty += tier_rate

    if penalty_terms.cap_type == "percent_of_line_value":
        cap_inr = line_val * _dec(penalty_terms.cap_value)
    else:
        cap_inr = _dec(penalty_terms.cap_value)

    capped_penalty = _round_inr(min(raw_penalty, cap_inr))
    total_exposure = _round_inr(capped_penalty + backup_cost)

    return FinancialBreakdown(
        base_penalty=capped_penalty,
        backup_cost=backup_cost,
        total_exposure=total_exposure,
        currency="INR",
    )