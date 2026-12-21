from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query

from ..db import list_cases, get_case_by_id, transition_case_status, ALLOWED_STATUS_FLOW
from ..schemas import CaseOut, CaseStatusUpdate
from ..services.security import get_current_role

router = APIRouter(prefix="/cases", tags=["inspections"])


@router.get("", response_model=List[CaseOut])
def get_inspection_queue(
    status: Optional[str] = Query(None),
    risk: Optional[str] = Query(None),
    section: Optional[str] = Query(None),
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    return list_cases(status=status, risk=risk, section=section, limit=limit, offset=offset)


@router.get("/grouped-by-section")
def get_inspections_grouped_by_section(
    status: Optional[str] = Query(None),
    limit: int = Query(500, ge=1, le=2000),
):
    items = list_cases(status=status, limit=limit)
    groups: Dict[str, Dict[str, Any]] = {}
    for item in items:
        sec = item.get("section") or "Unassigned"
        grp = groups.setdefault(sec, {
            "section": sec,
            "circle": item.get("circle"),
            "division": item.get("division"),
            "sub_division": item.get("sub_division"),
            "count": 0,
            "total_estimated_loss": 0.0,
            "items": [],
        })
        grp["count"] += 1
        grp["total_estimated_loss"] = round(grp["total_estimated_loss"] + float(item.get("estimated_loss") or 0.0), 2)
        grp["items"].append(item)
    return sorted(groups.values(), key=lambda g: g["total_estimated_loss"], reverse=True)


@router.get("/{case_id}", response_model=CaseOut)
def get_single_case(case_id: int):
    case = get_case_by_id(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Inspection case not found")
    return case


@router.patch("/{case_id}/status", response_model=CaseOut)
def update_case_status_route(
    case_id: int,
    payload: CaseStatusUpdate,
    role: str = Depends(get_current_role),
):
    all_statuses = set(ALLOWED_STATUS_FLOW.keys())
    if payload.status not in all_statuses:
        raise HTTPException(status_code=422, detail=f"Invalid status. Allowed: {sorted(all_statuses)}")

    res = transition_case_status(case_id=case_id, new_status=payload.status, role=role, note=payload.note)
    if not res["ok"]:
        raise HTTPException(status_code=res["code"], detail=res["detail"])
    return res["case"]
