import csv
import io
from typing import List, Optional
from fastapi import APIRouter, Query, Response

from ..db import list_feeder_audit, list_cases
from ..schemas import CaseOut
from ..services.security import mask_consumer_id

router = APIRouter(prefix="/export", tags=["export"])


@router.get("/feeders.csv")
def export_feeders_csv(
    month: Optional[str] = Query(None),
    circle: Optional[str] = Query(None),
    loss_band: Optional[str] = Query(None),
):
    rows = list_feeder_audit(month=month, circle=circle, loss_band=loss_band, limit=5000)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "feeder_id", "feeder_name", "circle", "division", "month",
        "input_energy", "billed_energy", "billed_amount", "collected_amount",
        "billing_efficiency", "collection_efficiency", "atc_loss_pct",
        "expected_rupee_loss", "loss_band", "data_quality_flag",
    ])
    for r in rows:
        writer.writerow([
            r["feeder_id"], r["feeder_name"], r["circle"], r["division"], r["month"],
            r["input_energy"], r["billed_energy"], r["billed_amount"], r["collected_amount"],
            r["billing_efficiency"], r["collection_efficiency"], r["atc_loss_pct"],
            r["expected_rupee_loss"], r["loss_band"], r["data_quality_flag"] or "",
        ])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="ps3_feeder_audit.csv"'},
    )


@router.get("/inspections.csv")
def export_inspections_csv(
    status: Optional[str] = Query(None),
    section: Optional[str] = Query(None),
):
    rows = list_cases(status=status, section=section, limit=5000)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "case_id", "masked_consumer_id", "circle", "division", "sub_division", "section",
        "status", "risk_level", "irregularity_category", "confidence", "estimated_loss",
        "verified_by", "verified_at",
    ])
    for r in rows:
        writer.writerow([
            r["case_id"],
            mask_consumer_id(r["consumer_id"]),
            r["circle"] or "",
            r["division"] or "",
            r["sub_division"] or "",
            r["section"] or "",
            r["status"],
            r["risk_level"],
            r["irregularity_category"] or "",
            r["confidence"],
            r["estimated_loss"],
            r["verified_by"] or "",
            r["verified_at"] or "",
        ])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="ps3_inspections_queue.csv"'},
    )


@router.get("/cases", response_model=List[CaseOut])
def export_cases_route():
    return list_cases(limit=5000)
