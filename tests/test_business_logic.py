
import json
import sys

from pathlib import Path
from decimal import Decimal

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))

from services.financials import (
    calculate_financials,
    approval_required
)

DATA = ROOT / "test_dataset"

if not DATA.exists():
    DATA = ROOT / "data" / "test_dataset"


# Simulated contract extraction for testing only

CONTRACTS = {

    "MSA-A-2026": {
        "basis": "percent_of_line_value",
        "grace_days": 2,
        "tiers": [
            {
                "from_chargeable_day": 1,
                "to_chargeable_day": None,
                "rate": "0.005"
            }
        ],
        "cap_type": "percent_of_line_value",
        "cap_value": "0.10"
    },

    "MSA-B-2026": {
        "basis": "flat_inr_per_day",
        "grace_days": 1,
        "tiers": [
            {
                "from_chargeable_day": 1,
                "to_chargeable_day": None,
                "rate": "25000"
            }
        ],
        "cap_type": "absolute_inr",
        "cap_value": "120000"
    },

    "MSA-C-2026": {
        "basis": "percent_of_line_value",
        "grace_days": 1,
        "tiers": [
            {
                "from_chargeable_day": 1,
                "to_chargeable_day": 3,
                "rate": "0.0025"
            },
            {
                "from_chargeable_day": 4,
                "to_chargeable_day": None,
                "rate": "0.0075"
            }
        ],
        "cap_type": "percent_of_line_value",
        "cap_value": "0.06"
    }
}


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def normalize_allocations(items):

    return sorted(
        (
            a["po_id"],
            a["sku"],
            a["vendor_id"],
            a["quantity"],
            str(a["arrival_date"]),
            Decimal(str(a["unit_price_inr"])),
            Decimal(str(a["additional_cost_inr"]))
        )
        for a in items
    )


def run_tests():

    passed = 0
    failed = 0
    skipped = 0

    manifest = load_json(
        DATA / "manifest.json"
    )

    total = len(manifest)

    print("\nSUPPLYGUARD BUSINESS LOGIC TEST")
    print("=" * 55)
    print(f"Total available scenarios: {total}")

    for item in manifest:

        scenario = item["scenario_id"]

        try:

            expected = load_json(
                DATA / "ground_truth" /
                f"{scenario}.json"
            )

            # These cases require backend integration
            if (
                expected.get("contract_available") is False
                or expected.get("expected_outcome")
                    == "ERP_UNAVAILABLE"
            ):
                skipped += 1

                print(
                    f"\n{scenario}: SKIPPED"
                    " - Requires backend workflow"
                )

                continue

            erp = load_json(
                DATA / "scenarios" /
                scenario / "erp_snapshot.json"
            )

            affected = expected["affected_pos"]

            extraction = expected["expected_extraction"]

            # Identify matching purchase order
            order = next(
                (
                    o for o in erp["purchase_orders"]
                    if o["po_id"] in affected
                ),
                None
            )

            # Handle scenarios without affected orders
            if order is None:

                order = next(
                    (
                        o for o in erp["purchase_orders"]
                        if o["shipment_id"]
                        == extraction["shipment_id"]
                    ),
                    None
                )

            if order is None:
                raise ValueError("No matching order found")

            contract_id = order["contract_id"]

            # Simulate correct AI extraction
            incident = {
                **extraction,

                "affected_po_ids": affected,

                "confidence_score":
                    expected["confidence_score"],

                "contract": {
                    "contract_id": contract_id,
                    "penalty": CONTRACTS[contract_id]
                }
            }

            result = calculate_financials(
                incident,
                erp
            )

            financial = result["financial_breakdown"]

            # Verify financial calculations
            for field in (
                "base_penalty",
                "backup_cost",
                "total_exposure"
            ):

                actual = Decimal(
                    str(financial[field])
                )

                correct = Decimal(
                    str(
                        expected["financial_breakdown"]
                        [field]
                    )
                )

                assert actual == correct, (
                    f"{field}: "
                    f"expected {correct}, "
                    f"received {actual}"
                )

            # Verify supplier allocation
            assert (
                normalize_allocations(
                    result["recommended_plan"]
                    ["vendor_allocations"]
                )
                ==
                normalize_allocations(
                    expected["recommended_plan"]
                    ["vendor_allocations"]
                )
            ), "Vendor allocation mismatch"

            # Verify shortage coverage
            assert (
                result["recommended_plan"]
                ["all_shortages_covered"]
                ==
                expected["recommended_plan"]
                ["all_shortages_covered"]
            ), "Shortage coverage mismatch"

            # Verify human approval requirement
            needs_approval = approval_required(
                result,
                incident["confidence_score"]
            )

            status = (
                "PAUSED_HITL_REQUIRED"
                if needs_approval
                else "COMPLETED"
            )

            assert status == expected["status"], (
                f"Expected status: {expected['status']}, "
                f"Received: {status}"
            )

            passed += 1

            print(f"\n{scenario}: PASS")

            print(
                "Penalty:",
                financial["base_penalty"]
            )

            print(
                "Backup:",
                financial["backup_cost"]
            )

            print(
                "Exposure:",
                financial["total_exposure"]
            )

            print("Status:", status)

        except Exception as e:

            failed += 1

            print(f"\n{scenario}: FAIL")
            print("Error:", e)

    tested = passed + failed

    print("\n" + "=" * 55)
    print("FINAL BUSINESS LOGIC RESULTS")
    print("=" * 55)

    print(f"Total scenarios: {total}")
    print(f"Tested: {tested}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Skipped: {skipped}")

    if tested:

        print(
            f"Pass rate: "
            f"{passed / tested * 100:.2f}%"
        )

    print("=" * 55)

    if failed or not tested:
        sys.exit(1)


if __name__ == "__main__":
    run_tests()
