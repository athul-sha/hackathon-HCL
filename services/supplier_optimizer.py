
from datetime import date, timedelta
from itertools import combinations

from .penalty import D, money


def select_backup_suppliers(
    order,
    vendors,
    shortage,
    decision_date
):

    if shortage < 0:
        raise ValueError("Invalid shortage quantity")

    if shortage == 0:
        return [], 0

    today = date.fromisoformat(
        str(decision_date)
    )

    deadline = date.fromisoformat(
        str(order["required_by_date"])
    )

    eligible = []

    # Filter vendors
    for vendor in vendors:

        if vendor["sku"] != order["sku"]:
            continue

        if not vendor["approved"]:
            continue

        if vendor["currency"] != "INR":
            continue

        lead_time = int(vendor["lead_time_days"])

        if lead_time < 0:
            raise ValueError("Invalid lead time")

        if D(vendor["unit_price_inr"]) < 0:
            raise ValueError("Invalid vendor price")

        arrival = today + timedelta(
            days=lead_time
        )

        if (
            arrival <= deadline
            and int(vendor["available_qty"]) > 0
        ):
            eligible.append(vendor)

    # Sort by lowest price
    eligible.sort(
        key=lambda v: (
            D(v["unit_price_inr"]),
            v["vendor_id"]
        )
    )

    options = []

    # Test one-vendor and two-vendor combinations
    for size in (1, 2):

        for group in combinations(eligible, size):

            if len({
                v["vendor_id"] for v in group
            }) != size:
                continue

            remaining = shortage
            allocation = []

            for vendor in group:

                qty = min(
                    remaining,
                    int(vendor["available_qty"])
                )

                if qty > 0:

                    allocation.append(
                        (vendor, qty)
                    )

                    remaining -= qty

            total_cost = sum(
                (
                    D(v["unit_price_inr"]) * qty
                    for v, qty in allocation
                ),
                D(0)
            )

            options.append((
                (
                    remaining,
                    total_cost,
                    len(allocation),
                    tuple(
                        v["vendor_id"]
                        for v, _ in allocation
                    )
                ),
                allocation
            ))

    if not options:
        return [], shortage

    # Prefer maximum coverage, then minimum cost
    best_key, best_plan = min(
        options,
        key=lambda x: x[0]
    )
    # Do not recommend an incomplete supplier plan
    if best_key[0] > 0:
      return [], shortage

    allocations = []

    for vendor, qty in best_plan:

        arrival = today + timedelta(
            days=int(vendor["lead_time_days"])
        )

        additional_cost = qty * (
            D(vendor["unit_price_inr"])
            - D(order["unit_price_inr"])
        )

        allocations.append({

            "po_id": order["po_id"],

            "sku": order["sku"],

            "vendor_id": vendor["vendor_id"],

            "quantity": qty,

            "unit_price_inr": money(
                vendor["unit_price_inr"]
            ),

            "arrival_date": arrival,

            "additional_cost_inr": money(
                additional_cost
            )
        })

        # Prevent duplicate stock allocation
        vendor["available_qty"] = (
            int(vendor["available_qty"]) - qty
        )

    return allocations, best_key[0]
