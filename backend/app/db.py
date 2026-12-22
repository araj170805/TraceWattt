from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy import create_engine, func, case as sa_case
from sqlalchemy.orm import sessionmaker

from .config import DATABASE_URL
from .models import (
    Base,
    FeederEnergyMonthly,
    EnforcementInspection,
    DataQualityIssue,
    FeederPrediction,
    InspectionPrediction,
    InspectionBatch,
    Case,
    CaseEvent,
    Alert,
)
from .services.atc_audit import compute_atc_metrics, classify_loss_band
from .services.security import mask_consumer_id

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    Base.metadata.create_all(bind=engine)


def get_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Feeder Energy Audit & Ranking (Zero hardcoded fallbacks)
# ---------------------------------------------------------------------------

def get_atc_overview(month: Optional[str] = None, circle: Optional[str] = None) -> Dict[str, Any]:
    db = SessionLocal()
    try:
        q = db.query(FeederEnergyMonthly)
        if month and month != "All":
            q = q.filter(FeederEnergyMonthly.month == month)
        if circle and circle != "All":
            q = q.filter(FeederEnergyMonthly.circle == circle)
        rows = q.all()
        if not rows:
            return {
                "feeder_count": 0,
                "record_count": 0,
                "total_input_energy": 0.0,
                "total_billed_energy": 0.0,
                "total_billed_amount": 0.0,
                "total_collected_amount": 0.0,
                "billing_efficiency": 0.0,
                "collection_efficiency": 0.0,
                "atc_loss_pct": 0.0,
                "total_expected_rupee_loss": 0.0,
                "months": [],
                "circles": [],
            }

        tot_in = sum(float(r.input_energy or 0.0) for r in rows)
        tot_be = sum(float(r.billed_energy or 0.0) for r in rows)
        tot_ba = sum(float(r.billed_amount or 0.0) for r in rows)
        tot_ca = sum(float(r.collected_amount or 0.0) for r in rows)
        metrics = compute_atc_metrics(tot_in, tot_be, tot_ba, tot_ca)

        all_months = sorted({r.month for r in db.query(FeederEnergyMonthly.month).distinct().all() if r.month})
        all_circles = sorted({r.circle for r in db.query(FeederEnergyMonthly.circle).distinct().all() if r.circle})

        return {
            "feeder_count": len({r.feeder_id for r in rows}),
            "record_count": len(rows),
            "total_input_energy": round(tot_in, 2),
            "total_billed_energy": round(tot_be, 2),
            "total_billed_amount": round(tot_ba, 2),
            "total_collected_amount": round(tot_ca, 2),
            "billing_efficiency": metrics["billing_efficiency"],
            "collection_efficiency": metrics["collection_efficiency"],
            "atc_loss_pct": metrics["atc_loss_pct"],
            "total_expected_rupee_loss": metrics["expected_rupee_loss"],
            "months": all_months,
            "circles": all_circles,
        }
    finally:
        db.close()


def list_feeder_audit(
    month: Optional[str] = None,
    circle: Optional[str] = None,
    loss_band: Optional[str] = None,
    limit: int = 200,
    offset: int = 0,
) -> List[Dict[str, Any]]:
    db = SessionLocal()
    try:
        q = db.query(FeederEnergyMonthly)
        if month and month != "All":
            q = q.filter(FeederEnergyMonthly.month == month)
        if circle and circle != "All":
            q = q.filter(FeederEnergyMonthly.circle == circle)
        rows = q.order_by(FeederEnergyMonthly.month.desc(), FeederEnergyMonthly.feeder_id.asc()).all()

        results = []
        for r in rows:
            m = compute_atc_metrics(r.input_energy, r.billed_energy, r.billed_amount, r.collected_amount)
            band = classify_loss_band(m["atc_loss_pct"])
            if loss_band and loss_band != "All" and band != loss_band:
                continue
            results.append({
                "id": r.id,
                "feeder_id": r.feeder_id,
                "feeder_name": r.feeder_name or r.feeder_id,
                "circle": r.circle or "Unknown",
                "division": r.division or "Unknown",
                "month": r.month,
                "input_energy": round(float(r.input_energy or 0.0), 2),
                "billed_energy": round(float(r.billed_energy or 0.0), 2),
                "billed_amount": round(float(r.billed_amount or 0.0), 2),
                "collected_amount": round(float(r.collected_amount or 0.0), 2),
                "billing_efficiency": m["billing_efficiency"],
                "collection_efficiency": m["collection_efficiency"],
                "atc_loss_pct": m["atc_loss_pct"],
                "expected_rupee_loss": m["expected_rupee_loss"],
                "loss_band": band,
                "data_quality_flag": r.data_quality_flag,
            })
        return results[offset: offset + limit]
    finally:
        db.close()


def get_feeder_monthly_series(feeder_id: str) -> List[Dict[str, Any]]:
    db = SessionLocal()
    try:
        rows = (
            db.query(FeederEnergyMonthly)
            .filter(FeederEnergyMonthly.feeder_id == feeder_id)
            .order_by(FeederEnergyMonthly.month.asc())
            .all()
        )
        out = []
        for r in rows:
            m = compute_atc_metrics(r.input_energy, r.billed_energy, r.billed_amount, r.collected_amount)
            out.append({
                "feeder_id": r.feeder_id,
                "feeder_name": r.feeder_name or r.feeder_id,
                "circle": r.circle,
                "division": r.division,
                "month": r.month,
                "input_energy": round(float(r.input_energy or 0.0), 2),
                "billed_energy": round(float(r.billed_energy or 0.0), 2),
                "billed_amount": round(float(r.billed_amount or 0.0), 2),
                "collected_amount": round(float(r.collected_amount or 0.0), 2),
                "billing_efficiency": m["billing_efficiency"],
                "collection_efficiency": m["collection_efficiency"],
                "atc_loss_pct": m["atc_loss_pct"],
                "expected_rupee_loss": m["expected_rupee_loss"],
                "loss_band": m["loss_band"],
            })
        return out
    finally:
        db.close()


def get_feeder_ranking(
    month: Optional[str] = None,
    circle: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    db = SessionLocal()
    try:
        q = db.query(FeederEnergyMonthly)
        if month and month != "All":
            q = q.filter(FeederEnergyMonthly.month == month)
        if circle and circle != "All":
            q = q.filter(FeederEnergyMonthly.circle == circle)
        rows = q.all()
        if not rows:
            return []

        agg: Dict[str, Dict[str, Any]] = {}
        for r in rows:
            entry = agg.setdefault(r.feeder_id, {
                "feeder_id": r.feeder_id,
                "feeder_name": r.feeder_name or r.feeder_id,
                "circle": r.circle or "Unknown",
                "division": r.division or "Unknown",
                "months_count": 0,
                "input_energy": 0.0,
                "billed_energy": 0.0,
                "billed_amount": 0.0,
                "collected_amount": 0.0,
            })
            entry["months_count"] += 1
            entry["input_energy"] += float(r.input_energy or 0.0)
            entry["billed_energy"] += float(r.billed_energy or 0.0)
            entry["billed_amount"] += float(r.billed_amount or 0.0)
            entry["collected_amount"] += float(r.collected_amount or 0.0)

        ranked = []
        for f_id, d in agg.items():
            m = compute_atc_metrics(d["input_energy"], d["billed_energy"], d["billed_amount"], d["collected_amount"])
            ranked.append({
                "feeder_id": f_id,
                "feeder_name": d["feeder_name"],
                "circle": d["circle"],
                "division": d["division"],
                "months_count": d["months_count"],
                "input_energy": round(d["input_energy"], 2),
                "billed_energy": round(d["billed_energy"], 2),
                "billed_amount": round(d["billed_amount"], 2),
                "collected_amount": round(d["collected_amount"], 2),
                "billing_efficiency": m["billing_efficiency"],
                "collection_efficiency": m["collection_efficiency"],
                "atc_loss_pct": m["atc_loss_pct"],
                "expected_rupee_loss": m["expected_rupee_loss"],
                "loss_band": m["loss_band"],
            })

        ranked.sort(key=lambda x: (x["expected_rupee_loss"], x["atc_loss_pct"]), reverse=True)
        for idx, item in enumerate(ranked[:limit], start=1):
            item["rank"] = idx
        return ranked[:limit]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 4-Level Geo Hotspot Drill-Down (Circle -> Division -> Sub-division -> Section)
# ---------------------------------------------------------------------------

def get_hotspots_drilldown(
    circle: Optional[str] = None,
    division: Optional[str] = None,
    sub_division: Optional[str] = None,
) -> Dict[str, Any]:
    db = SessionLocal()
    try:
        q = db.query(EnforcementInspection)
        level = "circle"
        group_col = EnforcementInspection.circle

        if circle and circle != "All":
            q = q.filter(EnforcementInspection.circle == circle)
            level = "division"
            group_col = EnforcementInspection.division
        if division and division != "All":
            q = q.filter(EnforcementInspection.division == division)
            level = "sub_division"
            group_col = EnforcementInspection.sub_division
        if sub_division and sub_division != "All":
            q = q.filter(EnforcementInspection.sub_division == sub_division)
            level = "section"
            group_col = EnforcementInspection.section

        rows = (
            q.with_entities(
                group_col.label("geo_name"),
                EnforcementInspection.irregularity_category.label("cat"),
                func.count(EnforcementInspection.id).label("cnt"),
                func.sum(func.coalesce(EnforcementInspection.assessment_amount, 0.0)).label("total_amt"),
                func.sum(sa_case((EnforcementInspection.is_no_irregularity == True, 1), else_=0)).label("no_irreg"),
            )
            .group_by(group_col, EnforcementInspection.irregularity_category)
            .all()
        )
        if not rows:
            return {
                "level": level,
                "filters": {"circle": circle, "division": division, "sub_division": sub_division},
                "total_inspections": 0,
                "total_assessment": 0.0,
                "items": [],
            }

        grouped: Dict[str, Dict[str, Any]] = {}
        total_inspections = 0
        for row in rows:
            key = row.geo_name or "Unknown"
            cat = row.cat or "Unknown"
            cnt = int(row.cnt or 0)
            amt = float(row.total_amt or 0.0)
            no_irreg = int(row.no_irreg or 0)
            total_inspections += cnt
            bucket = grouped.setdefault(key, {
                "name": key,
                "level": level,
                "inspection_count": 0,
                "total_assessment": 0.0,
                "no_irregularity_count": 0,
                "categories": {},
            })
            bucket["inspection_count"] += cnt
            bucket["total_assessment"] += amt
            bucket["no_irregularity_count"] += no_irreg
            bucket["categories"][cat] = bucket["categories"].get(cat, 0) + cnt

        items = []
        for name, b in grouped.items():
            cnt = b["inspection_count"]
            cat_share = [
                {"category": k, "count": v, "share_pct": round((v / cnt) * 100.0, 2)}
                for k, v in sorted(b["categories"].items(), key=lambda kv: kv[1], reverse=True)
            ]
            items.append({
                "name": name,
                "level": level,
                "inspection_count": cnt,
                "total_assessment": round(b["total_assessment"], 2),
                "avg_assessment": round(b["total_assessment"] / cnt, 2) if cnt else 0.0,
                "no_irregularity_count": b["no_irregularity_count"],
                "top_category": cat_share[0]["category"] if cat_share else None,
                "category_share": cat_share,
            })

        items.sort(key=lambda x: (x["total_assessment"], x["inspection_count"]), reverse=True)
        return {
            "level": level,
            "filters": {"circle": circle, "division": division, "sub_division": sub_division},
            "total_inspections": total_inspections,
            "total_assessment": round(sum(x["total_assessment"] for x in items), 2),
            "items": items,
        }
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Inspection Queue & Human Verification Gate
# ---------------------------------------------------------------------------

ALLOWED_STATUS_FLOW = {
    "Recommended": ["Supervisor Approved", "Dismissed"],
    "Supervisor Approved": ["Scheduled", "Dismissed"],
    "Scheduled": ["Findings", "Dismissed"],
    "Findings": ["Verified", "Dismissed"],
    "Verified": [],
    "Dismissed": [],
}


def list_cases(
    status: Optional[str] = None,
    risk: Optional[str] = None,
    section: Optional[str] = None,
    limit: int = 200,
    offset: int = 0,
) -> List[Dict[str, Any]]:
    db = SessionLocal()
    try:
        query = db.query(Case)
        if status and status != "All":
            query = query.filter(Case.status == status)
        if risk and risk != "All":
            query = query.filter(Case.risk_level == risk)
        if section and section != "All":
            query = query.filter(Case.section == section)

        results = query.order_by(Case.priority.desc(), Case.id.asc()).offset(offset).limit(limit).all()
        cases = []
        for rank, case in enumerate(results, start=1 + offset):
            masked_cid = mask_consumer_id(case.consumer_id)
            cases.append({
                "id": case.id,
                "case_id": f"INSP-{case.id:05d}",
                "consumer_id": masked_cid,
                "circle": case.circle,
                "division": case.division,
                "sub_division": case.sub_division,
                "section": case.section or "Unassigned",
                "status": case.status,
                "risk_level": case.risk_level,
                "cause": case.cause,
                "irregularity_category": case.irregularity_category or case.cause,
                "anomaly_score": case.anomaly_score,
                "confidence": case.confidence,
                "first_flagged_at": case.first_flagged_at.isoformat() if case.first_flagged_at else None,
                "last_updated": case.last_updated_at.strftime("%Y-%m-%d %H:%M") if case.last_updated_at else "Recent",
                "last_updated_at": case.last_updated_at.isoformat() if case.last_updated_at else None,
                "note": case.note or "",
                "evidence": case.evidence,
                "counter_evidence": case.counter_evidence,
                "recommended_action": case.recommended_action,
                "estimated_loss": case.estimated_loss or 0.0,
                "priority_rank": rank,
                "priority": case.priority,
                "verified_by": case.verified_by,
                "verified_at": case.verified_at.isoformat() if case.verified_at else None,
            })
        return cases
    finally:
        db.close()


def get_case_by_id(case_id: int) -> Optional[Dict[str, Any]]:
    db = SessionLocal()
    try:
        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            return None
        return {
            "id": case.id,
            "case_id": f"INSP-{case.id:05d}",
            "consumer_id": mask_consumer_id(case.consumer_id),
            "circle": case.circle,
            "division": case.division,
            "sub_division": case.sub_division,
            "section": case.section or "Unassigned",
            "status": case.status,
            "risk_level": case.risk_level,
            "cause": case.cause,
            "irregularity_category": case.irregularity_category or case.cause,
            "anomaly_score": case.anomaly_score,
            "confidence": case.confidence,
            "first_flagged_at": case.first_flagged_at.isoformat() if case.first_flagged_at else None,
            "last_updated_at": case.last_updated_at.isoformat() if case.last_updated_at else None,
            "note": case.note or "",
            "evidence": case.evidence,
            "counter_evidence": case.counter_evidence,
            "recommended_action": case.recommended_action,
            "estimated_loss": case.estimated_loss or 0.0,
            "priority": case.priority,
            "verified_by": case.verified_by,
            "verified_at": case.verified_at.isoformat() if case.verified_at else None,
        }
    finally:
        db.close()


def transition_case_status(
    case_id: int,
    new_status: str,
    role: str,
    note: Optional[str] = None,
) -> Dict[str, Any]:
    db = SessionLocal()
    try:
        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            return {"ok": False, "code": 404, "detail": "Inspection case not found"}

        allowed_next = ALLOWED_STATUS_FLOW.get(case.status, [])
        if new_status not in allowed_next:
            return {
                "ok": False,
                "code": 422,
                "detail": f"Invalid transition '{case.status}' -> '{new_status}'. Allowed next: {allowed_next}",
            }

        # Human Verification Gate: supervisor required for Supervisor Approved / Verified / Dismissed
        if new_status in ("Supervisor Approved", "Verified", "Dismissed") and role != "supervisor":
            return {
                "ok": False,
                "code": 403,
                "detail": f"Supervisor role required to transition to '{new_status}'.",
            }

        now = datetime.now(timezone.utc)
        old_status = case.status
        case.status = new_status
        case.last_updated_at = now
        if note:
            case.note = note
        if new_status in ("Supervisor Approved", "Verified"):
            case.verified_by = f"{role}_officer"
            case.verified_at = now

        db.add(CaseEvent(
            case_id=case.id,
            event_type=f"STATUS:{old_status}->{new_status}",
            actor_role=role,
            note=note,
            created_at=now,
        ))
        db.commit()
        return {"ok": True, "case": get_case_by_id(case_id)}
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Alerts & Data Quality
# ---------------------------------------------------------------------------

def list_alerts(since_id: int = 0, limit: int = 50) -> List[Dict[str, Any]]:
    db = SessionLocal()
    try:
        alerts = db.query(Alert).filter(Alert.id > since_id).order_by(Alert.id.desc()).limit(limit).all()
        return [{
            "id": a.id,
            "consumer_id": mask_consumer_id(a.consumer_id),
            "risk_level": a.risk_level,
            "cause": a.cause,
            "message": a.message,
            "is_read": a.is_read,
            "ts": a.created_at.isoformat() if a.created_at else None,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        } for a in alerts]
    finally:
        db.close()


def update_alert_read_status(alert_id: int, is_read: bool = True) -> bool:
    db = SessionLocal()
    try:
        alert = db.query(Alert).filter(Alert.id == alert_id).first()
        if alert:
            alert.is_read = is_read
            db.commit()
            return True
        return False
    finally:
        db.close()


def mark_all_alerts_read() -> int:
    db = SessionLocal()
    try:
        updated = db.query(Alert).filter(Alert.is_read == False).update({"is_read": True})
        db.commit()
        return updated
    finally:
        db.close()


def get_data_quality_summary() -> Dict[str, Any]:
    db = SessionLocal()
    try:
        total = db.query(DataQualityIssue).count()
        by_type = (
            db.query(DataQualityIssue.dataset, DataQualityIssue.issue_type, func.count(DataQualityIssue.id))
            .group_by(DataQualityIssue.dataset, DataQualityIssue.issue_type)
            .all()
        )
        recent = (
            db.query(DataQualityIssue)
            .order_by(DataQualityIssue.id.desc())
            .limit(50)
            .all()
        )
        return {
            "total_issues": total,
            "breakdown": [
                {"dataset": ds, "issue_type": it, "count": cnt}
                for ds, it, cnt in by_type
            ],
            "recent": [
                {
                    "id": r.id,
                    "dataset": r.dataset,
                    "row_index": r.row_index,
                    "record_key": r.record_key,
                    "issue_type": r.issue_type,
                    "column_name": r.column_name,
                    "details": r.details,
                }
                for r in recent
            ],
        }
    finally:
        db.close()
