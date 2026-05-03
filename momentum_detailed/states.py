from __future__ import annotations

import numpy as np
import pandas as pd


STATE_LABELS = {
    0: "BENIGN",
    1: "ASYMMETRIC",
    2: "COHERENCE_LOSS",
    3: "MAGNITUDE_ROLLOVER",
    4: "BROKEN",
}


def _consecutive_true(series: pd.Series) -> pd.Series:
    run = []
    count = 0
    for value in series.fillna(False).astype(bool):
        count = count + 1 if value else 0
        run.append(count)
    return pd.Series(run, index=series.index)


def raw_deceleration_state(group: pd.DataFrame) -> pd.Series:
    if _has_precomputed_ts(group):
        return raw_precomputed_ts_state(group)

    asym_run = _consecutive_true(group["asymmetry"] > 0)
    state1 = (group["slope_d_close_20"] > 0) & (asym_run >= 3)
    state2 = (
        (group["er_60"] < group["er_60_p40_252"])
        & (group["r2_60"] < group["r2_60_p40_252"])
        & (group["slope_d_close_20"] > 0)
    )
    state3 = (group["slope_d_close_20"] < 0) & (group["d_close"] > 0)
    state4 = group["d_close"] < 0

    raw = np.zeros(len(group), dtype=int)
    raw[state1.fillna(False).to_numpy()] = 1
    raw[state2.fillna(False).to_numpy()] = 2
    raw[state3.fillna(False).to_numpy()] = 3
    raw[state4.fillna(False).to_numpy()] = 4
    return pd.Series(raw, index=group.index)


def _has_precomputed_ts(group: pd.DataFrame) -> bool:
    required = ["ts_slope_norm", "ts_slope_delta_20", "ts_asymmetry"]
    return all(col in group.columns for col in required) and group["ts_slope_norm"].notna().any()


def raw_precomputed_ts_state(group: pd.DataFrame) -> pd.Series:
    """Severity state using precomputed Theil-Sen/trend features from input.

    The source file's `slope`, `upper_slope`, and `lower_slope` are price-unit
    slopes, so `indicators.py` normalizes them by close before this function.
    """
    asym_run = _consecutive_true(group["ts_asymmetry"] > 0)
    slope_positive = group["ts_slope_norm"] > 0
    slope_weakening = group["ts_slope_delta_20"] < 0
    above_long_ma = _above_long_ma(group)

    state1 = slope_positive & (asym_run >= 3)
    state2 = slope_positive & _coherence_loss_precomputed(group)
    state3 = above_long_ma & (slope_weakening | (group["ts_slope_norm"] < 0)) & _short_return_weak(group)
    state4 = ~above_long_ma

    raw = np.zeros(len(group), dtype=int)
    raw[state1.fillna(False).to_numpy()] = 1
    raw[state2.fillna(False).to_numpy()] = 2
    raw[state3.fillna(False).to_numpy()] = 3
    raw[state4.fillna(False).to_numpy()] = 4
    return pd.Series(raw, index=group.index)


def _above_long_ma(group: pd.DataFrame) -> pd.Series:
    if "pct_from_125d_ma" in group.columns:
        return (group["pct_from_125d_ma"] > 0).fillna(group["d_close"] > 0)
    if "above_125d_ma" in group.columns:
        return group["above_125d_ma"].fillna(0).astype(bool)
    return group["d_close"] > 0


def _short_return_weak(group: pd.DataFrame) -> pd.Series:
    if "return_t_20" in group.columns:
        return group["return_t_20"] < 0
    return group["slope_d_close_20"] < 0


def _coherence_loss_precomputed(group: pd.DataFrame) -> pd.Series:
    if "er_60_precomputed" in group.columns and "er_60_precomputed_p40_252" in group.columns:
        er_loss = group["er_60_precomputed"] < group["er_60_precomputed_p40_252"]
    else:
        er_loss = group["er_60"] < group["er_60_p40_252"]

    if "ts_10_error_var" in group.columns and "ts_error_var_p60_252" in group.columns:
        error_unstable = group["ts_10_error_var"] > group["ts_error_var_p60_252"]
    else:
        error_unstable = pd.Series(False, index=group.index)

    if "proportion_in_2_range" in group.columns and "proportion_in_2_range_p40_252" in group.columns:
        fit_degraded = group["proportion_in_2_range"] < group["proportion_in_2_range_p40_252"]
    else:
        fit_degraded = pd.Series(False, index=group.index)

    if not error_unstable.any() and not fit_degraded.any():
        fit_degraded = group["r2_60"] < group["r2_60_p40_252"]
    return er_loss & (error_unstable | fit_degraded)


def apply_state_hysteresis(raw: pd.Series, confirm_bars: int = 2) -> pd.Series:
    confirmed = []
    current = 0
    candidate = None
    candidate_count = 0
    for value in raw.fillna(0).astype(int):
        if value == 0:
            current = 0
            candidate = None
            candidate_count = 0
        elif value > current:
            if candidate == value:
                candidate_count += 1
            else:
                candidate = value
                candidate_count = 1
            if candidate_count >= confirm_bars:
                current = value
                candidate = None
                candidate_count = 0
        else:
            current = value
            candidate = None
            candidate_count = 0
        confirmed.append(current)
    return pd.Series(confirmed, index=raw.index)


def compute_deceleration_states(indicators: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for _, group in indicators.sort_values(["ticker", "date"]).groupby("ticker", sort=False):
        g = group.copy()
        g["state_feature_mode"] = "precomputed_ts" if _has_precomputed_ts(g) else "ema_distance"
        g["raw_state"] = raw_deceleration_state(g)
        g["state"] = apply_state_hysteresis(g["raw_state"])
        g["state_label"] = g["state"].map(STATE_LABELS)
        frames.append(g)
    return pd.concat(frames, ignore_index=True) if frames else indicators.copy()
