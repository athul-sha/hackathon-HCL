
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import List, Literal, Optional, Dict
from uuid import UUID

from pydantic import BaseModel, Field


# ==========================================
# BUSINESS LOGIC SCHEMAS
# ==========================================

class Authority(str, Enum):
    OFFICIAL = "official"
    SUPPLIER = "supplier"


class EventType(str, Enum):
    PORT_CLOSURE = "port_closure"
    NATURAL_DISASTER = "natural_disaster"
    CARRIER_OR_TRANSPORT = "carrier_or_transport"
    EQUIPMENT_FAILURE = "equipment_failure"
    OTHER = "other"


class ExtractedSignal(BaseModel):
    source_id: str
    authority: Authority
    issued_at: datetime
    supplier_id: Optional[str] = None
    shipment_id: Optional[str] = None
    po_ids: List[str] = Field(default_factory=list)
    original_due_date: Optional[date] = None
    revised_delivery_date: Optional[date] = None
    stated_delay_days: Optional[int] = None
    cause: Optional[str] = None
    event_type: EventType = EventType.OTHER
    event_time: Optional[datetime] = None
    notice_time: Optional[datetime] = None
    official_evidence_provided: bool = False
    raw_quote: str
    injection_suspected: bool = False


class RateTier(BaseModel):
    from_chargeable_day: int
    to_chargeable_day: Optional[int]
    rate: Decimal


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
    excluded_events: List[EventType] = Field(default_factory=list)


class Citation(BaseModel):
    doc_name: str
    section: str
    page: Optional[int] = None
    quote: str


class ContractTerms(BaseModel):
    contract_id: str
    penalty: PenaltyTerms
    force_majeure: ForceMajeureTerms
    citations: List[Citation]


class ConflictAlert(BaseModel):
    # Detailed business-logic conflict fields
    field: Optional[str] = None
    winning_source_id: Optional[str] = None
    losing_source_id: Optional[str] = None
    winning_value: Optional[str] = None
    losing_value: Optional[str] = None
    resolution_rule: Optional[str] = None

    # Mitigation report conflict fields
    description: Optional[str] = None
    source_1: Optional[str] = None
    source_2: Optional[str] = None
    resolution: Optional[str] = None


class ResolvedIncident(BaseModel):
    shipment_id: str
    affected_po_ids: List[str]
    original_due_date: date
    revised_delivery_date: date
    delay_days: int
    force_majeure_exempt_days: int
    contract: ContractTerms
    confidence_score: float
    conflict_alerts: List[ConflictAlert] = Field(default_factory=list)
    supplier_id: Optional[str] = None
    injection_detected: bool = False
    unverified_citations: int = 0


# ==========================================
# BACKEND / MITIGATION REPORT SCHEMAS
# ==========================================

class IncidentStatus(str, Enum):
    COMPLETED = "COMPLETED"
    PAUSED_HITL_REQUIRED = "PAUSED_HITL_REQUIRED"
    FAILED = "FAILED"


class FinancialBreakdown(BaseModel):
    base_penalty: Decimal = Decimal("0")
    backup_cost: Decimal = Decimal("0")
    total_exposure: Decimal = Decimal("0")


class RecommendedPlan(BaseModel):
    vendor_allocation: Dict[str, str] = Field(default_factory=dict)
    extra_costs: Decimal = Decimal("0")
    arrival_timing: Optional[str] = None


class Metrics(BaseModel):
    latency_ms: float = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0


class MitigationReport(BaseModel):
    incident_id: UUID
    status: IncidentStatus
    confidence_score: float = Field(ge=0, le=1)
    affected_pos: List[str] = Field(default_factory=list)
    financial_breakdown: FinancialBreakdown
    recommended_plan: RecommendedPlan
    citations: List[Citation] = Field(default_factory=list)
    conflict_alerts: List[ConflictAlert] = Field(default_factory=list)
    metrics: Metrics
