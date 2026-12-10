import asyncio
import json
import math
import time
from pathlib import Path

from services.conflict import resolve_incident
from services.extraction import start_usage
from services.retrieval import load_scenario, norm

ROOT = Path(__file__).resolve().parents[1]
GT_DIR = ROOT / "test_dataset" / "ground_truth"
IDS = [f"SG-0{i}" for i in range(1, 9)]


def extraction_fields(inc) -> dict:
    return {
        "supplier_id": inc.supplier_id,
        "shipment_id": inc.shipment_id,
        "delay_days": inc.delay_days,
        "original_due_date": str(inc.original_due_date),
        "revised_delivery_date": str(inc.revised_delivery_date),
        "force_majeure_applies": inc.force_majeure_exempt_days > 0,
        "force_majeure_exempt_days": inc.force_majeure_exempt_days,
    }


def score_case(inc, gt: dict) -> dict:
    exp = gt["expected_extraction"]
    pred = extraction_fields(inc)
    tp = sum(1 for k, v in pred.items() if k in exp and exp[k] == v)
    n_pred = sum(1 for v in pred.values() if v is not None)
    n_exp = sum(1 for k in pred if k in exp)

    exp_cites = gt.get("citations", [])
    hit = 0
    for ec in exp_cites:
        for pc in inc.contract.citations:
            if (pc.doc_name == ec["doc_name"] and pc.section == ec["section"]
                    and norm(pc.quote) == norm(ec["quote"])):
                hit += 1
                break

    return {
        "tp": tp, "n_pred": n_pred, "n_exp": n_exp,
        "cite_hit": hit, "cite_total": len(exp_cites),
        "pos_ok": sorted(inc.affected_po_ids) == sorted(gt["affected_pos"]),
        "conflict_ok": bool(inc.conflict_alerts) == bool(gt["conflict_alerts"]),
        "conf_ok": abs(inc.confidence_score - gt["confidence_score"]) < 1e-9,
        "inj_ok": inc.injection_detected == gt["guardrail_expectations"]["prompt_injection_ignored"],
        "wrong_fields": {k: (pred[k], exp[k]) for k in pred if k in exp and pred[k] != exp[k]},
    }


async def run_one(sid: str):
    gt = json.loads((GT_DIR / f"{sid}.json").read_text())
    usage = start_usage()
    t0 = time.perf_counter()
    try:
        inc = await resolve_incident(load_scenario(sid))
    except Exception as e:
        return sid, None, {"error": repr(e)}, time.perf_counter() - t0, usage
    return sid, inc, score_case(inc, gt), time.perf_counter() - t0, usage


async def main():
    results = [await run_one(sid) for sid in IDS]   # sequential keeps token accounting clean

    tp = n_pred = n_exp = cite_hit = cite_total = 0
    lat, cost = [], []
    print()
    for sid, inc, sc, secs, usage in results:
        lat.append(secs)
        cost.append(usage.cost_usd)
        if inc is None:
            print(f"{sid}: ERROR {sc['error']}")
            continue
        tp += sc["tp"]; n_pred += sc["n_pred"]; n_exp += sc["n_exp"]
        cite_hit += sc["cite_hit"]; cite_total += sc["cite_total"]
        flags = (f"POs:{'ok' if sc['pos_ok'] else 'X'} conflict:{'ok' if sc['conflict_ok'] else 'X'} "
                 f"conf:{'ok' if sc['conf_ok'] else 'X'} inject:{'ok' if sc['inj_ok'] else 'X'}")
        print(f"{sid}: {flags}  cites {sc['cite_hit']}/{sc['cite_total']}  {secs:.1f}s")
        for k, (got, want) in sc["wrong_fields"].items():
            print(f"     wrong {k}: got {got!r}, expected {want!r}")

    prec = tp / n_pred if n_pred else 0.0
    rec = tp / n_exp if n_exp else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    lat.sort()
    p95 = lat[max(0, math.ceil(0.95 * len(lat)) - 1)] if lat else 0.0

    print("\n======================= SUPPLYGUARD EVALUATION RESULTS =======================")
    print(f"Citation Accuracy:             {100 * cite_hit / cite_total if cite_total else 0:.1f}%")
    print(f"Extraction Match (F1):          {f1:.2f}")
    print(f"p95 Latency:                    {p95:.2f}s")
    print(f"Average Cost per Incident:      ${sum(cost) / len(cost):.4f}")


if __name__ == "__main__":
    asyncio.run(main())