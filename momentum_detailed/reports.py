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


def write_h2_report(
    root: Path,
    h2_tables: pd.DataFrame,
    title: str = "H2 State-Entry Forward Returns",
    filename: str = "H2_state_entry_forward_returns.md",
) -> None:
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
    text = f"""# {title}

State event: an individual ticker transitions into the event's target state
set from its source state set. H2A is 0/1 -> 2/3. H2B is 2/3 -> 4
BREAKDOWN. With this input, the state machine uses the precomputed Theil-Sen channel
when present: normalized `slope`, `upper_slope`, `lower_slope`, slope deltas,
`ts_error`/`ts_10_error_var`, precomputed `efficiency_ratio_60`, `return_t_*`,
and long-MA context. Events and baselines are pooled within each group. This is the granular
version of the original state test: do names that lose momentum have weaker
subsequent returns, and where is that concentrated?

Pass rule per horizon: `median_diff < 0`, median bootstrap CI fully below zero,
and event 5th percentile worse than baseline 5th percentile. Pass grids use
the unconditional baseline for continuity; long-form tables also include
date-matched and S2-matched baselines when S2 data is available.

## Pass Grid

{md_table(pass_grid)}

## Median Diff Grid

{md_table(med_grid)}

## Long Form

{md_table(h2_tables[show_cols] if show_cols else h2_tables, max_rows=120)}
"""
    (root / "reports" / filename).write_text(text)


def write_h2_compare_report(root: Path, h2a_tables: pd.DataFrame, h2b_tables: pd.DataFrame) -> None:
    compare = pd.concat(
        [
            _overall_rows(h2a_tables, "H2A_STATE_2_3_ENTRY"),
            _overall_rows(h2b_tables, "H2B_STATE_4_BREAKDOWN"),
        ],
        ignore_index=True,
    )
    pass_rows = []
    for label, table in [("H2A_STATE_2_3_ENTRY", h2a_tables), ("H2B_STATE_4_BREAKDOWN", h2b_tables)]:
        for horizon in [20, 60, 125]:
            for baseline in ["unconditional", "date_matched", "s2_matched"]:
                if table is not None and not table.empty:
                    rows = table[
                        (table["level"] == "overall")
                        & (table["group"] == "S&P 900")
                        & (table["horizon"] == horizon)
                        & (table["baseline"] == baseline)
                    ]
                else:
                    rows = pd.DataFrame()
                passed = bearish_pass(rows, horizon=horizon) if not rows.empty else False
                pass_rows.append({
                    "event": label,
                    "horizon": horizon,
                    "baseline": baseline,
                    "pass": passed,
                    "n_event": int(rows["n_event"].iloc[0]) if not rows.empty else 0,
                    "median_diff": rows["median_diff"].iloc[0] if not rows.empty else float("nan"),
                    "event_p05": rows["event_p05"].iloc[0] if not rows.empty else float("nan"),
                    "baseline_p05": rows["baseline_p05"].iloc[0] if not rows.empty else float("nan"),
                })
    text = f"""# H2 Compare Entry vs Breakdown

H2A keeps the v1 event: state 0/1 -> 2/3. H2B adds the v2 breakdown event:
state 2/3 -> 4. The comparison below shows the overall S&P 900 row for each
event, horizon, and baseline.

## Headline Pass Rows

{md_table(pd.DataFrame(pass_rows))}

## Overall S&P 900 Long Form

{md_table(compare)}
"""
    (root / "reports" / "H2_compare_entry_vs_breakdown.md").write_text(text)


def _overall_rows(table: pd.DataFrame, event: str) -> pd.DataFrame:
    if table is None or table.empty:
        return pd.DataFrame()
    rows = table[(table["level"] == "overall") & (table["group"] == "S&P 900")].copy()
    rows.insert(0, "event", event)
    cols = ["event", *[c for c in COMPARE_COLS if c in rows.columns]]
    return rows[cols]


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


def write_summary(
    root: Path,
    meta: dict[str, object],
    h1_group: pd.DataFrame,
    h2a: pd.DataFrame,
    h2b: pd.DataFrame,
    h3: pd.DataFrame,
) -> None:
    pass_tables = []
    for horizon in [20, 60, 125]:
        for baseline in ["unconditional", "date_matched", "s2_matched"]:
            pass_tables.append(_summary_pass_rate(h2a, "H2A", horizon, baseline))
            pass_tables.append(_summary_pass_rate(h2b, "H2B", horizon, baseline))
            pass_tables.append(_summary_pass_rate(h3, "H3", horizon, baseline))
    text = f"""# Momentum Deceleration Detail Summary

Input: `{meta['input_path']}`

Rows loaded: {meta['rows_loaded']}
Tickers loaded: {meta['tickers_loaded']}
Date range: {meta['date_min']} to {meta['date_max']}

Reports:

- `H1_asymmetry_lead_time.md`
- `H2A_state_entry_forward_returns.md`
- `H2B_state_breakdown_forward_returns.md`
- `H2_compare_entry_vs_breakdown.md`
- `H3_group_breadth_watchout.md`
- `validation_summary_v2.md`

Artifacts:

- `data/decel_states.parquet`
- `data/group_breadth.parquet`
- `data/h1_per_ticker.parquet`
- `data/h1_by_group.parquet`
- `data/h2a_event_study.parquet`
- `data/h2b_event_study.parquet`
- `data/h3_group_watchout_event_study.parquet`
- `data/s2_states.parquet`

## H1 Group Summary

{md_table(h1_group)}

## Pass Counts At 20d / 60d / 125d

{md_table(pd.concat(pass_tables, ignore_index=True))}
"""
    (root / "reports" / "validation_summary.md").write_text(text)


def _summary_pass_rate(table: pd.DataFrame, name: str, horizon: int, baseline: str) -> pd.DataFrame:
    if table.empty:
        return pd.DataFrame([{"hypothesis": name, "horizon": horizon, "baseline": baseline, "groups": 0, "passes": 0}])
    rows = table[(table["horizon"] == horizon) & (table["baseline"] == baseline)].copy()
    if rows.empty:
        return pd.DataFrame([{"hypothesis": name, "horizon": horizon, "baseline": baseline, "groups": 0, "passes": 0}])
    rows["pass"] = rows.apply(lambda r: bearish_pass(pd.DataFrame([r]), horizon=horizon), axis=1)
    return pd.DataFrame(
        [{"hypothesis": name, "horizon": horizon, "baseline": baseline, "groups": len(rows), "passes": int(rows["pass"].sum())}]
    )
