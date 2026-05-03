from __future__ import annotations

from pathlib import Path

import pandas as pd

from .stats import bearish_pass


COMPARE_COLS = [
    "level",
    "group",
    "horizon",
    "baseline",
    "n_event",
    "n_baseline",
    "event_median",
    "baseline_median",
    "median_diff",
    "ci_low_median",
    "ci_high_median",
    "event_p05",
    "baseline_p05",
    "mannwhitney_p",
    "ks_p",
]


def ensure_dirs(root: Path) -> None:
    for name in ["reports", "data"]:
        (root / name).mkdir(parents=True, exist_ok=True)


def md_table(df: pd.DataFrame, max_rows: int | None = None) -> str:
    if df is None or df.empty:
        return "_No rows._"
    show = df.head(max_rows) if max_rows else df
    formatted = show.copy()
    for col in formatted.columns:
        formatted[col] = formatted[col].map(_format_cell)
    headers = [str(c) for c in formatted.columns]
    rows = formatted.astype(str).values.tolist()
    widths = [max(len(headers[i]), *(len(row[i]) for row in rows)) for i in range(len(headers))]
    header = "| " + " | ".join(headers[i].ljust(widths[i]) for i in range(len(headers))) + " |"
    sep = "| " + " | ".join("-" * widths[i] for i in range(len(headers))) + " |"
    body = ["| " + " | ".join(row[i].ljust(widths[i]) for i in range(len(headers))) + " |" for row in rows]
    return "\n".join([header, sep, *body])


def _format_cell(value: object) -> str:
    if pd.isna(value):
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value)


def write_h1_report(root: Path, h1_ticker: pd.DataFrame, h1_group: pd.DataFrame) -> None:
    text = f"""# H1 Asymmetric Degradation Lead Time

Ticker-level test: when the high/upper-envelope slope rolls over, does the
close/central slope follow within the next 60 trading days? If the input has
precomputed Theil-Sen features, H1 uses `ts_upper_slope_delta_20` leading
`ts_slope_delta_20`; otherwise it falls back to the old EMA-distance slopes.

Positive lead means highs decelerated before closes. This report aggregates the
per-ticker result by overall, sector, and industry.

## Group Summary

{md_table(h1_group)}

## Ticker Detail

Full ticker-level detail is in `data/h1_per_ticker.parquet`.

{md_table(h1_ticker.sort_values("n_matched_leads", ascending=False), max_rows=40)}
"""
    (root / "reports" / "H1_asymmetry_lead_time.md").write_text(text)


def write_h2_report(root: Path, h2_tables: pd.DataFrame) -> None:
    if h2_tables.empty:
        pass_grid = pd.DataFrame()
        med_grid = pd.DataFrame()
    else:
        unconditional = h2_tables[h2_tables["baseline"] == "unconditional"].copy()
        unconditional["pass_20d"] = unconditional.apply(
            lambda r: bearish_pass(pd.DataFrame([r]), horizon=int(r["horizon"])),
            axis=1,
        )
        pass_grid = unconditional.pivot_table(
            index=["level", "group"], columns="horizon", values="pass_20d", aggfunc="first"
        ).reset_index()
        pass_grid.columns = ["level", "group"] + [f"pass_{int(c)}d" for c in pass_grid.columns[2:]]
        med_grid = unconditional.pivot_table(
            index=["level", "group"], columns="horizon", values="median_diff", aggfunc="first"
        ).reset_index()
        med_grid.columns = ["level", "group"] + [f"median_diff_{int(c)}d" for c in med_grid.columns[2:]]

    show_cols = [c for c in COMPARE_COLS if c in h2_tables.columns]
    text = f"""# H2 State-Entry Forward Returns

State-entry event: an individual ticker deteriorates from state 0/1 into state
2/3. With this input, the state machine uses the precomputed Theil-Sen channel
when present: normalized `slope`, `upper_slope`, `lower_slope`, slope deltas,
`ts_error`/`ts_10_error_var`, precomputed `efficiency_ratio_60`, `return_t_*`,
and long-MA context. Events and baselines are pooled within each group. This is the granular
version of the original state test: do names that lose momentum have weaker
subsequent returns, and where is that concentrated?

Pass rule per horizon: `median_diff < 0`, median bootstrap CI fully below zero,
and event 5th percentile worse than baseline 5th percentile.

## Pass Grid

{md_table(pass_grid)}

## Median Diff Grid

{md_table(med_grid)}

## Long Form

{md_table(h2_tables[show_cols] if show_cols else h2_tables, max_rows=120)}
"""
    (root / "reports" / "H2_state_entry_forward_returns.md").write_text(text)


def write_h3_report(root: Path, h3_tables: pd.DataFrame, latest_breadth: pd.DataFrame) -> None:
    if h3_tables.empty:
        med_grid = pd.DataFrame()
    else:
        unconditional = h3_tables[h3_tables["baseline"] == "unconditional"].copy()
        med_grid = unconditional.pivot_table(
            index=["level", "group"], columns="horizon", values="median_diff", aggfunc="first"
        ).reset_index()
        med_grid.columns = ["level", "group"] + [f"median_diff_{int(c)}d" for c in med_grid.columns[2:]]

    show_cols = [c for c in COMPARE_COLS if c in h3_tables.columns]
    text = f"""# H3 Group Deceleration-Breadth Watchout

Group watchout flips true when the fraction of tickers in state >= 2 is above
its trailing 80th percentile and the fraction with positive asymmetry is above
its trailing median. The target is the equal-weight group forward return.

This directly tests the working idea: many individual tickers lose momentum
before the group or market rolls over.

## Latest Breadth Snapshot

{md_table(latest_breadth, max_rows=120)}

## Median Diff Grid

{md_table(med_grid)}

## Long Form

{md_table(h3_tables[show_cols] if show_cols else h3_tables, max_rows=120)}
"""
    (root / "reports" / "H3_group_breadth_watchout.md").write_text(text)


def write_summary(root: Path, meta: dict[str, object], h1_group: pd.DataFrame, h2: pd.DataFrame, h3: pd.DataFrame) -> None:
    h2_20 = _summary_pass_rate(h2, "H2", 20)
    h3_20 = _summary_pass_rate(h3, "H3", 20)
    text = f"""# Momentum Deceleration Detail Summary

Input: `{meta['input_path']}`

Rows loaded: {meta['rows_loaded']}
Tickers loaded: {meta['tickers_loaded']}
Date range: {meta['date_min']} to {meta['date_max']}

Reports:

- `H1_asymmetry_lead_time.md`
- `H2_state_entry_forward_returns.md`
- `H3_group_breadth_watchout.md`

Artifacts:

- `data/decel_states.parquet`
- `data/group_breadth.parquet`
- `data/h1_per_ticker.parquet`
- `data/h1_by_group.parquet`
- `data/h2_event_study.parquet`
- `data/h3_group_watchout_event_study.parquet`

## H1 Group Summary

{md_table(h1_group)}

## 20d Pass Counts

{md_table(pd.concat([h2_20, h3_20], ignore_index=True))}
"""
    (root / "reports" / "validation_summary.md").write_text(text)


def _summary_pass_rate(table: pd.DataFrame, name: str, horizon: int) -> pd.DataFrame:
    if table.empty:
        return pd.DataFrame([{"hypothesis": name, "horizon": horizon, "groups": 0, "passes": 0}])
    rows = table[(table["horizon"] == horizon) & (table["baseline"] == "unconditional")].copy()
    if rows.empty:
        return pd.DataFrame([{"hypothesis": name, "horizon": horizon, "groups": 0, "passes": 0}])
    rows["pass"] = rows.apply(lambda r: bearish_pass(pd.DataFrame([r]), horizon=horizon), axis=1)
    return pd.DataFrame(
        [{"hypothesis": name, "horizon": horizon, "groups": len(rows), "passes": int(rows["pass"].sum())}]
    )
