from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .config import HORIZONS, RunConfig
from .events import group_breadth
from .indicators import add_forward_returns, add_ticker_indicators
from .io import load_sp900_bars
from .states import compute_deceleration_states


@dataclass(frozen=True)
class StateBuildResult:
    bars: pd.DataFrame
    states: pd.DataFrame
    breadth: pd.DataFrame


STATE_ARTIFACT_COLUMNS = [
    "date", "ticker", "sector", "industry", "close", "volume", "ema125",
    "d_close", "d_high", "slope_d_close_20", "slope_d_high_20",
    "asymmetry", "er_60", "r2_60",
    "slope", "upper_slope", "lower_slope", "ts_slope_norm",
    "ts_upper_slope_norm", "ts_lower_slope_norm", "ts_slope_delta_20",
    "ts_upper_slope_delta_20", "ts_asymmetry", "ts_error",
    "ts_10_error_mean", "ts_10_error_var", "ts_error_var_p60_252",
    "proportion_in_2_range", "proportion_in_2_range_p40_252",
    "efficiency_ratio_60", "er_60_precomputed_p40_252",
    "return_t_20", "return_t_60", "return_t_125", "return_t_200",
    "pct_from_50d_ma", "pct_from_125d_ma", "pct_from_200d_ma",
    "above_50d_ma", "above_125d_ma", "above_200d_ma",
    "ma_20_above_50", "ma_50_above_200", "ma_bullish_aligned",
    "ma_bearish_aligned", "strong_uptrend", "moderate_uptrend",
    "strong_downtrend", "moderate_downtrend", "choppy",
    "rolling_30_max_drawdown", "rolling_60_max_drawdown",
    "rolling_90_max_drawdown", "rsi", "willr",
    "state_feature_mode", "state", "state_label",
    "is_distribution_day", "dist_day_count_25",
    *[f"fwd_logret_{h}d" for h in HORIZONS],
]


def build_states(
    cfg: RunConfig,
    tickers: list[str] | None = None,
    asymmetry_mode: str = "semantic",
    include_forward_returns: bool = False,
) -> StateBuildResult:
    print(f"Loading S&P 900 bars from {cfg.input_path}")
    bars = load_sp900_bars(cfg.input_path, cfg.start, cfg.end, tickers=tickers)
    if bars.empty:
        raise RuntimeError("No S&P 900 rows loaded for the requested filters.")
    print(f"Loaded {len(bars):,} rows, {bars['ticker'].nunique():,} tickers.")

    print("Computing ticker indicators and deceleration states.")
    indicators = add_ticker_indicators(bars, asymmetry_mode=asymmetry_mode)
    states = compute_deceleration_states(indicators)
    if include_forward_returns:
        states = add_forward_returns(states, HORIZONS)

    print("Computing group breadth.")
    breadth = group_breadth(states)
    return StateBuildResult(bars=bars, states=states, breadth=breadth)


def write_state_artifacts(root: Path, states: pd.DataFrame, breadth: pd.DataFrame) -> None:
    data = root / "data"
    data.mkdir(parents=True, exist_ok=True)
    kw = dict(index=False, compression="zstd")
    states[[c for c in STATE_ARTIFACT_COLUMNS if c in states.columns]].to_parquet(
        data / "decel_states.parquet", **kw
    )
    breadth.to_parquet(data / "group_breadth.parquet", **kw)

