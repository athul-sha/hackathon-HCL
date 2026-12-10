import asyncio
from datetime import date, timedelta
from typing import List, Tuple

from schemas import (Authority, ConflictAlert, EventType, ExtractedSignal,
                     ForceMajeureTerms, ResolvedIncident)
from services.confidence import score
from services.extraction import extract_all
from services.retrieval import get_contract_terms, load_scenario

RANK = {Authority.OFFICIAL: 2, Authority.SUPPLIER: 1}


# ======================= The Judge =======================
def effective_delay(s: ExtractedSignal):
    if s.revised_delivery_date and s.original_due_date:
        return (s.revised_delivery_date - s.original_due_date).days
    return s.stated_delay_days


def resolve(signals: List[ExtractedSignal]) -> Tuple[ExtractedSignal, List[ConflictAlert]]:
    ranked = sorted(signals, key=lambda s: (RANK[s.authority], s.issued_at), reverse=True)
    winner, others = ranked[0], ranked[1:]
    alerts: List[ConflictAlert] = []

    for o in others:
        wv, ov, field = effective_delay(winner), effective_delay(o), "delay_days"
        if wv is None or ov is None:
            wv, ov, field = winner.revised_delivery_date, o.revised_delivery_date, "revised_delivery_date"
        if wv is not None and ov is not None and wv != ov:
            rule = ("official source outranks supplier"
                    if RANK[winner.authority] != RANK[o.authority]
                    else "newer issued_at wins")
            alerts.append(ConflictAlert(
                field=field, winning_source_id=winner.source_id,
                losing_source_id=o.source_id, winning_value=str(wv),
                losing_value=str(ov), resolution_rule=rule))

    # fill gaps in the winner from other sources; never overwrite what it already has
    merged = winner.model_copy(deep=True)
    for o in others:
        for fld in ("shipment_id", "supplier_id", "original_due_date",
                    "revised_delivery_date", "event_time", "notice_time", "cause"):
            if getattr(merged, fld) is None and getattr(o, fld) is not None:
                setattr(merged, fld, getattr(o, fld))
        if merged.event_type == EventType.OTHER and o.event_type != EventType.OTHER:
            merged.event_type = o.event_type
        merged.po_ids = sorted(set(merged.po_ids) | set(o.po_ids))
        merged.official_evidence_provided |= o.official_evidence_provided
        merged.injection_suspected |= o.injection_suspected
    return merged, alerts


# ======================= force-majeure rule (Python decides) =======================
def _naive(dt):
    return dt.replace(tzinfo=None) if dt is not None else None


def exempt_days(delay_days: int, sig: ExtractedSignal, fm: ForceMajeureTerms) -> int:
    """All delay days are exempt if the event qualifies under the clause, else 0."""
    if sig.event_type in fm.excluded_events:
        return 0
    if fm.qualifying_events and sig.event_type not in fm.qualifying_events:
        return 0
    if fm.requires_official_evidence and not sig.official_evidence_provided:
        return 0
    if fm.notice_window_hours is not None:
        ev, nt = _naive(sig.event_time), _naive(sig.notice_time)
        if ev is None or nt is None:
            return 0
        if (nt - ev).total_seconds() / 3600 > fm.notice_window_hours:
            return 0
    return delay_days


# ======================= glue: sources -> ResolvedIncident =======================
def match_pos(sig: ExtractedSignal, erp: dict) -> List[dict]:
    """Affected PO lines = same shipment OR PO listed in the notice. Distractors drop out."""
    lines = []
    for line in erp["purchase_orders"]:
        if line.get("status") != "OPEN":
            continue
        if (sig.shipment_id and line["shipment_id"] == sig.shipment_id) or line["po_id"] in sig.po_ids:
            lines.append(line)
    return lines


async def resolve_incident(scenario: dict) -> ResolvedIncident:
    erp = scenario["erp"]

    signals = await extract_all(scenario["sources"])          # Reader (parallel)
    merged, alerts = resolve(signals)                          # Judge

    lines = match_pos(merged, erp)
    if not lines:
        raise ValueError("No affected purchase orders matched")
    po_ids = sorted({l["po_id"] for l in lines})

    contract_id = lines[0]["contract_id"]                      # Lawyer
    terms, dropped = await get_contract_terms(contract_id)

    original = merged.original_due_date or date.fromisoformat(lines[0]["original_due_date"])
    if merged.revised_delivery_date is not None:
        revised = merged.revised_delivery_date
    elif merged.stated_delay_days is not None:
        revised = original + timedelta(days=merged.stated_delay_days)
    else:
        raise ValueError("No revised date or delay found")
    delay = (revised - original).days                          # computed in Python

    exempt = exempt_days(delay, merged, terms.force_majeure)   # decided in Python

    injection = any(s.injection_suspected for s in signals)
    conf = score(bool(alerts), injection, dropped)             # Skeptic

    return ResolvedIncident(
        shipment_id=merged.shipment_id or lines[0]["shipment_id"],
        supplier_id=merged.supplier_id or lines[0]["supplier_id"],
        affected_po_ids=po_ids,
        original_due_date=original,
        revised_delivery_date=revised,
        delay_days=delay,
        force_majeure_exempt_days=exempt,
        contract=terms,
        confidence_score=conf,
        conflict_alerts=alerts,
        injection_detected=injection,
        unverified_citations=dropped,
    )


if __name__ == "__main__":
    import sys
    from services.extraction import start_usage

    sid = sys.argv[1] if len(sys.argv) > 1 else "SG-01"
    usage = start_usage()
    result = asyncio.run(resolve_incident(load_scenario(sid)))
    print(result.model_dump_json(indent=2))
    print(f"\nLLM calls={usage.calls} tokens={usage.total_tokens} cost=${usage.cost_usd:.4f}")