from datetime import date
from decimal import Decimal

from schemas import ForceMajeureTerms, PenaltyTerms, RateTier
from services.penalty import calculate_financial_breakdown
from services.supplier import (
    build_recommended_plan,
    total_additional_backup_cost,
)


def test_tiered_penalty_with_grace_and_cap():
    terms = PenaltyTerms(
        basis="percent_of_line_value",
        grace_days=2,
        tiers=[
            RateTier(from_chargeable_day=1, to_chargeable_day=2, rate=Decimal("0.01")),
            RateTier(from_chargeable_day=3, to_chargeable_day=None, rate=Decimal("0.02")),
        ],
        cap_type="percent_of_line_value",
        cap_value=Decimal("0.10"),
    )
    # delay_days=5, grace_days=2 -> 3 chargeable days: 1% + 1% + 2% = 4% of 200,000 = 8,000.00
    breakdown = calculate_financial_breakdown(
        line_value_inr="200000.00",
        delay_days=5,
        force_majeure_exempt_days=0,
        penalty_terms=terms,
        backup_cost_inr="3500.00",
    )
    assert breakdown.base_penalty == Decimal("8000.00")
    assert breakdown.backup_cost == Decimal("3500.00")
    assert breakdown.total_exposure == Decimal("11500.00")
    assert breakdown.currency == "INR"


def test_two_vendor_split_skips_late_vendor():
    shortages = [
        {
            "po_id": "PO-101",
            "sku": "BAT-48V",
            "required_qty": 500,
            "warehouse_stock": 100,
            "required_by": date(2026, 12, 15),
            "baseline_unit_price_inr": Decimal("1000.00"),
        }
    ]
    vendors = [
        # Cheapest, but arrives late -> excluded
        {
            "vendor_id": "V-SLOW",
            "sku": "BAT-48V",
            "available_qty": 1000,
            "unit_price_inr": "800.00",
            "delivery_date": date(2026, 12, 18),
        },
        # On time, cheapest valid -> supplies 250 of 400 needed
        {
            "vendor_id": "V-1",
            "sku": "BAT-48V",
            "available_qty": 250,
            "unit_price_inr": "1100.00",
            "delivery_date": date(2026, 12, 14),
        },
        # On time, second cheapest -> supplies remaining 150
        {
            "vendor_id": "V-2",
            "sku": "BAT-48V",
            "available_qty": 300,
            "unit_price_inr": "1200.00",
            "delivery_date": date(2026, 12, 15),
        },
    ]

    plan = build_recommended_plan(shortages=shortages, candidate_vendors=vendors)
    extra_cost = total_additional_backup_cost(plan)

    assert plan.all_shortages_covered is True
    assert len(plan.vendor_allocations) == 2
    assert plan.vendor_allocations[0].vendor_id == "V-1"
    assert plan.vendor_allocations[0].quantity == 250
    assert plan.vendor_allocations[1].vendor_id == "V-2"
    assert plan.vendor_allocations[1].quantity == 150
    # Extra above 1000: (100 * 250) + (200 * 150) = 25,000 + 30,000 = 55,000.00
    assert extra_cost == Decimal("55000.00")