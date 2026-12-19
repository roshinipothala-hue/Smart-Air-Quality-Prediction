"""Chronological preprocessing without data leakage."""
from __future__ import annotations

import numpy as np
import pandas as pd


def chronological_split(
    df: pd.DataFrame,
    train_frac: float = 0.70,
    val_frac: float = 0.15,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split a time-ordered DataFrame strictly chronologically."""
    n = len(df)
    train_end = int(n * train_frac)
    val_end = int(n * (train_frac + val_frac))
    return df.iloc[:train_end].copy(), df.iloc[train_end:val_end].copy(), df.iloc[val_end:].copy()


def fit_median_imputer(df: pd.DataFrame, columns: list[str]) -> dict[str, float]:
    medians: dict[str, float] = {}
    for c in columns:
        vals = pd.to_numeric(df[c], errors="coerce").dropna()
        medians[c] = float(vals.median()) if len(vals) else 0.0
    return medians


def apply_median_imputer(df: pd.DataFrame, columns: list[str], medians: dict[str, float]) -> np.ndarray:
    out = df[columns].copy()
    for c in columns:
        out[c] = pd.to_numeric(out[c], errors="coerce").fillna(medians.get(c, 0.0))
    return out.to_numpy(dtype=np.float64)
