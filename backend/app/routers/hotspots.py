from typing import Optional
from fastapi import APIRouter, Query

from ..db import get_hotspots_drilldown

router = APIRouter(prefix="/hotspots", tags=["hotspots"])


@router.get("")
def hotspots_drilldown(
    circle: Optional[str] = Query(None, description="Filter by Circle to drill into Divisions"),
    division: Optional[str] = Query(None, description="Filter by Division to drill into Sub-divisions"),
    sub_division: Optional[str] = Query(None, description="Filter by Sub-division to drill into Sections"),
):
    return get_hotspots_drilldown(circle=circle, division=division, sub_division=sub_division)
