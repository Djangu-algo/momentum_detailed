from __future__ import annotations

import numpy as np
import pandas as pd


def state_entry_events(
    states: pd.DataFrame,
    target_states: tuple[int, ...] = (2, 3),
    source_states: tuple[int, ...] = (0, 1),
    event_type: str = "H2_STATE_2_3_ENTRY",
) -> pd.DataFrame:
    rows = []
    for _, group in states.sort_values(["ticker", "date"]).groupby("ticker", sort=False):
        g = group.reset_index(drop=True)
        entry = (
            g["state"].isin(target_states)
            & g["state"].shift(1).isin(source_states)
            & (g["state"] > g["state"].shift(1))
        )
        rows.append(g.loc[entry, ["date", "ticker", "sector", "industry", "state", "state_label"]])
    if not rows:
        return pd.DataFrame(columns=["date", "ticker", "sector", "industry", "state", "state_label", "event_type"])
    out = pd.concat(rows, ignore_index=True)
    out["event_type"] = event_type
    return out


def h1_lead_times(group: pd.DataFrame, max_lead_days: int = 60) -> dict:
    g = group.sort_values("date").reset_index(drop=True)
    if {"ts_upper_slope_delta_20", "ts_slope_delta_20"}.issubset(g.columns):
        feature_mode = "precomputed_ts"
        high_like = g["ts_upper_slope_delta_20"]
        close_like = g["ts_slope_delta_20"]
    else:
        feature_mode = "ema_distance"
        high_like = g["slope_d_high_20"]
        close_like = g["slope_d_close_20"]
    high_cross = np.flatnonzero(((high_like < 0) & (high_like.shift(1) >= 0)).fillna(False).to_numpy())
    close_cross = np.flatnonzero(((close_like < 0) & (close_like.shift(1) >= 0)).fillna(False).to_numpy())
    leads = []
    for idx in high_cross:
        future = close_cross[(close_cross > idx) & (close_cross <= idx + max_lead_days)]
        if len(future):
            leads.append(int(future[0] - idx))
    arr = np.asarray(leads, dtype=float)
    return {
        "n_high_cross": int(len(high_cross)),
        "n_matched_leads": int(len(arr)),
        "feature_mode": feature_mode,
        "median_lead_days": float(np.median(arr)) if len(arr) else np.nan,
        "mean_lead_days": float(np.mean(arr)) if len(arr) else np.nan,
        "p25_lead_days": float(np.percentile(arr, 25)) if len(arr) else np.nan,
        "p75_lead_days": float(np.percentile(arr, 75)) if len(arr) else np.nan,
    }


def attach_event_forward_returns(events: pd.DataFrame, states: pd.DataFrame, horizons: list[int]) -> pd.DataFrame:
    cols = ["date", "ticker", *[f"fwd_logret_{h}d" for h in horizons]]
    return events.merge(states[cols], on=["date", "ticker"], how="left")


def group_breadth(states: pd.DataFrame) -> pd.DataFrame:
    pieces = [_breadth_for_level(states, "overall")]
    pieces.append(_breadth_for_level(states, "sector"))
    pieces.append(_breadth_for_level(states, "industry"))
    out = pd.concat(pieces, ignore_index=True).sort_values(["level", "group", "date"])
    out["pct_state_ge2_trailing80"] = out.groupby(["level", "group"])["pct_state_ge2"].transform(
        lambda s: s.rolling(252, min_periods=126).quantile(0.80)
    )
    out["pct_asymmetry_trailing50"] = out.groupby(["level", "group"])["pct_asymmetry"].transform(
        lambda s: s.rolling(252, min_periods=126).quantile(0.50)
    )
    out["watchout"] = (
        (out["pct_state_ge2"] > out["pct_state_ge2_trailing80"])
        & (out["pct_asymmetry"] > out["pct_asymmetry_trailing50"])
        & (out["n_tickers"] >= 5)
    )
    return out.reset_index(drop=True)


def _breadth_for_level(states: pd.DataFrame, level: str) -> pd.DataFrame:
    df = states.copy()
    if level == "overall":
        df["_group"] = "S&P 900"
    else:
        df["_group"] = df[level].fillna("UNKNOWN")
    asymmetry_source = df["ts_asymmetry"] if "ts_asymmetry" in df.columns else df["asymmetry"]
    out = (
        df.assign(
            asymmetry_positive=asymmetry_source > 0,
            state_ge1=df["state"] >= 1,
            state_ge2=df["state"] >= 2,
            state_ge3=df["state"] >= 3,
        )
        .groupby(["date", "_group"], observed=True)
        .agg(
            n_tickers=("ticker", "nunique"),
            pct_asymmetry=("asymmetry_positive", "mean"),
            pct_state_ge1=("state_ge1", "mean"),
            pct_state_ge2=("state_ge2", "mean"),
            pct_state_ge3=("state_ge3", "mean"),
            pct_distribution_day=("is_distribution_day", "mean"),
            avg_dist_day_count_25=("dist_day_count_25", "mean"),
            median_d_close=("d_close", "median"),
            median_slope_d_close_20=("slope_d_close_20", "median"),
        )
        .reset_index()
        .rename(columns={"_group": "group"})
    )
    out["level"] = level
    return out


def group_forward_returns(states: pd.DataFrame, horizons: list[int]) -> pd.DataFrame:
    pieces = [_group_forward_for_level(states, "overall", horizons)]
    pieces.append(_group_forward_for_level(states, "sector", horizons))
    pieces.append(_group_forward_for_level(states, "industry", horizons))
    return pd.concat(pieces, ignore_index=True).sort_values(["level", "group", "date"])


def _group_forward_for_level(states: pd.DataFrame, level: str, horizons: list[int]) -> pd.DataFrame:
    df = states.copy()
    if level == "overall":
        df["_group"] = "S&P 900"
    else:
        df["_group"] = df[level].fillna("UNKNOWN")
    agg = {f"fwd_logret_{h}d": (f"fwd_logret_{h}d", "mean") for h in horizons}
    out = df.groupby(["date", "_group"], observed=True).agg(n_tickers=("ticker", "nunique"), **agg).reset_index()
    out = out.rename(columns={"_group": "group"})
    out["level"] = level
    return out


def watchout_flip_events(breadth: pd.DataFrame, min_group_tickers: int = 5) -> pd.DataFrame:
    rows = []
    for (level, group), g in breadth.sort_values("date").groupby(["level", "group"], observed=True):
        current = g["watchout"].fillna(False).astype(bool)
        flip = current & ~current.shift(fill_value=False)
        sub = g.loc[flip & (g["n_tickers"] >= min_group_tickers), ["date", "level", "group", "n_tickers"]].copy()
        sub["event_type"] = "H3_GROUP_DECEL_BREADTH_WATCHOUT"
        rows.append(sub)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(
        columns=["date", "level", "group", "n_tickers", "event_type"]
    )
