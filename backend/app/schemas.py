from pydantic import BaseModel, ConfigDict
from typing import Optional, List, Dict, Any


class FeederAuditRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    feeder_id: str
    feeder_name: Optional[str] = None
    circle: Optional[str] = None
    division: Optional[str] = None
    month: str
    input_energy: float
    billed_energy: float
    billed_amount: float
    collected_amount: float
    billing_efficiency: float
    collection_efficiency: float
    atc_loss_pct: float
    expected_rupee_loss: float
    loss_band: str
    data_quality_flag: Optional[str] = None


class FeederPredictRequest(BaseModel):
    feeder_id: Optional[str] = None
    input_energy: float
    month: str  # YYYY-MM or month number
    circle: Optional[str] = "Unknown"
    division: Optional[str] = "Unknown"


class IrregularityPredictRequest(BaseModel):
    masked_consumer_id: Optional[str] = None
    inspection_date: Optional[str] = None
    circle: Optional[str] = "Unknown"
    division: Optional[str] = "Unknown"
    sub_division: Optional[str] = "Unknown"
    section: Optional[str] = "Unknown"


class AssessmentPredictRequest(BaseModel):
    masked_consumer_id: Optional[str] = None
    inspection_date: Optional[str] = None
    circle: Optional[str] = "Unknown"
    division: Optional[str] = "Unknown"
    sub_division: Optional[str] = "Unknown"
    section: Optional[str] = "Unknown"
    irregularity_category: Optional[str] = None


class CaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    case_id: Optional[str] = None
    consumer_id: str
    circle: Optional[str] = None
    division: Optional[str] = None
    sub_division: Optional[str] = None
    section: Optional[str] = None
    status: str
    risk_level: str
    cause: str
    irregularity_category: Optional[str] = None
    anomaly_score: float
    confidence: Optional[float] = 0.0
    first_flagged_at: Optional[Any] = None
    last_updated: Optional[str] = None
    last_updated_at: Optional[Any] = None
    note: Optional[str] = None
    evidence: Optional[Any] = None
    counter_evidence: Optional[Any] = None
    recommended_action: Optional[str] = None
    estimated_loss: Optional[float] = 0.0
    priority_rank: Optional[int] = None
    priority: Optional[float] = 0.0
    verified_by: Optional[str] = None
    verified_at: Optional[Any] = None


class CaseStatusUpdate(BaseModel):
    status: str
    note: Optional[str] = None


class AlertOut(BaseModel):
    id: int
    consumer_id: str
    risk_level: str
    cause: str
    message: str
    is_read: bool
    ts: Optional[str] = None
    created_at: Optional[Any] = None
