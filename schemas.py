from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import List, Literal, Optional
from pydantic import BaseModel


class Authority(str, Enum):
    OFFICIAL = "official"      # government / port authority
    SUPPLIER = "supplier"


class EventType(str, Enum):
    PORT_CLOSURE = "port_closure"
    NATURAL_DISASTER = "natural_disaster"
    CARRIER_OR_TRANSPORT = "carrier_or_transport"
    EQUIPMENT_FAILURE = "equipment_failure"
    OTHER = "other"


# ---- one per source document (LLM output) ----
class ExtractedSignal(BaseModel):
    source_id: str                      # from scenario.json
    authority: Authority                # from scenario.json, NOT the LLM
    issued_at: datetime                 # from scenario.json, NOT the LLM
    supplier_id: Optional[str] = None
    shipment_id: Optional[str] = None
    po_ids: List[str] = []
    original_due_date: Optional[date] = None
    revised_delivery_date: Optional[date] = None
    stated_delay_days: Optional[int] = None
    cause: Optional[str] = None
    event_type: EventType = EventType.OTHER
    event_time: Optional[datetime] = None
    notice_time: Optional[datetime] = None
    official_evidence_provided: bool = False
    raw_quote: str                      # verbatim evidence for the delay
    injection_suspected: bool = False


# ---- contract terms (LLM parses clause text, Python checks quotes) ----
class RateTier(BaseModel):
    from_chargeable_day: int            # 1-based
    to_chargeable_day: Optional[int]    # None = open-ended
    rate: Decimal                       # 0.005 = 0.5%, or INR/day if flat


class FinancialBreakdown(BaseModel):
    base_penalty: Decimal
    backup_cost: Decimal
    total_exposure: Decimal
    currency: str = "INR"

class PenaltyTerms(BaseModel):
    basis: Literal["percent_of_line_value", "flat_inr_per_day"]
    grace_days: int
    tiers: List[RateTier]
    cap_type: Literal["percent_of_line_value", "absolute_inr"]
    cap_value: Decimal


class ForceMajeureTerms(BaseModel):
    qualifying_events: List[EventType]
    notice_window_hours: Optional[int]
    requires_official_evidence: bool
    excluded_events: List[EventType] = []


class Citation(BaseModel):
    doc_name: str
    section: str
    page: int
    quote: str                          # must appear verbatim in the PDF


class ContractTerms(BaseModel):
    contract_id: str
    penalty: PenaltyTerms
    force_majeure: ForceMajeureTerms
    citations: List[Citation]


# ---- resolved facts handed to M2 ----
class ResolvedIncident(BaseModel):
    shipment_id: str
    affected_po_ids: List[str]
    original_due_date: date
    revised_delivery_date: date
    delay_days: int                     # computed in Python from the dates
    force_majeure_exempt_days: int      # computed by FM rule check
    contract: ContractTerms
    confidence_score: float
    conflict_alerts: List["ConflictAlert"] = []
    supplier_id: Optional[str] = None
    injection_detected: bool = False
    unverified_citations: int = 0


class ConflictAlert(BaseModel):
    field: str
    winning_source_id: str
    losing_source_id: str
    winning_value: str
    losing_value: str
    resolution_rule: str                # e.g. "official outranks supplier"


    class FinancialBreakdown(BaseModel):
        base_penalty: Decimal
        backup_cost: Decimal
        total_exposure: Decimal
        currency: str = "INR"


class VendorAllocation(BaseModel):
    po_id: str
    sku: str
    vendor_id: str
    quantity: int
    unit_price_inr: Decimal
    arrival_date: date
    additional_cost_inr: Decimal


class RecommendedPlan(BaseModel):
    vendor_allocations: List[VendorAllocation]
    all_shortages_covered: bool = True