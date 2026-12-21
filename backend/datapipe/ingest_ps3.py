"""
PS-3 Dual-Dataset CSV Ingestion & Data Quality Auditing Pipeline.
Loads feeder_energy_monthly and enforcement_inspections into SQLite without
fabricating any join between them. Flags nulls, negatives, and duplicates into
data_quality_issues instead of silently dropping records.
"""

import argparse
import os
import sys
from typing import Dict, List, Optional, Tuple
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db import SessionLocal, init_db
from app.models import FeederEnergyMonthly, EnforcementInspection, DataQualityIssue, Case
from app.services.atc_audit import compute_atc_metrics
from app.services.security import mask_consumer_id


FEEDER_COL_ALIASES = {
    "feeder_id": ["feeder_id", "feeder_mask_id", "feederid", "feeder_code", "fdr_id"],
    "feeder_name": ["feeder_name", "feedername", "fdr_name"],
    "circle": ["circle", "circle_name"],
    "division": ["division", "division_name"],
    "month": ["month", "billing_month", "year_month", "period"],
    "input_energy": ["input_energy", "input_energy_kwh", "energy_input", "input_kwh", "energy_in"],
    "billed_energy": ["billed_energy", "billed_energy_kwh", "energy_billed", "billed_kwh"],
    "billed_amount": ["billed_amount", "amount_billed_inr", "billed_amount_inr", "billed_amt", "demand_amount"],
    "collected_amount": ["collected_amount", "amount_collected_inr", "collected_amount_inr", "collected_amt", "collection_amount"],
}

INSPECTION_COL_ALIASES = {
    "masked_consumer_id": ["masked_consumer_id", "consumer_id", "masked_id", "consumer_no"],
    "inspection_date": ["inspection_date", "date", "insp_date"],
    "circle": ["circle", "circle_name"],
    "division": ["division", "division_name"],
    "sub_division": ["sub_division", "subdivision", "sub_div"],
    "section": ["section", "section_name"],
    "irregularity_category": ["irregularity_category", "irregularity_found", "irregularity", "category", "irregularity_type", "offence_type"],
    "assessment_amount": ["assessment_amount", "amount", "assessment_amount_inr", "assessment_amt", "assessed_amount"],
}


def _resolve_columns(df: pd.DataFrame, alias_map: Dict[str, List[str]]) -> pd.DataFrame:
    lower_to_orig = {str(c).strip().lower().replace(" ", "_"): c for c in df.columns}
    rename_map = {}
    for canonical, aliases in alias_map.items():
        for alias in aliases:
            if alias in lower_to_orig:
                rename_map[lower_to_orig[alias]] = canonical
                break
    return df.rename(columns=rename_map)


def _read_table(path: str) -> pd.DataFrame:
    if str(path).lower().endswith(".parquet"):
        return pd.read_parquet(path)
    return pd.read_csv(path)


def ingest_feeder_csv(csv_path: str, clear_existing: bool = False) -> Dict[str, int]:
    init_db()
    df = _read_table(csv_path)
    df = _resolve_columns(df, FEEDER_COL_ALIASES)

    required = ["feeder_id", "month", "input_energy", "billed_energy", "billed_amount", "collected_amount"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Feeder CSV missing required columns: {missing}. Found: {list(df.columns)}")

    db = SessionLocal()
    issues: List[DataQualityIssue] = []
    rows_to_insert: List[FeederEnergyMonthly] = []
    seen_keys = set()

    try:
        if clear_existing:
            db.query(FeederEnergyMonthly).delete()
            db.query(DataQualityIssue).filter(DataQualityIssue.dataset == "feeder_energy_monthly").delete()
            db.commit()

        for idx, row in df.iterrows():
            f_id = str(row.get("feeder_id", "")).strip()
            raw_month = row.get("month", "")
            month = str(raw_month)[:7] if pd.notna(raw_month) else ""
            key = f"{f_id}|{month}"
            row_flags = []

            if key in seen_keys:
                row_flags.append("duplicate")
                issues.append(DataQualityIssue(
                    dataset="feeder_energy_monthly",
                    row_index=int(idx),
                    record_key=key,
                    issue_type="duplicate",
                    column_name="feeder_id,month",
                    details=f"Duplicate feeder-month key {key}",
                ))
            seen_keys.add(key)

            num_vals = {}
            for col in ["input_energy", "billed_energy", "billed_amount", "collected_amount"]:
                val = pd.to_numeric(row.get(col), errors="coerce")
                if pd.isna(val):
                    row_flags.append(f"null:{col}")
                    issues.append(DataQualityIssue(
                        dataset="feeder_energy_monthly",
                        row_index=int(idx),
                        record_key=key,
                        issue_type="null",
                        column_name=col,
                        details=f"Null or non-numeric value in {col}",
                    ))
                    val = 0.0
                elif float(val) < 0:
                    row_flags.append(f"negative:{col}")
                    issues.append(DataQualityIssue(
                        dataset="feeder_energy_monthly",
                        row_index=int(idx),
                        record_key=key,
                        issue_type="negative",
                        column_name=col,
                        details=f"Negative value {val} in {col}",
                    ))
                num_vals[col] = float(val)

            atc = compute_atc_metrics(
                num_vals["input_energy"],
                num_vals["billed_energy"],
                num_vals["billed_amount"],
                num_vals["collected_amount"],
            )

            rows_to_insert.append(FeederEnergyMonthly(
                feeder_id=f_id or f"UNKNOWN_{idx}",
                feeder_name=str(row.get("feeder_name", f_id)).strip() if pd.notna(row.get("feeder_name")) else f_id,
                circle=str(row.get("circle", "Unknown")).strip() if pd.notna(row.get("circle")) else "Unknown",
                division=str(row.get("division", "Unknown")).strip() if pd.notna(row.get("division")) else "Unknown",
                month=month or "Unknown",
                input_energy=num_vals["input_energy"],
                billed_energy=num_vals["billed_energy"],
                billed_amount=num_vals["billed_amount"],
                collected_amount=num_vals["collected_amount"],
                billing_efficiency=atc["billing_efficiency"],
                collection_efficiency=atc["collection_efficiency"],
                atc_loss_pct=atc["atc_loss_pct"],
                expected_rupee_loss=atc["expected_rupee_loss"],
                data_quality_flag=",".join(row_flags) if row_flags else None,
            ))

        db.bulk_save_objects(rows_to_insert)
        if issues:
            db.bulk_save_objects(issues)
        db.commit()
        return {"rows_loaded": len(rows_to_insert), "issues_flagged": len(issues)}
    finally:
        db.close()


def ingest_inspections_csv(csv_path: str, clear_existing: bool = False) -> Dict[str, int]:
    init_db()
    df = _read_table(csv_path)
    df = _resolve_columns(df, INSPECTION_COL_ALIASES)

    required = ["masked_consumer_id", "inspection_date", "circle", "division", "sub_division", "section", "irregularity_category", "assessment_amount"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Inspections CSV missing required columns: {missing}. Found: {list(df.columns)}")

    db = SessionLocal()
    issues: List[DataQualityIssue] = []
    rows_to_insert: List[EnforcementInspection] = []
    seen_keys = set()

    try:
        if clear_existing:
            db.query(EnforcementInspection).delete()
            db.query(DataQualityIssue).filter(DataQualityIssue.dataset == "enforcement_inspections").delete()
            db.commit()

        for idx, row in df.iterrows():
            raw_cid = row.get("masked_consumer_id")
            if pd.isna(raw_cid) or not str(raw_cid).strip():
                issues.append(DataQualityIssue(
                    dataset="enforcement_inspections",
                    row_index=int(idx),
                    record_key=f"ROW_{idx}",
                    issue_type="null",
                    column_name="masked_consumer_id",
                    details="Missing masked_consumer_id",
                ))
                cid = f"MASKED_{idx}"
            else:
                cid = mask_consumer_id(str(raw_cid).strip())

            insp_date = str(row.get("inspection_date", "")).strip() if pd.notna(row.get("inspection_date")) else ""
            cat = str(row.get("irregularity_category", "Unknown")).strip() if pd.notna(row.get("irregularity_category")) else "Unknown"
            key = f"{cid}|{insp_date}|{cat}"

            row_flags = []
            if key in seen_keys:
                row_flags.append("duplicate")
                issues.append(DataQualityIssue(
                    dataset="enforcement_inspections",
                    row_index=int(idx),
                    record_key=key,
                    issue_type="duplicate",
                    column_name="masked_consumer_id,inspection_date,irregularity_category",
                    details=f"Duplicate inspection key {key}",
                ))
            seen_keys.add(key)

            amt = pd.to_numeric(row.get("assessment_amount"), errors="coerce")
            if pd.isna(amt):
                row_flags.append("null:assessment_amount")
                issues.append(DataQualityIssue(
                    dataset="enforcement_inspections",
                    row_index=int(idx),
                    record_key=key,
                    issue_type="null",
                    column_name="assessment_amount",
                    details="Null or non-numeric assessment_amount",
                ))
                amt_val = 0.0
            elif float(amt) < 0:
                row_flags.append("negative:assessment_amount")
                issues.append(DataQualityIssue(
                    dataset="enforcement_inspections",
                    row_index=int(idx),
                    record_key=key,
                    issue_type="negative",
                    column_name="assessment_amount",
                    details=f"Negative assessment_amount {amt}",
                ))
                amt_val = float(amt)
            else:
                amt_val = float(amt)

            is_no_irreg = cat.lower() in {"no irregularity", "none", "normal", "no_irregularity", "nil", "noirr"}
            month_str = insp_date[:7] if len(insp_date) >= 7 else "Unknown"

            rows_to_insert.append(EnforcementInspection(
                masked_consumer_id=cid,
                inspection_date=insp_date or "Unknown",
                month=month_str,
                circle=str(row.get("circle", "Unknown")).strip() if pd.notna(row.get("circle")) else "Unknown",
                division=str(row.get("division", "Unknown")).strip() if pd.notna(row.get("division")) else "Unknown",
                sub_division=str(row.get("sub_division", "Unknown")).strip() if pd.notna(row.get("sub_division")) else "Unknown",
                section=str(row.get("section", "Unknown")).strip() if pd.notna(row.get("section")) else "Unknown",
                irregularity_category=cat,
                assessment_amount=amt_val,
                is_no_irregularity=is_no_irreg,
                data_quality_flag=",".join(row_flags) if row_flags else None,
            ))

        db.bulk_save_objects(rows_to_insert)
        if issues:
            db.bulk_save_objects(issues)

        # Populate initial Recommended inspection queue (top 150 by assessment_amount)
        if clear_existing:
            db.query(Case).delete()
            top_rows = sorted(rows_to_insert, key=lambda x: x.assessment_amount, reverse=True)[:150]
            case_objs = [
                Case(
                    consumer_id=r.masked_consumer_id,
                    circle=r.circle,
                    division=r.division,
                    sub_division=r.sub_division,
                    section=r.section,
                    status="Recommended",
                    risk_level="High" if r.assessment_amount >= 25000 else ("Medium" if r.assessment_amount >= 5000 else "Low"),
                    cause=r.irregularity_category,
                    irregularity_category=r.irregularity_category,
                    anomaly_score=round(min(r.assessment_amount / 50000.0, 1.0), 3),
                    confidence=0.85,
                    estimated_loss=r.assessment_amount,
                    priority=r.assessment_amount,
                    recommended_action=f"Verify {r.irregularity_category} in section {r.section} before enforcement.",
                )
                for r in top_rows
            ]
            db.bulk_save_objects(case_objs)

        db.commit()
        return {"rows_loaded": len(rows_to_insert), "issues_flagged": len(issues)}
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest PS-3 CSV datasets into SQLite")
    parser.add_argument("--feeders", type=str, help="Path to feeder_energy_monthly CSV")
    parser.add_argument("--inspections", type=str, help="Path to enforcement_inspections CSV")
    parser.add_argument("--clear", action="store_true", help="Clear existing records before loading")
    args = parser.parse_args()

    if args.feeders:
        print("Feeder ingestion:", ingest_feeder_csv(args.feeders, clear_existing=args.clear))
    if args.inspections:
        print("Inspections ingestion:", ingest_inspections_csv(args.inspections, clear_existing=args.clear))
    if not args.feeders and not args.inspections:
        print("Provide --feeders and/or --inspections CSV paths.")
