"""
PS-3 Inference Functions (predict_feeder_metrics, predict_irregularity, predict_assessment).
Returns honest 'in progress' status if trained PS-3 model artifacts are not present yet.
"""

import json
import os
from typing import Dict, Any, List
import joblib
import numpy as np
import pandas as pd
import shap

from app.config import MODEL_DIR
from app.services.atc_audit import compute_atc_metrics


def _load_artifact(filename: str):
    path = os.path.join(MODEL_DIR, filename)
    if not os.path.exists(path):
        return None
    return joblib.load(path)


def _row_shap_top5(model, X_row: pd.DataFrame, feature_names: List[str]) -> List[Dict[str, Any]]:
    try:
        explainer = shap.TreeExplainer(model)
        vals = explainer.shap_values(X_row)
        if isinstance(vals, list):
            arr = vals[0][0]
        elif getattr(vals, "ndim", 2) == 3:
            arr = vals[0, :, 0]
        else:
            arr = vals[0]
        pairs = sorted(zip(feature_names, arr.tolist()), key=lambda x: abs(x[1]), reverse=True)[:5]
        return [{"feature": f, "shap_value": round(float(v), 4)} for f, v in pairs]
    except Exception:
        return []


def predict_feeder_metrics(input_energy: float, month: str, circle: str = "Unknown", division: str = "Unknown") -> Dict[str, Any]:
    art = _load_artifact("ps3_feeder_models.pkl")
    if art is None:
        return {
            "status": "in progress",
            "message": "Feeder ML models not trained yet. Ingest feeder_energy_monthly CSV and run engine/train_ps3.py.",
        }

    enc = art["encoder"]
    feature_names = art["feature_names"]
    m_num = 1
    if "-" in str(month):
        try:
            m_num = int(str(month).split("-")[1][:2])
        except Exception:
            m_num = 1
    cats = enc.transform([[circle or "Unknown", division or "Unknown"]])
    X = pd.DataFrame([{
        "input_energy": float(input_energy),
        "month_num": m_num,
        "month_sin": float(np.sin(2 * np.pi * m_num / 12.0)),
        "month_cos": float(np.cos(2 * np.pi * m_num / 12.0)),
        "circle": float(cats[0][0]),
        "division": float(cats[0][1]),
    }])[feature_names]

    preds = {}
    drivers = {}
    for target, model in art["models"].items():
        preds[target] = round(max(float(model.predict(X)[0]), 0.0), 2)
        drivers[target] = _row_shap_top5(model, X, feature_names)

    atc = compute_atc_metrics(
        input_energy=input_energy,
        billed_energy=preds.get("billed_energy", 0.0),
        billed_amount=preds.get("billed_amount", 0.0),
        collected_amount=preds.get("collected_amount", 0.0),
    )

    return {
        "status": "ready",
        "predictions": {**preds, **atc},
        "shap_top5": drivers,
    }


def predict_irregularity(
    circle: str = "Unknown",
    division: str = "Unknown",
    sub_division: str = "Unknown",
    section: str = "Unknown",
    inspection_date: str = None,
) -> Dict[str, Any]:
    art = _load_artifact("ps3_inspection_models.pkl")
    if art is None:
        return {
            "status": "in progress",
            "message": "Irregularity ML model not trained yet. Ingest enforcement_inspections CSV and run engine/train_ps3.py.",
        }

    enc = art["encoder"]
    le = art["label_encoder"]
    clf = art["classifier"]
    feature_names = art["feature_names"]

    cats = enc.transform([[circle or "Unknown", division or "Unknown", sub_division or "Unknown", section or "Unknown"]])
    dt = pd.to_datetime(inspection_date, errors="coerce") if inspection_date else pd.NaT
    m_num = int(dt.month) if pd.notna(dt) else 1
    q_num = int(dt.quarter) if pd.notna(dt) else 1
    dow = int(dt.dayofweek) if pd.notna(dt) else 0

    X = pd.DataFrame([{
        "circle": float(cats[0][0]),
        "division": float(cats[0][1]),
        "sub_division": float(cats[0][2]),
        "section": float(cats[0][3]),
        "month_num": m_num,
        "quarter": q_num,
        "day_of_week": dow,
    }])[feature_names]

    probs = clf.predict_proba(X)[0]
    ranked = sorted(zip(le.classes_, probs.tolist()), key=lambda x: x[1], reverse=True)
    top_cat, top_prob = ranked[0]

    return {
        "status": "ready",
        "framing_note": "Predicted irregularity category conditional on inspection occurring (not binary theft/no-theft).",
        "predicted_category": str(top_cat),
        "confidence": round(float(top_prob), 4),
        "top_categories": [{"category": str(c), "probability": round(float(p), 4)} for c, p in ranked[:5]],
        "shap_top5": _row_shap_top5(clf, X, feature_names),
    }


def predict_assessment(
    circle: str = "Unknown",
    division: str = "Unknown",
    sub_division: str = "Unknown",
    section: str = "Unknown",
    inspection_date: str = None,
) -> Dict[str, Any]:
    art = _load_artifact("ps3_inspection_models.pkl")
    if art is None:
        return {
            "status": "in progress",
            "message": "Assessment ML model not trained yet. Ingest enforcement_inspections CSV and run engine/train_ps3.py.",
        }

    enc = art["encoder"]
    q_models = art["quantile_models"]
    feature_names = art["feature_names"]

    cats = enc.transform([[circle or "Unknown", division or "Unknown", sub_division or "Unknown", section or "Unknown"]])
    dt = pd.to_datetime(inspection_date, errors="coerce") if inspection_date else pd.NaT
    m_num = int(dt.month) if pd.notna(dt) else 1
    q_num = int(dt.quarter) if pd.notna(dt) else 1
    dow = int(dt.dayofweek) if pd.notna(dt) else 0

    X = pd.DataFrame([{
        "circle": float(cats[0][0]),
        "division": float(cats[0][1]),
        "sub_division": float(cats[0][2]),
        "section": float(cats[0][3]),
        "month_num": m_num,
        "quarter": q_num,
        "day_of_week": dow,
    }])[feature_names]

    p10 = round(max(float(np.expm1(q_models["p10"].predict(X)[0])), 0.0), 2)
    p50 = round(max(float(np.expm1(q_models["p50"].predict(X)[0])), 0.0), 2)
    p90 = round(max(float(np.expm1(q_models["p90"].predict(X)[0])), 0.0), 2)

    return {
        "status": "ready",
        "assessment_p10_inr": p10,
        "assessment_p50_inr": p50,
        "assessment_p90_inr": p90,
        "shap_top5": _row_shap_top5(q_models["p50"], X, feature_names),
    }
