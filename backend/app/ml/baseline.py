"""Baseline gradient-boosted tree regressor (XGBoost when installed, else sklearn HGBR)."""
from __future__ import annotations

from typing import Any

from sklearn.ensemble import HistGradientBoostingRegressor

try:
    from xgboost import XGBRegressor  # type: ignore

    HAS_XGBOOST = True
except Exception:
    XGBRegressor = None
    HAS_XGBOOST = False


def make_baseline_regressor(random_state: int = 42) -> tuple[Any, str]:
    if HAS_XGBOOST and XGBRegressor is not None:
        model = XGBRegressor(
            n_estimators=180,
            max_depth=5,
            learning_rate=0.05,
            subsample=0.85,
            colsample_bytree=0.85,
            random_state=random_state,
            n_jobs=2,
            verbosity=0,
        )
        return model, "XGBoost"
    model = HistGradientBoostingRegressor(
        max_iter=180,
        max_depth=6,
        learning_rate=0.05,
        l2_regularization=1.0,
        random_state=random_state,
    )
    return model, "HistGradientBoosting (sklearn baseline; XGBoost unavailable)"
