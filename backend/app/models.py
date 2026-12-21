from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, ForeignKey, Text
from sqlalchemy.orm import declarative_base

Base = declarative_base()


def _utcnow():
    return datetime.now(timezone.utc)


class FeederEnergyMonthly(Base):
    """PS-3 Dataset 1: Monthly feeder energy & revenue accounting (disconnected from inspections)."""
    __tablename__ = "feeder_energy_monthly"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    feeder_id = Column(String, nullable=False, index=True)
    feeder_name = Column(String, nullable=True)
    circle = Column(String, nullable=True, index=True)
    division = Column(String, nullable=True, index=True)
    month = Column(String, nullable=False, index=True)  # YYYY-MM
    input_energy = Column(Float, nullable=False, default=0.0)
    billed_energy = Column(Float, nullable=False, default=0.0)
    billed_amount = Column(Float, nullable=False, default=0.0)
    collected_amount = Column(Float, nullable=False, default=0.0)
    billing_efficiency = Column(Float, nullable=True)
    collection_efficiency = Column(Float, nullable=True)
    atc_loss_pct = Column(Float, nullable=True)
    expected_rupee_loss = Column(Float, nullable=True)
    data_quality_flag = Column(String, nullable=True)
    created_at = Column(DateTime, nullable=False, default=_utcnow)


class EnforcementInspection(Base):
    """PS-3 Dataset 2: Enforcement inspections (disconnected from feeder_energy_monthly)."""
    __tablename__ = "enforcement_inspections"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    masked_consumer_id = Column(String, nullable=False, index=True)
    inspection_date = Column(String, nullable=False, index=True)
    month = Column(String, nullable=True, index=True)
    circle = Column(String, nullable=True, index=True)
    division = Column(String, nullable=True, index=True)
    sub_division = Column(String, nullable=True, index=True)
    section = Column(String, nullable=True, index=True)
    irregularity_category = Column(String, nullable=False, index=True)
    assessment_amount = Column(Float, nullable=False, default=0.0)
    is_no_irregularity = Column(Boolean, nullable=False, default=False)
    data_quality_flag = Column(String, nullable=True)
    created_at = Column(DateTime, nullable=False, default=_utcnow)


class DataQualityIssue(Base):
    """Logs nulls, negatives, and duplicates during CSV ingestion instead of silently dropping them."""
    __tablename__ = "data_quality_issues"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    dataset = Column(String, nullable=False, index=True)  # feeder_energy_monthly | enforcement_inspections
    row_index = Column(Integer, nullable=True)
    record_key = Column(String, nullable=True)
    issue_type = Column(String, nullable=False, index=True)  # null | negative | duplicate | anomaly
    column_name = Column(String, nullable=True)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=_utcnow)


class FeederPrediction(Base):
    """Predictions for feeder billed_energy, billed_amount, collected_amount + SHAP drivers."""
    __tablename__ = "feeder_predictions"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    feeder_id = Column(String, nullable=False, index=True)
    month = Column(String, nullable=False, index=True)
    circle = Column(String, nullable=True)
    division = Column(String, nullable=True)
    input_energy = Column(Float, nullable=False)
    pred_billed_energy = Column(Float, nullable=True)
    pred_billed_amount = Column(Float, nullable=True)
    pred_collected_amount = Column(Float, nullable=True)
    pred_billing_efficiency = Column(Float, nullable=True)
    pred_collection_efficiency = Column(Float, nullable=True)
    pred_atc_loss_pct = Column(Float, nullable=True)
    shap_drivers_json = Column(Text, nullable=True)
    model_version = Column(String, nullable=True)
    created_at = Column(DateTime, nullable=False, default=_utcnow)


class InspectionPrediction(Base):
    """Predictions for irregularity category (conditional on inspection) & assessment amount quantiles."""
    __tablename__ = "inspection_predictions"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    masked_consumer_id = Column(String, nullable=True, index=True)
    circle = Column(String, nullable=True)
    division = Column(String, nullable=True)
    sub_division = Column(String, nullable=True)
    section = Column(String, nullable=True)
    predicted_category = Column(String, nullable=True)
    category_probabilities_json = Column(Text, nullable=True)
    low_support_warning = Column(Boolean, nullable=False, default=False)
    pred_assessment_p10 = Column(Float, nullable=True)
    pred_assessment_p50 = Column(Float, nullable=True)
    pred_assessment_p90 = Column(Float, nullable=True)
    shap_drivers_json = Column(Text, nullable=True)
    model_version = Column(String, nullable=True)
    created_at = Column(DateTime, nullable=False, default=_utcnow)


class InspectionBatch(Base):
    """Route-friendly inspection batch grouped by Section."""
    __tablename__ = "inspection_batches"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    batch_code = Column(String, nullable=False, unique=True, index=True)
    circle = Column(String, nullable=True)
    division = Column(String, nullable=True)
    sub_division = Column(String, nullable=True)
    section = Column(String, nullable=False, index=True)
    status = Column(String, nullable=False, default="Recommended")
    item_count = Column(Integer, nullable=False, default=0)
    expected_assessment_inr = Column(Float, nullable=False, default=0.0)
    created_by = Column(String, nullable=True)
    approved_by = Column(String, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=_utcnow)


class Case(Base):
    """
    Inspection queue items & human verification workflow.
    unique=True on consumer_id is intentionally removed so repeat inspections are supported.
    """
    __tablename__ = "cases"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    consumer_id = Column(String, nullable=False, index=True)  # Always masked consumer ID
    batch_id = Column(Integer, ForeignKey("inspection_batches.id"), nullable=True)
    circle = Column(String, nullable=True)
    division = Column(String, nullable=True)
    sub_division = Column(String, nullable=True)
    section = Column(String, nullable=True, index=True)
    status = Column(String, nullable=False, default="Recommended")
    risk_level = Column(String, nullable=False, default="Medium")
    cause = Column(String, nullable=False, default="Pending Inspection")
    irregularity_category = Column(String, nullable=True)
    anomaly_score = Column(Float, nullable=False, default=0.0)
    confidence = Column(Float, nullable=False, default=0.0)
    first_flagged_at = Column(DateTime, nullable=False, default=_utcnow)
    last_updated_at = Column(DateTime, nullable=False, default=_utcnow)
    note = Column(Text, nullable=True)
    evidence = Column(Text, nullable=True)
    counter_evidence = Column(Text, nullable=True)
    recommended_action = Column(Text, nullable=True)
    estimated_loss = Column(Float, nullable=True, default=0.0)
    priority = Column(Float, nullable=True, default=0.0)
    verified_by = Column(String, nullable=True)
    verified_at = Column(DateTime, nullable=True)


class CaseEvent(Base):
    __tablename__ = "case_events"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False)
    event_type = Column(String, nullable=False)
    actor_role = Column(String, nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=_utcnow)


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    consumer_id = Column(String, nullable=False)
    risk_level = Column(String, nullable=False)
    cause = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, nullable=False, default=_utcnow)


# Legacy read-only compatibility models (unused by PS-3 routes, kept only if old DB is opened)
class Feeder(Base):
    __tablename__ = "feeders"
    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)


class Transformer(Base):
    __tablename__ = "transformers"
    id = Column(String, primary_key=True, index=True)
    feeder_id = Column(String, ForeignKey("feeders.id"), nullable=False)


class Consumer(Base):
    __tablename__ = "consumers"
    id = Column(String, primary_key=True, index=True)
    category = Column(String, nullable=False)
    feeder_id = Column(String, ForeignKey("feeders.id"), nullable=False)
    transformer_id = Column(String, ForeignKey("transformers.id"), nullable=False)


class PipelineMetric(Base):
    __tablename__ = "pipeline_metrics"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    consumer_id = Column(String, nullable=False)
    ingest_to_detect_ms = Column(Float, nullable=False)
    detect_to_store_ms = Column(Float, nullable=False)
    ts = Column(DateTime, nullable=False, default=_utcnow)
