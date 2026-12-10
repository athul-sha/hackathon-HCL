from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Iterable, List, Optional

from schemas import RecommendedPlan, VendorAllocation

INR_QUANT = Decimal("0.01")


def _to_decimal(value: int | float | str | Decimal | None, default: str = "0.00") -> Decimal:
    if value is None:
        return Decimal(default)
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value).strip())


def _round_inr(value: Decimal) -> Decimal:
    return value.quantize(INR_QUANT, rounding=ROUND_HALF_UP)


def _to_date(value: date | datetime | str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value).strip()[:10])


def _extract_vendor_price(vendor: dict[str, Any]) -> Decimal:
    for key in ("unit_price_inr", "unit_cost", "price_per_unit", "unit_price"):
        if key in vendor and vendor[key] is not None:
            return _to_decimal(vendor[key])
    raise KeyError("Vendor record missing unit price field (e.g., 'unit_price_inr' or 'unit_cost').")


def _extract_vendor_stock(vendor: dict[str, Any]) -> int:
    for key in ("available_qty", "stock", "available_stock", "quantity"):
        if key in vendor and vendor[key] is not None:
            return max(0, int(vendor[key]))
    return 0


def _extract_vendor_eta(vendor: dict[str, Any]) -> date:
    for key in ("delivery_date", "eta_date", "eta", "arrival_date"):
        if key in vendor and vendor[key] is not None:
            return _to_date(vendor[key])
    raise KeyError("Vendor record missing delivery/ETA date field.")


def select_vendor_allocations_for_shortage(
    po_id: str,
    sku: str,
    shortage_qty: int,
    required_by: date | str,
    candidate_vendors: Iterable[dict[str, Any]],
    baseline_unit_price_inr: int | float | str | Decimal = Decimal("0.00"),
    max_vendors: int = 2,
) -> tuple[List[VendorAllocation], bool]:
    """
    Pick lowest-cost vendors meeting `required_by` and `sku`, splitting across up to 2 vendors.

    Returns:
        (allocations, fulfilled_flag)
    """
    needed = max(0, int(shortage_qty))
    if needed == 0:
        return [], True

    deadline = _to_date(required_by)
    base_price = _to_decimal(baseline_unit_price_inr)
    vendor_limit = max(1, int(max_vendors))

    eligible: list[tuple[Decimal, date, str, int]] = []
    for vendor in candidate_vendors:
        if "sku" in vendor and vendor["sku"] is not None and str(vendor["sku"]) != str(sku):
            continue
        stock = _extract_vendor_stock(vendor)
        if stock <= 0:
            continue
        eta = _extract_vendor_eta(vendor)
        if eta > deadline:
            continue
        unit_price = _extract_vendor_price(vendor)
        vendor_id = str(vendor.get("vendor_id") or vendor.get("id") or "")
        eligible.append((unit_price, eta, vendor_id, stock))

    eligible.sort(key=lambda item: (item[0], item[1]))

    remaining = needed
    allocations: List[VendorAllocation] = []

    for unit_price, eta, vendor_id, stock in eligible[:vendor_limit]:
        if remaining <= 0:
            break
        take_qty = min(remaining, stock)
        extra_per_unit = max(Decimal("0.00"), unit_price - base_price)
        additional_cost = _round_inr(extra_per_unit * Decimal(take_qty))

        allocations.append(
            VendorAllocation(
                po_id=po_id,
                sku=sku,
                vendor_id=vendor_id,
                quantity=take_qty,
                unit_price_inr=_round_inr(unit_price),
                arrival_date=eta,
                additional_cost_inr=additional_cost,
            )
        )
        remaining -= take_qty

    return allocations, remaining == 0


def build_recommended_plan(
    shortages: List[dict[str, Any]],
    candidate_vendors: List[dict[str, Any]],
) -> RecommendedPlan:
    """
    Build a RecommendedPlan across one or more PO/SKU shortage items.

    Each item in `shortages` should provide:
        - po_id: str
        - sku: str
        - required_qty: int (or shortage_qty directly)
        - warehouse_stock: int (optional if shortage_qty is given)
        - required_by: date | str
        - baseline_unit_price_inr: Decimal | str | float | int (optional)
    """
    all_allocations: List[VendorAllocation] = []
    all_covered = True

    for item in shortages:
        po_id = str(item["po_id"])
        sku = str(item["sku"])
        required_by = item["required_by"]
        baseline_price = item.get("baseline_unit_price_inr", Decimal("0.00"))

        if "shortage_qty" in item and item["shortage_qty"] is not None:
            shortage_qty = max(0, int(item["shortage_qty"]))
        else:
            req_qty = int(item.get("required_qty", 0))
            wh_stock = int(item.get("warehouse_stock", 0))
            shortage_qty = max(0, req_qty - wh_stock)

        item_allocs, covered = select_vendor_allocations_for_shortage(
            po_id=po_id,
            sku=sku,
            shortage_qty=shortage_qty,
            required_by=required_by,
            candidate_vendors=candidate_vendors,
            baseline_unit_price_inr=baseline_price,
            max_vendors=2,
        )
        all_allocations.extend(item_allocs)
        if not covered:
            all_covered = False

    return RecommendedPlan(
        vendor_allocations=all_allocations,
        all_shortages_covered=all_covered,
    )


def total_additional_backup_cost(plan: RecommendedPlan) -> Decimal:
    """Sum additional_cost_inr across all vendor allocations in Decimal."""
    total = sum(
        (_to_decimal(alloc.additional_cost_inr) for alloc in plan.vendor_allocations),
        Decimal("0.00"),
    )
    return _round_inr(total)