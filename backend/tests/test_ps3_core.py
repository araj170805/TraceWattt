import os
import sys
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.atc_audit import (
    compute_billing_efficiency,
    compute_collection_efficiency,
    compute_atc_loss_pct,
    compute_atc_metrics,
)
from engine.split_ps3 import make_group_splits, verify_no_group_leakage


def test_atc_normal_case():
    """
    Normal case:
      1000 input, 800 billed -> BE = 0.8
      Rs 8000 billed amount, Rs 7200 collected -> CE = 0.9
      AT&C Loss = (1 - (0.8 * 0.9)) * 100 = 28%
    """
    metrics = compute_atc_metrics(
        input_energy=1000.0,
        billed_energy=800.0,
        billed_amount=8000.0,
        collected_amount=7200.0,
    )
    assert metrics["billing_efficiency"] == 0.8
    assert metrics["collection_efficiency"] == 0.9
    assert metrics["atc_loss_pct"] == 28.0


def test_atc_collected_above_billed_caps_at_one():
    """When collected_amount > billed_amount, Collection Efficiency must cap at 1.0."""
    ce = compute_collection_efficiency(collected_amount=9500.0, billed_amount=8000.0)
    assert ce == 1.0

    metrics = compute_atc_metrics(
        input_energy=1000.0,
        billed_energy=850.0,
        billed_amount=8000.0,
        collected_amount=9500.0,
    )
    assert metrics["collection_efficiency"] == 1.0
    assert metrics["atc_loss_pct"] == 15.0


def test_atc_zero_values_safe_handling():
    """Zero input_energy or billed_amount must not raise ZeroDivisionError."""
    assert compute_billing_efficiency(billed_energy=100.0, input_energy=0.0) == 0.0
    assert compute_collection_efficiency(collected_amount=500.0, billed_amount=0.0) == 0.0
    assert compute_atc_loss_pct(0.0, 0.0) == 100.0

    metrics = compute_atc_metrics(
        input_energy=0.0,
        billed_energy=0.0,
        billed_amount=0.0,
        collected_amount=0.0,
    )
    assert metrics["billing_efficiency"] == 0.0
    assert metrics["collection_efficiency"] == 0.0
    assert metrics["atc_loss_pct"] == 100.0


def test_group_split_zero_overlap():
    """Verify zero feeder_id and masked_consumer_id overlap across train/val/test splits."""
    feeder_rows = pd.DataFrame([
        {"feeder_id": f"FDR_{i:03d}", "month": f"2026-{m:02d}", "input_energy": 1000.0 + i}
        for i in range(40)
        for m in (1, 2, 3)
    ])
    tr_f, va_f, te_f = make_group_splits(feeder_rows, "feeder_id")
    stats_f = verify_no_group_leakage(tr_f, va_f, te_f, "feeder_id")
    assert stats_f["train_groups"] + stats_f["val_groups"] + stats_f["test_groups"] == 40

    insp_rows = pd.DataFrame([
        {"masked_consumer_id": f"CON_{i:03d}", "section": f"SEC_{i % 5}", "assessment_amount": 1500.0}
        for i in range(40)
        for _ in range(2)
    ])
    tr_i, va_i, te_i = make_group_splits(insp_rows, "masked_consumer_id")
    stats_i = verify_no_group_leakage(tr_i, va_i, te_i, "masked_consumer_id")
    assert stats_i["train_groups"] + stats_i["val_groups"] + stats_i["test_groups"] == 40
