import json
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Query

from ..config import MODEL_DIR
from ..db import get_atc_overview, get_data_quality_summary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def load_real_evaluation() -> dict:
    metrics_path = Path(MODEL_DIR) / "eval_metrics.json"
    if metrics_path.exists():
        try:
            with open(metrics_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as exc:
            return {
                "status": "error",
                "message": f"Failed to read eval_metrics.json: {exc}",
                "feeder_models": {},
                "inspection_models": {},
            }
    return {
        "status": "in progress",
        "message": "Models not trained on PS-3 CSV datasets yet. Ingest CSVs and run engine/train_ps3.py to generate real eval_metrics.json.",
        "feeder_models": {},
        "inspection_models": {},
    }


@router.get("/summary")
def dashboard_summary(
    month: Optional[str] = Query(None),
    circle: Optional[str] = Query(None),
):
    return get_atc_overview(month=month, circle=circle)


@router.get("/data-quality")
def dashboard_data_quality():
    return get_data_quality_summary()


@router.get("/evaluation")
def dashboard_evaluation():
    return load_real_evaluation()
