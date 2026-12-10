from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class IncidentStatus(str, Enum):
    COMPLETED = "COMPLETED"
    PAUSED_HITL_REQUIRED = "PAUSED_HITL_REQUIRED"
    FAILED = "FAILED"


class Authority(str, Enum):
    OFFICIAL = "official"
    SUPPLIER = "supplier"


class EventType(str, Enum):
    PORT_CLOSURE = "port_closure"
    NATURAL_DISASTER = "natural_disaster"
    CARRIER_OR_TRANSPORT = "carrier_or_transport"
    EQUIPMENT_FAILURE = "equipment_failure"
    OTHER = "other"


# ---------- M1: extraction ----------
class ExtractedSignal(BaseModel):
    source_id: str
    authority: Authority
    issued_at: datetime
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
    raw_quote: str = ""
    injection_suspected: bool = False


# ---------- M1: contract terms ----------
class RateTier(BaseModel):
    from_chargeable_day: int
    to_chargeable_day: Optional[int] = None
    rate: Decimal


class PenaltyTerms(BaseModel):
    basis: Literal["percent_of_line_value", "flat_inr_per_day"]
    grace_days: int
    tiers: List[RateTier]
    cap_type: Literal["percent_of_line_value", "absolute_inr"]
    cap_value: Decimal


class ForceMajeureTerms(BaseModel):
    qualifying_events: List[EventType]
    notice_window_hours: Optional[int] = None
    requires_official_evidence: bool = True
    excluded_events: List[EventType] = []


class Citation(BaseModel):
    doc_name: str
    section: str
    page: int = 1
    quote: str


class ContractTerms(BaseModel):
    contract_id: str
    penalty: PenaltyTerms
    force_majeure: ForceMajeureTerms
    citations: List[Citation]


class ConflictAlert(BaseModel):
    field: str
    winning_source_id: str
    losing_source_id: str
    winning_value: str
    losing_value: str
    resolution_rule: str


# ---------- M1 -> M2 handoff ----------
class ResolvedIncident(BaseModel):
    shipment_id: str
    supplier_id: Optional[str] = None
    affected_po_ids: List[str]
    original_due_date: date
    revised_delivery_date: date
    delay_days: int
    force_majeure_exempt_days: int
    contract: ContractTerms
    confidence_score: float
    conflict_alerts: List[ConflictAlert] = []
    injection_detected: bool = False
    unverified_citations: int = 0


# ---------- M2 outputs ----------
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


# ---------- final report (M3 assembles) ----------
class Metrics(BaseModel):
    latency_ms: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0


class MitigationReport(BaseModel):
    incident_id: str
    status: IncidentStatus
    confidence_score: float = Field(ge=0.0, le=1.0)
    affected_pos: List[str]
    financial_breakdown: Optional[FinancialBreakdown] = None
    recommended_plan: Optional[RecommendedPlan] = None
    citations: List[Citation] = []
    conflict_alerts: List[ConflictAlert] = []
    metrics: Metrics = Metrics()