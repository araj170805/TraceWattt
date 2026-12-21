"""
Leakage-free 70/15/15 group split utilities for PS-3 datasets.
Ensures zero feeder_id overlap (feeder models) and zero masked_consumer_id overlap (inspection models)
across train, validation, and test splits.
"""

from typing import Tuple, Dict, Any
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit


def make_group_splits(
    df: pd.DataFrame,
    group_col: str,
    train_size: float = 0.70,
    val_size: float = 0.15,
    test_size: float = 0.15,
    random_state: int = 42,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Split df into (train_df, val_df, test_df) at 70/15/15 proportions grouped by `group_col`.
    Guarantees zero overlap of `group_col` values across train, val, and test.
    """
    if group_col not in df.columns:
        raise ValueError(f"Group column '{group_col}' not found in dataframe.")
    if len(df) == 0:
        return df.copy(), df.copy(), df.copy()

    unique_groups = df[group_col].nunique(dropna=True)
    if unique_groups < 3:
        raise ValueError(f"Need at least 3 distinct '{group_col}' groups for 70/15/15 split, got {unique_groups}.")

    holdout_size = val_size + test_size
    gss1 = GroupShuffleSplit(n_splits=1, test_size=holdout_size, random_state=random_state)
    train_idx, holdout_idx = next(gss1.split(df, groups=df[group_col]))

    train_df = df.iloc[train_idx].copy()
    holdout_df = df.iloc[holdout_idx].copy()

    val_rel = val_size / holdout_size
    gss2 = GroupShuffleSplit(n_splits=1, test_size=(1.0 - val_rel), random_state=random_state + 1)
    val_rel_idx, test_rel_idx = next(gss2.split(holdout_df, groups=holdout_df[group_col]))

    val_df = holdout_df.iloc[val_rel_idx].copy()
    test_df = holdout_df.iloc[test_rel_idx].copy()

    verify_no_group_leakage(train_df, val_df, test_df, group_col)
    return train_df, val_df, test_df


def verify_no_group_leakage(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
    group_col: str,
) -> Dict[str, Any]:
    """Assert zero group ID overlap across train, val, and test."""
    tr_ids = set(train_df[group_col].dropna().astype(str))
    va_ids = set(val_df[group_col].dropna().astype(str))
    te_ids = set(test_df[group_col].dropna().astype(str))

    tr_va = tr_ids & va_ids
    tr_te = tr_ids & te_ids
    va_te = va_ids & te_ids

    if tr_va or tr_te or va_te:
        raise AssertionError(
            f"Group leakage detected on '{group_col}': "
            f"train∩val={len(tr_va)}, train∩test={len(tr_te)}, val∩test={len(va_te)}"
        )

    return {
        "group_col": group_col,
        "train_groups": len(tr_ids),
        "val_groups": len(va_ids),
        "test_groups": len(te_ids),
        "train_rows": len(train_df),
        "val_rows": len(val_df),
        "test_rows": len(test_df),
    }
