
from copy import deepcopy
from datetime import date

from .penalty import (
    D,
    money,
    as_dict,
    calculate_penalty
)

from .inventory import (
    build_stock,
    reserve_stock
)

from .supplier_optimizer import (
    select_backup_suppliers
)


def calculate_financials(
    resolved_incident,
    erp_data
):

    incident = as_dict(resolved_incident)

    contract = as_dict(
        incident["contract"]
    )

    penalty_terms = contract["penalty"]

    if erp_data["currency"] != "INR":
        raise ValueError("Unsupported currency")

    stock = build_stock(
        erp_data["warehouse_stock"]
    )

    vendors = deepcopy(
        erp_data["backup_vendors"]
    )

    affected = set(
        incident["affected_po_ids"]
    )
    # Handle a confirmed absence of disruption
    if (
    not affected
    and incident["delay_days"] == 0
    and incident["original_due_date"]
        == incident["revised_delivery_date"]
      ):
        return {
        "financial_breakdown": {
            "base_penalty": money(0),
            "backup_cost": money(0),
            "total_exposure": money(0),
            "currency": "INR"
        },
        "recommended_plan": {
            "vendor_allocations": [],
            "all_shortages_covered": True
        }
    }

    # Find affected active purchase orders
    orders = [
        order
        for order in erp_data["purchase_orders"]

        if order["po_id"] in affected
        and order["status"] == "OPEN"
    ]

    if (
        not affected
        or {o["po_id"] for o in orders} != affected
    ):
        raise ValueError(
            "Missing or inactive purchase order"
        )

    # Prioritize orders with earlier deadlines
    orders.sort(
        key=lambda o: (
            o["required_by_date"],
            o["po_id"],
            o.get("line_id", "")
        )
    )

    revised_date = date.fromisoformat(
        str(incident["revised_delivery_date"])
    )

    total_penalty = D(0)
    total_backup_cost = D(0)

    all_allocations = []
    uncovered_shortages = []

    for order in orders:

        if order["contract_id"] != contract["contract_id"]:
            raise ValueError("Contract mismatch")

        if order["shipment_id"] != incident["shipment_id"]:
            raise ValueError("Shipment mismatch")

        if (
            incident.get("supplier_id")
            and order["supplier_id"] != incident["supplier_id"]
        ):
            raise ValueError("Supplier mismatch")

        due_date = date.fromisoformat(
            str(order["original_due_date"])
        )

        delay_days = max(
            0,
            (revised_date - due_date).days
        )

        # Calculate penalty
        penalty = calculate_penalty(

            order_value=order["order_value_inr"],

            delay_days=delay_days,

            penalty_terms=penalty_terms,

            force_majeure_exempt_days=incident[
                "force_majeure_exempt_days"
            ]
        )

        total_penalty += penalty

        required_date = date.fromisoformat(
            str(order["required_by_date"])
        )

        # No replacement needed if delivery is on time
        if revised_date <= required_date:
            continue

        # Check warehouse inventory
        shortage = reserve_stock(
            stock,
            order["sku"],
            order["ordered_qty"]
        )

        # Find backup suppliers
        allocations, missing = select_backup_suppliers(
            order,
            vendors,
            shortage,
            erp_data["decision_date"]
        )

        all_allocations.extend(allocations)

        for allocation in allocations:

            total_backup_cost += D(
                allocation["additional_cost_inr"]
            )

        if missing > 0:

            uncovered_shortages.append({

                "po_id": order["po_id"],

                "sku": order["sku"],

                "quantity": missing
            })

    total_exposure = (
        total_penalty + total_backup_cost
    )

    return {

        "financial_breakdown": {

            "base_penalty": money(total_penalty),

            "backup_cost": money(total_backup_cost),

            "total_exposure": money(total_exposure),

            "currency": "INR"
        },

        "recommended_plan": {

            "vendor_allocations": all_allocations,

            "all_shortages_covered":
                not uncovered_shortages
        }
    }


def approval_required(
    financial_result,
    confidence_score
):

    exposure = D(
        financial_result["financial_breakdown"]
        ["total_exposure"]
    )

    confidence = D(confidence_score)

    if not 0 <= confidence <= 1:
        raise ValueError("Invalid confidence score")

    return (
        exposure > D("850000")
        or confidence < D("0.85")
        or not financial_result["recommended_plan"]
        ["all_shortages_covered"]
    )
