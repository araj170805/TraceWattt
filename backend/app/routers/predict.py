from fastapi import APIRouter

from ..schemas import FeederPredictRequest, IrregularityPredictRequest, AssessmentPredictRequest
from .dashboard import load_real_evaluation

try:
    from engine.predict_ps3 import predict_feeder_metrics, predict_irregularity, predict_assessment
except ModuleNotFoundError:
    from backend.engine.predict_ps3 import predict_feeder_metrics, predict_irregularity, predict_assessment

router = APIRouter(tags=["ml"])


@router.post("/predict/feeder")
def predict_feeder_route(payload: FeederPredictRequest):
    return predict_feeder_metrics(
        input_energy=payload.input_energy,
        month=payload.month,
        circle=payload.circle or "Unknown",
        division=payload.division or "Unknown",
    )


@router.post("/predict/irregularity")
def predict_irregularity_route(payload: IrregularityPredictRequest):
    return predict_irregularity(
        circle=payload.circle or "Unknown",
        division=payload.division or "Unknown",
        sub_division=payload.sub_division or "Unknown",
        section=payload.section or "Unknown",
        inspection_date=payload.inspection_date,
    )


@router.post("/predict/assessment")
def predict_assessment_route(payload: AssessmentPredictRequest):
    return predict_assessment(
        circle=payload.circle or "Unknown",
        division=payload.division or "Unknown",
        sub_division=payload.sub_division or "Unknown",
        section=payload.section or "Unknown",
        inspection_date=payload.inspection_date,
    )


@router.get("/models/evaluation")
def models_evaluation_route():
    return load_real_evaluation()
