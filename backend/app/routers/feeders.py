from typing import List, Optional
from fastapi import APIRouter, Query

from ..db import get_atc_overview, list_feeder_audit, get_feeder_monthly_series, get_feeder_ranking
from ..schemas import FeederAuditRow

router = APIRouter(prefix="/feeders", tags=["feeders"])


@router.get("", response_model=List[FeederAuditRow])
def get_feeders_audit(
    month: Optional[str] = Query(None, description="Filter by billing month (YYYY-MM)"),
    circle: Optional[str] = Query(None, description="Filter by Circle"),
    loss_band: Optional[str] = Query(None, description="Filter by AT&C loss band"),
    limit: int = Query(200, ge=1, le=2000),
    offset: int = Query(0, ge=0),
):
    return list_feeder_audit(month=month, circle=circle, loss_band=loss_band, limit=limit, offset=offset)


@router.get("/overview")
def feeders_overview(
    month: Optional[str] = Query(None),
    circle: Optional[str] = Query(None),
):
    return get_atc_overview(month=month, circle=circle)


@router.get("/ranking")
def feeders_ranking(
    month: Optional[str] = Query(None),
    circle: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=1500),
):
    return get_feeder_ranking(month=month, circle=circle, limit=limit)


@router.get("/{feeder_id}/monthly")
def feeder_monthly_chart(feeder_id: str):
    return get_feeder_monthly_series(feeder_id)
