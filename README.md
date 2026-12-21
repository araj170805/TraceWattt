# TraceWatt — PS-3: AT&C Loss Reduction & Power Theft Detection
**Odisha Energy Innovation Hackathon 2027 — Problem Statement 3 (PS-3)**

TraceWatt is an honest, leakage-free **AT&C Loss Analytics, Feeder Energy Audit, and Enforcement Inspection Intelligence** platform built with FastAPI, SQLite, LightGBM, SHAP, and React/Vite.

---

## 1. Core AT&C Loss Formulas
Implemented in [`backend/app/services/atc_audit.py`](backend/app/services/atc_audit.py):

- **Billing Efficiency (BE):**
  $$\text{Billing Efficiency} = \frac{\text{Billed Energy}}{\text{Input Energy}}$$
- **Collection Efficiency (CE)** (capped at 100%):
  $$\text{Collection Efficiency} = \min\left(\frac{\text{Collected Amount}}{\text{Billed Amount}}, 1.0\right)$$
- **AT&C Loss (%):**
  $$\text{AT\&C Loss (\%)} = \left(1 - (\text{BE} \times \text{CE})\right) \times 100$$

Zero `input_energy` or `billed_amount` values are handled safely without division-by-zero errors.

---

## 2. Dataset Architecture & Limitations
PS-3 operates on **two disconnected datasets** (no synthetic foreign key is fabricated between them):

1. **`feeder_energy_monthly`** (~1,300 feeders): monthly `input_energy`, `billed_energy`, `billed_amount`, `collected_amount`, `circle`, `division`, `month`.
2. **`enforcement_inspections`** (~68,145 records): `masked_consumer_id`, `inspection_date`, `circle`, `division`, `sub_division`, `section`, `irregularity_category`, `assessment_amount`.

### Critical Dataset Limitations
- **Extreme Class Imbalance (~68,125 vs ~20):** The inspection dataset contains ~68,125 irregularity records against only ~20 non-irregularity records (post-selection enforcement data). Therefore, TraceWatt **does NOT claim binary theft vs. no-theft classification**. Instead, it models **irregularity category conditional on inspection occurring** and **assessment amount**, explicitly flagging low-support classes (`support < 50`).
- **Data Quality Logging:** Nulls, negatives, and duplicate keys are logged in `data_quality_issues` during ingestion (`backend/datapipe/ingest_ps3.py`) rather than silently dropped.
- **No Consumer Billing Time-Series:** Individual consumer billing curves are not present in PS-3.

---

## 3. Leakage-Free ML Pipeline (70/15/15 Group Splits)
Implemented in [`backend/engine/split_ps3.py`](backend/engine/split_ps3.py) and [`backend/engine/train_ps3.py`](backend/engine/train_ps3.py):

- **Group Splits (Zero Overlap):**
  - Feeder models use `GroupShuffleSplit` (70% train / 15% val / 15% test) grouped by `feeder_id`.
  - Inspection models use `GroupShuffleSplit` (70% train / 15% val / 15% test) grouped by `masked_consumer_id`.
  - No IDs or target variables are used as features; encoders/baselines are fit strictly on train; final models are never refit on test data.
- **Feeder Models (3 LightGBM Regressors):**
  - Targets: `billed_energy`, `billed_amount`, `collected_amount`
  - Features: `input_energy`, `month_num`, `month_sin`, `month_cos`, `circle`, `division`
  - Compared against train-mean efficiency baselines using **MAE, RMSE, R², and WAPE** on val and test.
- **Irregularity Category Classifier:**
  - Class-weighted LightGBM multiclass classifier reporting **macro-F1, top-3 recall, and per-class metrics** with low-support flags.
- **Assessment Amount Quantile Models:**
  - Trained on `log1p(assessment_amount)` with **P10 / P50 / P90** LightGBM quantile regressors.
- **Explainability:** Top-5 SHAP feature drivers (`shap.TreeExplainer`) computed for every model.
- **Honest Evaluation Status:** `/models/evaluation` reads `backend/engine/models/eval_metrics.json` directly and returns `"status": "in progress"` until `train_ps3.py` is run on the ingested PS-3 CSVs. Zero hardcoded fallback metrics exist.

---

## 4. Operational Governance & Security
- **Two-Role Check (`X-Role`):** `inspector` vs `supervisor`.
- **Human Verification Gate:** Inspection queue enforces `Recommended → Supervisor Approved → Scheduled → Findings → Verified / Dismissed`. Only `supervisor` can approve, verify, or dismiss. No automatic consumer penalties.
- **Consumer ID Masking:** Consumer IDs are masked in all API responses, UI tables, and CSV exports (`/export/feeders.csv`, `/export/inspections.csv`).

---

## 5. Running Tests & Verification
```powershell
# Run the 4 essential PS-3 unit tests (3 AT&C + 1 group-split leakage check)
pytest backend/tests/test_ps3_core.py -v

# Ingest PS-3 CSV datasets (when CSVs are placed in backend/data/)
python backend/datapipe/ingest_ps3.py --feeders backend/data/feeder_energy_monthly.csv --inspections backend/data/enforcement_inspections.csv --clear

# Train models and generate real eval_metrics.json
python backend/engine/train_ps3.py

# Start backend API
uvicorn app.main:app --app-dir backend --reload --port 8000

# Build frontend
cd dashboard && npm run build
```
