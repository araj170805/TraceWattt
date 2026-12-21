"""
Consolidated PS-3 AT&C Loss & Feeder Energy Audit Service.

Formulas:
  Billing Efficiency (BE)    = billed_energy / input_energy
  Collection Efficiency (CE) = min(collected_amount / billed_amount, 1.0)
  AT&C Loss (%)              = (1 - (BE * CE)) * 100
"""

from typing import Dict, Any, Optional


def compute_billing_efficiency(billed_energy: Optional[float], input_energy: Optional[float]) -> float:
    """Compute Billing Efficiency safely, returning 0.0 when input_energy <= 0."""
    inp = float(input_energy or 0.0)
    billed = float(billed_energy or 0.0)
    if inp <= 0.0:
        return 0.0
    if billed < 0.0:
        billed = 0.0
    return billed / inp


def compute_collection_efficiency(collected_amount: Optional[float], billed_amount: Optional[float]) -> float:
    """Compute Collection Efficiency capped at 1.0 (100%), returning 0.0 when billed_amount <= 0."""
    billed_amt = float(billed_amount or 0.0)
    collected_amt = float(collected_amount or 0.0)
    if billed_amt <= 0.0:
        return 0.0
    if collected_amt < 0.0:
        collected_amt = 0.0
    return min(collected_amt / billed_amt, 1.0)


def compute_atc_loss_pct(billing_efficiency: float, collection_efficiency: float) -> float:
    """Compute AT&C Loss (%) = (1 - (BE * CE)) * 100."""
    be = max(0.0, float(billing_efficiency or 0.0))
    ce = min(max(0.0, float(collection_efficiency or 0.0)), 1.0)
    return round((1.0 - (be * ce)) * 100.0, 4)


def classify_loss_band(atc_loss_pct: float) -> str:
    """Categorize AT&C loss percentage into operational audit bands."""
    if atc_loss_pct >= 40.0:
        return "Critical (>=40%)"
    if atc_loss_pct >= 25.0:
        return "High (25-40%)"
    if atc_loss_pct >= 15.0:
        return "Moderate (15-25%)"
    return "Low (<15%)"


def compute_expected_rupee_loss(
    input_energy: Optional[float],
    billed_energy: Optional[float],
    billed_amount: Optional[float],
    collected_amount: Optional[float],
    fallback_tariff_inr: float = 5.5,
) -> float:
    """
    Estimate unrecovered rupee loss from unbilled energy + uncollected revenue:
      avg_tariff = billed_amount / billed_energy (if billed_energy > 0 else fallback)
      unbilled_energy_loss = max(input_energy - billed_energy, 0) * avg_tariff
      uncollected_loss = max(billed_amount - collected_amount, 0)
    """
    inp = max(0.0, float(input_energy or 0.0))
    billed_e = max(0.0, float(billed_energy or 0.0))
    billed_a = max(0.0, float(billed_amount or 0.0))
    coll_a = max(0.0, float(collected_amount or 0.0))

    avg_tariff = (billed_a / billed_e) if (billed_e > 0.0 and billed_a > 0.0) else fallback_tariff_inr
    unbilled_loss = max(inp - billed_e, 0.0) * avg_tariff
    uncollected_loss = max(billed_a - coll_a, 0.0)
    return round(unbilled_loss + uncollected_loss, 2)


def compute_atc_metrics(
    input_energy: Optional[float],
    billed_energy: Optional[float],
    billed_amount: Optional[float],
    collected_amount: Optional[float],
) -> Dict[str, Any]:
    """Compute all AT&C efficiency, loss %, rupee gap, and loss band metrics."""
    be = compute_billing_efficiency(billed_energy, input_energy)
    ce = compute_collection_efficiency(collected_amount, billed_amount)
    atc_pct = compute_atc_loss_pct(be, ce)
    rupee_loss = compute_expected_rupee_loss(input_energy, billed_energy, billed_amount, collected_amount)
    return {
        "billing_efficiency": round(be, 6),
        "collection_efficiency": round(ce, 6),
        "atc_loss_pct": round(atc_pct, 2),
        "expected_rupee_loss": rupee_loss,
        "loss_band": classify_loss_band(atc_pct),
    }
