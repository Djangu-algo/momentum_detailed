from __future__ import annotations

import numpy as np
import pandas as pd


def rolling_ols_slope(series: pd.Series, window: int) -> pd.Series:
    x = np.arange(window, dtype=float)
    x = x - x.mean()
    denom = float((x * x).sum())

    def slope(values: np.ndarray) -> float:
        if np.isnan(values).any():
            return np.nan
        y = values.astype(float) - values.mean()
        return float((x * y).sum() / denom)

    return series.rolling(window, min_periods=window).apply(slope, raw=True)


def rolling_r2(series: pd.Series, window: int) -> pd.Series:
    x = np.arange(window, dtype=float)
    x = x - x.mean()
    x_ss = float((x * x).sum())

    def r2(values: np.ndarray) -> float:
        if np.isnan(values).any():
            return np.nan
        y = values.astype(float)
        y_centered = y - y.mean()
        y_ss = float((y_centered * y_centered).sum())
        if y_ss == 0.0:
            return np.nan
        beta = float((x * y_centered).sum() / x_ss)
        fitted = beta * x + y.mean()
        resid = y - fitted
        return 1.0 - float((resid * resid).sum() / y_ss)

    return series.rolling(window, min_periods=window).apply(r2, raw=True)


def efficiency_ratio(close: pd.Series, window: int) -> pd.Series:
    direction = (close - close.shift(window)).abs()
    path = close.diff().abs().rolling(window, min_periods=window).sum()
    return direction.div(path.replace(0, np.nan)).fillna(0.0)


def add_ticker_indicators(df: pd.DataFrame, asymmetry_mode: str = "semantic") -> pd.DataFrame:
    """Compute ticker-level deceleration indicators.

    With EMA-distance definitions, semantic positive asymmetry means highs are
    degrading faster than closes: `slope_d_close_20 - slope_d_high_20 > 0`.
    """
    if asymmetry_mode not in {"semantic", "spec"}:
        raise ValueError("asymmetry_mode must be 'semantic' or 'spec'")

    frames = []
    for _, group in df.sort_values(["ticker", "date"]).groupby("ticker", sort=False):
        g = group.copy()
        ema125 = g["close"].ewm(span=125, adjust=False, min_periods=125).mean()
        g["ema125"] = ema125
        g["d_close"] = g["close"].div(ema125) - 1.0
        g["d_high"] = g["high"].div(ema125) - 1.0
        g["slope_d_close_20"] = rolling_ols_slope(g["d_close"], 20)
        g["slope_d_high_20"] = rolling_ols_slope(g["d_high"], 20)
        if asymmetry_mode == "spec":
            g["asymmetry"] = g["slope_d_high_20"] - g["slope_d_close_20"]
        else:
            g["asymmetry"] = g["slope_d_close_20"] - g["slope_d_high_20"]
        g["er_60"] = efficiency_ratio(g["close"], 60)
        if "efficiency_ratio_60" in g.columns:
            g["er_60_precomputed"] = g["efficiency_ratio_60"]
        g["r2_60"] = rolling_r2(np.log(g["close"]), 60)
        g["er_60_p40_252"] = g["er_60"].rolling(252, min_periods=252).quantile(0.40)
        if "er_60_precomputed" in g.columns:
            g["er_60_precomputed_p40_252"] = g["er_60_precomputed"].rolling(252, min_periods=252).quantile(0.40)
        g["r2_60_p40_252"] = g["r2_60"].rolling(252, min_periods=252).quantile(0.40)
        _add_precomputed_ts_features(g)
        g["ret_1d"] = g["close"].pct_change()
        g["volume_ma50"] = g["volume"].rolling(50, min_periods=50).mean()
        g["is_distribution_day"] = (g["ret_1d"] < -0.002) & (g["volume"] > g["volume_ma50"])
        g["dist_day_count_25"] = g["is_distribution_day"].rolling(25, min_periods=1).sum()
        frames.append(g)
    return pd.concat(frames, ignore_index=True) if frames else df.copy()


def _add_precomputed_ts_features(g: pd.DataFrame) -> None:
    if "slope" not in g.columns:
        return
    close = g["close"].replace(0, np.nan)
    g["ts_slope_norm"] = g["slope"] / close
    if "upper_slope" in g.columns:
        g["ts_upper_slope_norm"] = g["upper_slope"] / close
    if "lower_slope" in g.columns:
        g["ts_lower_slope_norm"] = g["lower_slope"] / close

    g["ts_slope_delta_20"] = g["ts_slope_norm"] - g["ts_slope_norm"].shift(20)
    if "ts_upper_slope_norm" in g.columns:
        g["ts_upper_slope_delta_20"] = g["ts_upper_slope_norm"] - g["ts_upper_slope_norm"].shift(20)
        # Positive means the upper trend envelope is weakening faster than the
        # central Theil-Sen slope, matching the old "highs degrade first" idea.
        g["ts_asymmetry"] = g["ts_slope_delta_20"] - g["ts_upper_slope_delta_20"]
    else:
        g["ts_asymmetry"] = np.nan

    if "ts_10_error_var" in g.columns:
        g["ts_error_var_p60_252"] = g["ts_10_error_var"].rolling(252, min_periods=126).quantile(0.60)
    if "proportion_in_2_range" in g.columns:
        g["proportion_in_2_range_p40_252"] = g["proportion_in_2_range"].rolling(252, min_periods=126).quantile(0.40)


def add_forward_returns(df: pd.DataFrame, horizons: list[int]) -> pd.DataFrame:
    frames = []
    for _, group in df.sort_values(["ticker", "date"]).groupby("ticker", sort=False):
        g = group.copy()
        for horizon in horizons:
            g[f"fwd_logret_{horizon}d"] = np.log(g["close"].shift(-horizon) / g["close"])
        frames.append(g)
    return pd.concat(frames, ignore_index=True) if frames else df.copy()
