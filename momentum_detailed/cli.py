from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from .config import DEFAULT_INPUT, HORIZONS, RunConfig
from .events import (
    attach_event_forward_returns,
    group_breadth,
    group_forward_returns,
    h1_lead_times,
    state_entry_events,
    watchout_flip_events,
)
from .indicators import add_forward_returns, add_ticker_indicators
from .io import load_sp900_bars
from .reports import (
    ensure_dirs,
    write_h1_report,
    write_h2_compare_report,
    write_h2_report,
    write_h3_report,
    write_summary,
)
from .regime import load_s2_states
from .states import compute_deceleration_states
from .stats import event_study_table


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run S&P 900 ticker-level momentum deceleration research.")
    parser.add_argument("--input", default=DEFAULT_INPUT, help="Parquet input file.")
    parser.add_argument("--start", default="2000-01-01")
    parser.add_argument("--end", default=None)
    parser.add_argument("--output-dir", default=".")
    parser.add_argument("--db-url", default=None, help="DB URL for S2 regime states. Defaults to REGIME_DB_URL or repo default.")
    parser.add_argument("--s2-states-path", default=None, help="Parquet with date/datetime and S2 state columns; overrides DB S2 loading.")
    parser.add_argument("--bootstrap-samples", type=int, default=1000)
    parser.add_argument("--baseline-sample-size", type=int, default=5_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--min-group-tickers", type=int, default=5)
    parser.add_argument("--tickers", nargs="*", default=None, help="Optional ticker subset for smoke runs.")
    parser.add_argument("--asymmetry-mode", choices=["semantic", "spec"], default="semantic")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    cfg = RunConfig(
        input_path=args.input,
        start=args.start,
        end=args.end,
        output_dir=Path(args.output_dir),
        db_url=args.db_url or RunConfig().db_url,
        s2_states_path=args.s2_states_path,
        bootstrap_samples=args.bootstrap_samples,
        random_seed=args.seed,
        baseline_sample_size=args.baseline_sample_size,
        min_group_tickers=args.min_group_tickers,
    )
    root = cfg.output_dir
    ensure_dirs(root)
    _remove_legacy_v1_outputs(root)

    print(f"Loading S&P 900 bars from {cfg.input_path}")
    bars = load_sp900_bars(cfg.input_path, cfg.start, cfg.end, tickers=args.tickers)
    if bars.empty:
        raise RuntimeError("No S&P 900 rows loaded for the requested filters.")
    print(f"Loaded {len(bars):,} rows, {bars['ticker'].nunique():,} tickers.")

    print("Loading S2 regime states for matched baselines.")
    s2_states = load_s2_states(cfg.start, cfg.end, cfg.db_url, cfg.s2_states_path)
    if s2_states.empty:
        print("No S2 states loaded; s2_matched baseline will be omitted.")
    else:
        print(f"Loaded {len(s2_states):,} S2 state rows.")

    print("Computing ticker indicators and deceleration states.")
    indicators = add_ticker_indicators(bars, asymmetry_mode=args.asymmetry_mode)
    states = compute_deceleration_states(indicators)
    states = add_forward_returns(states, HORIZONS)

    print("Running H1 ticker lead-time tests.")
    h1_ticker = _h1_per_ticker(states, cfg.h1_max_lead_days)
    h1_group = _h1_by_group(h1_ticker)

    print("Running H2A pooled state-entry event studies.")
    h2a_events = attach_event_forward_returns(
        state_entry_events(
            states,
            target_states=(2, 3),
            source_states=(0, 1),
            event_type="H2A_STATE_2_3_ENTRY",
        ),
        states,
        HORIZONS,
    )
    print("Running H2B pooled breakdown event studies.")
    h2b_events = attach_event_forward_returns(
        state_entry_events(
            states,
            target_states=(4,),
            source_states=(2, 3),
            event_type="H2B_STATE_4_BREAKDOWN",
        ),
        states,
        HORIZONS,
    )
    ticker_returns = states[
        ["date", "ticker", "sector", "industry", *[f"fwd_logret_{h}d" for h in HORIZONS]]
    ].copy()
    h2a_tables = _run_h2_by_group(h2a_events, ticker_returns, cfg, s2_states)
    h2b_tables = _run_h2_by_group(h2b_events, ticker_returns, cfg, s2_states)

    print("Computing group breadth and H3 group watchout tests.")
    breadth = group_breadth(states)
    group_returns = group_forward_returns(states, HORIZONS)
    h3_events = watchout_flip_events(breadth, min_group_tickers=cfg.min_group_tickers)
    h3_tables = _run_h3_by_group(h3_events, group_returns, cfg, s2_states)
    latest_breadth = _latest_breadth_snapshot(breadth)

    print("Writing reports and artifacts.")
    write_h1_report(root, h1_ticker, h1_group)
    write_h2_report(root, h2a_tables, title="H2A State-Entry Forward Returns", filename="H2A_state_entry_forward_returns.md")
    write_h2_report(root, h2b_tables, title="H2B State-Breakdown Forward Returns", filename="H2B_state_breakdown_forward_returns.md")
    write_h2_compare_report(root, h2a_tables, h2b_tables)
    write_h3_report(root, h3_tables, latest_breadth)
    meta = {
        "input_path": cfg.input_path,
        "rows_loaded": f"{len(bars):,}",
        "tickers_loaded": f"{bars['ticker'].nunique():,}",
        "date_min": str(bars["date"].min().date()),
        "date_max": str(bars["date"].max().date()),
    }
    write_summary(root, meta, h1_group, h2a_tables, h2b_tables, h3_tables)
    (root / "reports" / "validation_summary_v2.md").write_text((root / "reports" / "validation_summary.md").read_text())
    _write_artifacts(root, states, breadth, h1_ticker, h1_group, h2a_events, h2a_tables, h2b_events, h2b_tables, h3_events, h3_tables, s2_states)
    print(f"Wrote outputs under {root.resolve()}")


def _h1_per_ticker(states: pd.DataFrame, max_lead_days: int) -> pd.DataFrame:
    rows = []
    cols = ["ticker", "sector", "industry"]
    for ticker, group in states.groupby("ticker", sort=False):
        info = group[cols].iloc[0].to_dict()
        rows.append({**info, **h1_lead_times(group, max_lead_days=max_lead_days)})
    return pd.DataFrame(rows)


def _h1_by_group(h1_ticker: pd.DataFrame) -> pd.DataFrame:
    pieces = [_h1_agg(h1_ticker.assign(level="overall", group="S&P 900"))]
    pieces.append(_h1_agg(h1_ticker.assign(level="sector", group=h1_ticker["sector"])))
    pieces.append(_h1_agg(h1_ticker.assign(level="industry", group=h1_ticker["industry"])))
    return pd.concat(pieces, ignore_index=True).sort_values(["level", "group"])


def _h1_agg(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df.groupby(["level", "group"], observed=True)
        .agg(
            n_tickers=("ticker", "nunique"),
            n_matched_leads=("n_matched_leads", "sum"),
            median_of_ticker_median_lead=("median_lead_days", "median"),
            mean_of_ticker_mean_lead=("mean_lead_days", "mean"),
            pct_tickers_median_lead_ge5=("median_lead_days", lambda s: float((s >= 5).mean())),
        )
        .reset_index()
    )


def _run_h2_by_group(
    events: pd.DataFrame,
    all_returns: pd.DataFrame,
    cfg: RunConfig,
    s2_states: pd.DataFrame | None,
) -> pd.DataFrame:
    pieces = []
    for level, group, ev, ret in _iter_ticker_groups(events, all_returns):
        if ev.empty or ret.empty:
            continue
        table = event_study_table(
            ev,
            ret,
            HORIZONS,
            cfg.bootstrap_samples,
            cfg.random_seed,
            baseline_sample_size=cfg.baseline_sample_size,
            s2_states=s2_states,
        )
        if not table.empty:
            table.insert(0, "group", group)
            table.insert(0, "level", level)
            pieces.append(table)
    return pd.concat(pieces, ignore_index=True) if pieces else pd.DataFrame()


def _iter_ticker_groups(events: pd.DataFrame, all_returns: pd.DataFrame):
    yield "overall", "S&P 900", events, all_returns
    for level in ["sector", "industry"]:
        values = sorted(set(all_returns[level].dropna().unique()) | set(events[level].dropna().unique()))
        for value in values:
            ev = events.loc[events[level] == value].copy()
            ret = all_returns.loc[all_returns[level] == value].copy()
            yield level, str(value), ev, ret


def _run_h3_by_group(
    events: pd.DataFrame,
    group_returns: pd.DataFrame,
    cfg: RunConfig,
    s2_states: pd.DataFrame | None,
) -> pd.DataFrame:
    pieces = []
    for (level, group), ret in group_returns.groupby(["level", "group"], observed=True):
        ev = events.loc[(events["level"] == level) & (events["group"] == group)].copy()
        if ev.empty:
            continue
        ev = ev.merge(ret[["date", *[f"fwd_logret_{h}d" for h in HORIZONS]]], on="date", how="left")
        table = event_study_table(
            ev,
            ret,
            HORIZONS,
            cfg.bootstrap_samples,
            cfg.random_seed,
            baseline_sample_size=cfg.baseline_sample_size,
            s2_states=s2_states,
        )
        if not table.empty:
            table.insert(0, "group", group)
            table.insert(0, "level", level)
            pieces.append(table)
    return pd.concat(pieces, ignore_index=True) if pieces else pd.DataFrame()


def _latest_breadth_snapshot(breadth: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, group in breadth.sort_values("date").groupby(["level", "group"], observed=True):
        rows.append(group.iloc[-1])
    cols = [
        "date",
        "level",
        "group",
        "n_tickers",
        "pct_asymmetry",
        "pct_state_ge2",
        "pct_state_ge3",
        "pct_distribution_day",
        "avg_dist_day_count_25",
        "watchout",
    ]
    return pd.DataFrame(rows)[cols].sort_values(["level", "group"]).reset_index(drop=True)


def _write_artifacts(
    root: Path,
    states: pd.DataFrame,
    breadth: pd.DataFrame,
    h1_ticker: pd.DataFrame,
    h1_group: pd.DataFrame,
    h2a_events: pd.DataFrame,
    h2a_tables: pd.DataFrame,
    h2b_events: pd.DataFrame,
    h2b_tables: pd.DataFrame,
    h3_events: pd.DataFrame,
    h3_tables: pd.DataFrame,
    s2_states: pd.DataFrame,
) -> None:
    data = root / "data"
    kw = dict(index=False, compression="zstd")
    state_cols = [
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
    states[[c for c in state_cols if c in states.columns]].to_parquet(data / "decel_states.parquet", **kw)
    breadth.to_parquet(data / "group_breadth.parquet", **kw)
    h1_ticker.to_parquet(data / "h1_per_ticker.parquet", **kw)
    h1_group.to_parquet(data / "h1_by_group.parquet", **kw)
    h2a_events.to_parquet(data / "h2a_events.parquet", **kw)
    h2a_tables.to_parquet(data / "h2a_event_study.parquet", **kw)
    h2b_events.to_parquet(data / "h2b_events.parquet", **kw)
    h2b_tables.to_parquet(data / "h2b_event_study.parquet", **kw)
    h3_events.to_parquet(data / "h3_group_watchout_events.parquet", **kw)
    h3_tables.to_parquet(data / "h3_group_watchout_event_study.parquet", **kw)
    if s2_states is not None and not s2_states.empty:
        s2_states.to_parquet(data / "s2_states.parquet", **kw)


def _remove_legacy_v1_outputs(root: Path) -> None:
    for rel in [
        "reports/H2_state_entry_forward_returns.md",
        "data/h2_events.parquet",
        "data/h2_event_study.parquet",
    ]:
        path = root / rel
        if path.exists():
            path.unlink()


if __name__ == "__main__":
    main()
