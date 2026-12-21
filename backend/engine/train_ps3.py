"""
PS-3 Leakage-Free ML Training & Evaluation Pipeline.

Models trained:
  1-3. Feeder LightGBM Regressors (billed_energy, billed_amount, collected_amount)
       Features: input_energy, month_num, month_sin, month_cos, circle, division (NO IDs, NO target leakage)
       Split: 70/15/15 grouped by feeder_id
       Baselines: train-mean efficiency/ratio * input_energy
  4. Irregularity Category Classifier (conditional on inspection; class_weight='balanced')
       Features: circle, division, sub_division, section, month_num, quarter, day_of_week
       Split: 70/15/15 grouped by masked_consumer_id
       Reports: macro-F1, top-3 recall, per-class metrics, explicit low-support flags
  5. Assessment Amount Quantile Models (P10, P50, P90) on log1p(assessment_amount)
       Split: 70/15/15 grouped by masked_consumer_id

Outputs real eval_metrics.json + SHAP top-5 feature drivers + joblib model artifacts.
"""

import argparse
import json
import math
import os
import sys
from datetime import datetime, timezone
from typing import Dict, Any, List, Tuple

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
import shap
from sklearn.metrics import (
    mean_absolute_error,
    root_mean_squared_error,
    r2_score,
    f1_score,
    classification_report,
    top_k_accuracy_score,
)
from sklearn.preprocessing import OrdinalEncoder, LabelEncoder

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import MODEL_DIR
from app.db import SessionLocal
from app.models import FeederEnergyMonthly, EnforcementInspection
from engine.split_ps3 import make_group_splits


def _wape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    denom = float(np.sum(np.abs(y_true)))
    if denom <= 1e-9:
        return 0.0
    return float(np.sum(np.abs(y_true - y_pred)) / denom)


def _reg_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    return {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "rmse": round(float(root_mean_squared_error(y_true, y_pred)), 4),
        "r2": round(float(r2_score(y_true, y_pred)), 4) if len(y_true) > 1 else 0.0,
        "wape": round(_wape(y_true, y_pred), 4),
    }


def _extract_month_features(month_series: pd.Series) -> pd.DataFrame:
    def _parse_m(v):
        s = str(v)
        if "-" in s:
            try:
                return int(s.split("-")[1][:2])
            except Exception:
                return 1
        try:
            m = int(float(s))
            return max(1, min(12, m))
        except Exception:
            return 1

    m_num = month_series.apply(_parse_m).astype(int)
    return pd.DataFrame({
        "month_num": m_num,
        "month_sin": np.sin(2 * np.pi * m_num / 12.0),
        "month_cos": np.cos(2 * np.pi * m_num / 12.0),
    }, index=month_series.index)


def _shap_top5(model, X_sample: pd.DataFrame, feature_names: List[str]) -> List[Dict[str, Any]]:
    try:
        explainer = shap.TreeExplainer(model)
        vals = explainer.shap_values(X_sample)
        if isinstance(vals, list):
            mean_abs = np.mean([np.mean(np.abs(v), axis=0) for v in vals], axis=0)
        elif getattr(vals, "ndim", 2) == 3:
            mean_abs = np.mean(np.abs(vals), axis=(0, 2))
        else:
            mean_abs = np.mean(np.abs(vals), axis=0)
        pairs = sorted(zip(feature_names, mean_abs.tolist()), key=lambda x: x[1], reverse=True)[:5]
        return [{"feature": f, "mean_abs_shap": round(float(v), 6)} for f, v in pairs]
    except Exception:
        importances = getattr(model, "feature_importances_", np.zeros(len(feature_names)))
        pairs = sorted(zip(feature_names, importances.tolist()), key=lambda x: x[1], reverse=True)[:5]
        return [{"feature": f, "importance": round(float(v), 6)} for f, v in pairs]


def train_feeder_models(feeder_df: pd.DataFrame, model_dir: str) -> Dict[str, Any]:
    os.makedirs(model_dir, exist_ok=True)
    df = feeder_df.copy()
    df = df[df["input_energy"] >= 0].reset_index(drop=True)

    train_df, val_df, test_df = make_group_splits(df, "feeder_id", 0.70, 0.15, 0.15, random_state=42)

    cat_cols = ["circle", "division"]
    for cc in cat_cols:
        if cc not in train_df.columns:
            train_df[cc] = "Unknown"
    enc = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
    enc.fit(train_df[cat_cols].fillna("Unknown").astype(str))

    def _build_X(sub_df: pd.DataFrame) -> pd.DataFrame:
        m_df = _extract_month_features(sub_df["month"])
        c_vals = sub_df["circle"] if "circle" in sub_df.columns else pd.Series("Unknown", index=sub_df.index)
        d_vals = sub_df["division"] if "division" in sub_df.columns else pd.Series("Unknown", index=sub_df.index)
        cat_df = pd.DataFrame({"circle": c_vals, "division": d_vals}).fillna("Unknown").astype(str)
        cats = pd.DataFrame(
            enc.transform(cat_df),
            columns=cat_cols,
            index=sub_df.index,
        )
        return pd.concat([sub_df[["input_energy"]].astype(float), m_df, cats], axis=1)

    X_tr, X_va, X_te = _build_X(train_df), _build_X(val_df), _build_X(test_df)
    feature_names = list(X_tr.columns)

    results = {}
    artifacts = {"encoder": enc, "feature_names": feature_names, "models": {}}

    for target in ["billed_energy", "billed_amount", "collected_amount"]:
        y_tr = train_df[target].astype(float).values
        y_va = val_df[target].astype(float).values
        y_te = test_df[target].astype(float).values

        # Simple baseline: train-mean ratio * input_energy (strictly fit on train only)
        tr_in = np.maximum(train_df["input_energy"].astype(float).values, 1e-6)
        avg_ratio = float(np.sum(y_tr) / np.sum(tr_in))
        base_va = avg_ratio * val_df["input_energy"].astype(float).values
        base_te = avg_ratio * test_df["input_energy"].astype(float).values

        model = lgb.LGBMRegressor(
            n_estimators=200,
            learning_rate=0.05,
            num_leaves=31,
            random_state=42,
            verbose=-1,
        )
        model.fit(X_tr, y_tr)
        pred_va = np.maximum(model.predict(X_va), 0.0)
        pred_te = np.maximum(model.predict(X_te), 0.0)

        sample_X = X_va.iloc[: min(200, len(X_va))]
        shap_drivers = _shap_top5(model, sample_X, feature_names)

        artifacts["models"][target] = model
        results[target] = {
            "target": target,
            "features": feature_names,
            "split": {
                "group_col": "feeder_id",
                "train_rows": len(train_df),
                "val_rows": len(val_df),
                "test_rows": len(test_df),
                "train_feeders": int(train_df["feeder_id"].nunique()),
                "val_feeders": int(val_df["feeder_id"].nunique()),
                "test_feeders": int(test_df["feeder_id"].nunique()),
            },
            "val": _reg_metrics(y_va, pred_va),
            "test": _reg_metrics(y_te, pred_te),
            "baseline": {
                "name": f"train_mean_ratio ({avg_ratio:.4f}) * input_energy",
                "val": _reg_metrics(y_va, base_va),
                "test": _reg_metrics(y_te, base_te),
            },
            "shap_top5": shap_drivers,
        }

    joblib.dump(artifacts, os.path.join(model_dir, "ps3_feeder_models.pkl"))
    return results


def _build_inspection_features(df: pd.DataFrame, enc: OrdinalEncoder = None, fit: bool = False) -> Tuple[pd.DataFrame, OrdinalEncoder]:
    cat_cols = ["circle", "division", "sub_division", "section"]
    cats_raw = df[cat_cols].fillna("Unknown").astype(str)
    if fit:
        enc = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
        enc.fit(cats_raw)
    cats = pd.DataFrame(enc.transform(cats_raw), columns=cat_cols, index=df.index)

    dates = pd.to_datetime(df["inspection_date"], errors="coerce")
    m_num = dates.dt.month.fillna(1).astype(int)
    q_num = dates.dt.quarter.fillna(1).astype(int)
    dow = dates.dt.dayofweek.fillna(0).astype(int)

    X = pd.concat([
        cats,
        pd.DataFrame({"month_num": m_num, "quarter": q_num, "day_of_week": dow}, index=df.index),
    ], axis=1)
    return X, enc


def train_inspection_models(insp_df: pd.DataFrame, model_dir: str) -> Dict[str, Any]:
    os.makedirs(model_dir, exist_ok=True)
    df = insp_df.copy().reset_index(drop=True)

    train_df, val_df, test_df = make_group_splits(df, "masked_consumer_id", 0.70, 0.15, 0.15, random_state=42)
    X_tr, enc = _build_inspection_features(train_df, fit=True)
    X_va, _ = _build_inspection_features(val_df, enc=enc, fit=False)
    X_te, _ = _build_inspection_features(test_df, enc=enc, fit=False)
    feature_names = list(X_tr.columns)

    # 1. Irregularity Category Classifier (conditional on inspection)
    le = LabelEncoder()
    le.fit(df["irregularity_category"].fillna("Unknown").astype(str))
    y_tr_cls = le.transform(train_df["irregularity_category"].fillna("Unknown").astype(str))
    y_va_cls = le.transform(val_df["irregularity_category"].fillna("Unknown").astype(str))
    y_te_cls = le.transform(test_df["irregularity_category"].fillna("Unknown").astype(str))

    clf = lgb.LGBMClassifier(
        n_estimators=200,
        learning_rate=0.05,
        num_leaves=31,
        class_weight="balanced",
        random_state=42,
        verbose=-1,
    )
    clf.fit(X_tr, y_tr_cls)

    pred_va_cls = clf.predict(X_va)
    pred_te_cls = clf.predict(X_te)
    prob_va = clf.predict_proba(X_va)
    prob_te = clf.predict_proba(X_te)

    n_classes = len(le.classes_)
    k_top = min(3, n_classes)
    labels_all = list(range(n_classes))

    report_te = classification_report(
        y_te_cls, pred_te_cls, labels=labels_all, target_names=list(le.classes_),
        output_dict=True, zero_division=0
    )
    per_class = []
    for cls_name in le.classes_:
        m = report_te.get(cls_name, {})
        supp = int(m.get("support", 0))
        per_class.append({
            "category": cls_name,
            "precision": round(float(m.get("precision", 0.0)), 4),
            "recall": round(float(m.get("recall", 0.0)), 4),
            "f1": round(float(m.get("f1-score", 0.0)), 4),
            "support": supp,
            "low_support_flag": supp < 50,
        })

    clf_shap = _shap_top5(clf, X_va.iloc[: min(200, len(X_va))], feature_names)

    # 2. Assessment Amount Quantile Models (P10, P50, P90) on log1p(amount)
    y_tr_amt = np.log1p(np.maximum(train_df["assessment_amount"].astype(float).values, 0.0))
    y_va_raw = np.maximum(val_df["assessment_amount"].astype(float).values, 0.0)
    y_te_raw = np.maximum(test_df["assessment_amount"].astype(float).values, 0.0)

    q_models = {}
    q_preds_va = {}
    q_preds_te = {}
    for q_name, alpha in [("p10", 0.1), ("p50", 0.5), ("p90", 0.9)]:
        qm = lgb.LGBMRegressor(
            objective="quantile",
            alpha=alpha,
            n_estimators=200,
            learning_rate=0.05,
            num_leaves=31,
            random_state=42,
            verbose=-1,
        )
        qm.fit(X_tr, y_tr_amt)
        q_models[q_name] = qm
        q_preds_va[q_name] = np.maximum(np.expm1(qm.predict(X_va)), 0.0)
        q_preds_te[q_name] = np.maximum(np.expm1(qm.predict(X_te)), 0.0)

    # Baseline: train median assessment
    tr_median = float(np.median(np.maximum(train_df["assessment_amount"].astype(float).values, 0.0)))
    base_va = np.full(len(y_va_raw), tr_median)
    base_te = np.full(len(y_te_raw), tr_median)

    amt_shap = _shap_top5(q_models["p50"], X_va.iloc[: min(200, len(X_va))], feature_names)

    joblib.dump(
        {"encoder": enc, "label_encoder": le, "feature_names": feature_names, "classifier": clf, "quantile_models": q_models},
        os.path.join(model_dir, "ps3_inspection_models.pkl"),
    )

    return {
        "irregularity_classifier": {
            "framing": "Conditional on inspection occurring (NOT binary theft vs no-theft)",
            "features": feature_names,
            "split": {
                "group_col": "masked_consumer_id",
                "train_rows": len(train_df),
                "val_rows": len(val_df),
                "test_rows": len(test_df),
            },
            "val": {
                "macro_f1": round(float(f1_score(y_va_cls, pred_va_cls, average="macro", zero_division=0)), 4),
                "top3_recall": round(float(top_k_accuracy_score(y_va_cls, prob_va, k=k_top, labels=labels_all)), 4),
            },
            "test": {
                "macro_f1": round(float(f1_score(y_te_cls, pred_te_cls, average="macro", zero_division=0)), 4),
                "top3_recall": round(float(top_k_accuracy_score(y_te_cls, prob_te, k=k_top, labels=labels_all)), 4),
            },
            "per_class_test": per_class,
            "shap_top5": clf_shap,
        },
        "assessment_quantile_models": {
            "target": "log1p(assessment_amount)",
            "quantiles": ["p10", "p50", "p90"],
            "features": feature_names,
            "val_p50": _reg_metrics(y_va_raw, q_preds_va["p50"]),
            "test_p50": _reg_metrics(y_te_raw, q_preds_te["p50"]),
            "baseline": {
                "name": f"train_median ({tr_median:.2f})",
                "val": _reg_metrics(y_va_raw, base_va),
                "test": _reg_metrics(y_te_raw, base_te),
            },
            "shap_top5": amt_shap,
        },
    }


def run_training(feeder_csv: str = None, inspections_csv: str = None, model_dir: str = MODEL_DIR) -> Dict[str, Any]:
    db = SessionLocal()
    try:
        if feeder_csv:
            feeder_df = pd.read_csv(feeder_csv)
        else:
            rows = db.query(FeederEnergyMonthly).all()
            feeder_df = pd.DataFrame([{
                "feeder_id": r.feeder_id,
                "circle": r.circle,
                "division": r.division,
                "month": r.month,
                "input_energy": r.input_energy,
                "billed_energy": r.billed_energy,
                "billed_amount": r.billed_amount,
                "collected_amount": r.collected_amount,
            } for r in rows])

        if inspections_csv:
            insp_df = pd.read_csv(inspections_csv)
        else:
            rows = db.query(EnforcementInspection).all()
            insp_df = pd.DataFrame([{
                "masked_consumer_id": r.masked_consumer_id,
                "inspection_date": r.inspection_date,
                "circle": r.circle,
                "division": r.division,
                "sub_division": r.sub_division,
                "section": r.section,
                "irregularity_category": r.irregularity_category,
                "assessment_amount": r.assessment_amount,
            } for r in rows])
    finally:
        db.close()

    has_models = len(feeder_df) > 0 or len(insp_df) > 0
    eval_out: Dict[str, Any] = {
        "status": "ready" if has_models else "in progress",
        "message": (
            "Models trained on PS-3 datasets."
            if has_models
            else "No ingested PS-3 data found in SQLite. Ingest feeder_energy_monthly and enforcement_inspections CSVs first."
        ),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "methodology": "70/15/15 GroupShuffleSplit (feeder_id for feeder models, masked_consumer_id for inspection models); no test leakage.",
        "feeder_models": {},
        "inspection_models": {},
    }

    if len(feeder_df) > 0:
        eval_out["feeder_models"] = train_feeder_models(feeder_df, model_dir)
    if len(insp_df) > 0:
        eval_out["inspection_models"] = train_inspection_models(insp_df, model_dir)

    metrics_path = os.path.join(model_dir, "eval_metrics.json")
    os.makedirs(model_dir, exist_ok=True)
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(eval_out, f, indent=2)
    return eval_out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train PS-3 LightGBM models and write eval_metrics.json")
    parser.add_argument("--feeders", type=str, default=None)
    parser.add_argument("--inspections", type=str, default=None)
    args = parser.parse_args()
    out = run_training(args.feeders, args.inspections)
    print(json.dumps(out, indent=2))
