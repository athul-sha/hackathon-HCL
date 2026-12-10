
from decimal import Decimal, ROUND_HALF_UP


def D(value):
    result = Decimal(str(value))

    if not result.is_finite():
        raise ValueError("Invalid decimal value")

    return result


def money(value):
    return D(value).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


def as_dict(value):
    if hasattr(value, "model_dump"):
        return value.model_dump()

    return value


def calculate_penalty(
    order_value,
    delay_days,
    penalty_terms,
    force_majeure_exempt_days=0
):
    terms = as_dict(penalty_terms)

    value = D(order_value)
    delay = int(delay_days)
    exempt = int(force_majeure_exempt_days)
    grace = int(terms["grace_days"])

    if value < 0 or delay < 0 or grace < 0:
        raise ValueError("Invalid penalty inputs")

    if not 0 <= exempt <= delay:
        raise ValueError("Invalid exempt days")

    chargeable_days = max(
        0,
        delay - exempt - grace
    )

    total_penalty = D(0)

    basis = terms["basis"]

    if basis not in (
        "percent_of_line_value",
        "flat_inr_per_day"
    ):
        raise ValueError("Invalid penalty basis")

    # Sort penalty tiers
    tiers = sorted(
        [as_dict(t) for t in terms["tiers"]],
        key=lambda t: t["from_chargeable_day"]
    )

    # Calculate penalty for each chargeable day
    for day in range(1, chargeable_days + 1):

        matching = [
            tier for tier in tiers
            if day >= tier["from_chargeable_day"]
            and (
                tier["to_chargeable_day"] is None
                or day <= tier["to_chargeable_day"]
            )
        ]

        if len(matching) != 1:
            raise ValueError(
                f"Missing or overlapping tier for day {day}"
            )

        rate = D(matching[0]["rate"])

        if rate < 0:
            raise ValueError("Negative penalty rate")

        if basis == "percent_of_line_value":
            total_penalty += value * rate

        else:
            total_penalty += rate

    # Apply maximum penalty cap
    cap_value = D(terms["cap_value"])

    if cap_value < 0:
        raise ValueError("Invalid penalty cap")

    if terms["cap_type"] == "percent_of_line_value":
        cap = value * cap_value

    elif terms["cap_type"] == "absolute_inr":
        cap = cap_value

    else:
        raise ValueError("Invalid cap type")

    return money(
        min(total_penalty, cap)
    )
