# Daily Incremental Implementation

This document describes how to run the deceleration system as a daily feature
build rather than as a full validation run.

## Goal

Daily production should refresh only the artifacts needed by downstream regime
and position-sizing models:

- `data/decel_states.parquet`
- `data/group_breadth.parquet`
- `features/h1_asymmetry_feature.parquet`
- `features/h3_watchout_daily.parquet`
- optionally `features/h2b_breakdown_screen.parquet`

Do not run the full validation CLI daily unless you are intentionally
regenerating research reports. The validation path runs H2/H3 event studies,
bootstraps, baselines, and report writing; those are not needed for daily
inference.

## Inputs

Required:

- Daily S&P 900 indicator parquet with at least OHLCV and the precomputed
  Theil-Sen/trend columns. Current default:
  `/mnt/h/results_indicators__test_2_indicators__at__2026-03-25.gzip`.
- Point-in-time S&P 900 membership flag column: `s_p_900_current_past == 1`.

Optional:

- S2 state data for validation and plotting:
  - DB table: `s2_overlay_state`
  - or parquet override: `--s2-states-path`
- SPY/RSP price data for plotting:
  - DB table: `pricehistory`
  - or parquet override via `--prices-input`

## Daily Command Sequence

Run from the repo root:

```bash
cd /home/denys/momentum_detailed
```

Refresh state and group breadth artifacts:

```bash
python -m decel.build_states \
  --start 2000-01-01 \
  --input /mnt/h/results_indicators__test_2_indicators__at__2026-03-25.gzip \
  --output-dir .
```

Extract H1 ticker-date features:

```bash
python -m decel.extract h1-feature \
  --states-input ./data/decel_states.parquet \
  --output ./features/h1_asymmetry_feature.parquet
```

Extract H3 group watchout features:

```bash
python -m decel.extract h3-watchout \
  --breadth-input ./data/group_breadth.parquet \
  --output ./features/h3_watchout_daily.parquet \
  --levels overall sector industry
```

Optional H2B short-horizon breakdown-bounce screen:

```bash
python -m decel.extract h2b-screen \
  --states-input ./data/decel_states.parquet \
  --output ./features/h2b_breakdown_screen.parquet \
  --max-event-age-days 5
```

Optional plot refresh:

```bash
python -m decel.plot spy-rsp \
  --output ./plots/spy_rsp_decel_overlay.html \
  --start 2000-01-01
```

## Artifact Contracts

### `data/decel_states.parquet`

One row per S&P 900 ticker per trading date. This is the upstream state artifact
used by all ticker-level extracts.

Important columns:

- `date`
- `ticker`
- `sector`
- `industry`
- `ts_asymmetry`
- `state`
- `state_label`
- `state_feature_mode`

The file is large and intentionally ignored by git.

### `data/group_breadth.parquet`

One row per date/group for each group level:

- `overall`
- `sector`
- `industry`

Important columns:

- `date`
- `level`
- `group`
- `n_tickers`
- `pct_state_ge2`
- `pct_state_ge2_trailing80`
- `pct_asymmetry`
- `pct_asymmetry_trailing50`
- `watchout`

### `features/h1_asymmetry_feature.parquet`

One row per ticker/date. This is intended for regime classifier or
position-sizing joins.

Columns:

- `date`
- `ticker`
- `h1_asymmetry`
- `h1_asymmetry_z_60`

### `features/h3_watchout_daily.parquet`

Daily group feature for the regime composite.

Columns:

- `date`
- `level`
- `group`
- `n_tickers`
- `pct_state_ge2`
- `pct_state_ge2_trailing80`
- `pct_asymmetry`
- `pct_asymmetry_trailing50`
- `watchout`

Use the `overall` / `S&P 900` row as the broad-market composite input. Sector
and industry rows can be joined to sector/industry sleeves or used as
cross-sectional context.

### `features/h2b_breakdown_screen.parquet`

Optional stock-day screen for execution research. With
`--max-event-age-days 5`, the file emits event age `0..4` for every state
`2/3 -> 4` breakdown where those rows exist.

Columns:

- `date`
- `ticker`
- `sector`
- `industry`
- `breakdown_date`
- `h2b_event_age_days`
- `h2b_breakdown_screen`
- `state`
- `state_label`

If this edge is not worth trading after execution-cost testing, skip the command
entirely.

## Incremental Window Guidance

The current implementation recomputes from the requested `--start` date and is
safe for daily use. A true append-only incremental build is possible, but it
must preserve enough history for rolling features and state hysteresis.

Minimum warmup requirements:

- `ema125`: at least 125 bars
- rolling slopes and deltas: at least 20 bars
- `r2_60`, `efficiency_ratio_60`: at least 60 bars
- trailing percentile thresholds: at least 252 bars
- group breadth trailing thresholds: at least 252 bars
- H2B screen: keep at least previous state row per ticker

Practical append strategy:

1. Read the existing `data/decel_states.parquet`.
2. Find the latest completed date.
3. Rebuild from `latest_date - 300 trading days` through the new input date.
4. Drop old rows from that overlap window in the existing artifact.
5. Append rebuilt rows and de-duplicate on `date, ticker`.
6. Recompute `group_breadth.parquet` for the same overlap window, then append
   and de-duplicate on `date, level, group`.

The 300-trading-day overlap covers the 252-day thresholds plus shorter rolling
features and avoids stale hysteresis state at the append boundary. If future
features use longer lookbacks, increase the overlap.

## Validation vs Daily Paths

Daily feature path:

```bash
python -m decel.build_states ...
python -m decel.extract h1-feature ...
python -m decel.extract h3-watchout ...
```

Full validation path:

```bash
python -m momentum_detailed.cli \
  --start 2000-01-01 \
  --input /mnt/h/results_indicators__test_2_indicators__at__2026-03-25.gzip \
  --output-dir .
```

Use full validation only when changing state logic, event definitions, baseline
logic, horizons, or report methodology.

## Downstream Join Keys

Ticker-level feature joins:

- `date`
- `ticker`

Group-level feature joins:

- market-level: `date`, `level = overall`, `group = S&P 900`
- sector-level: `date`, `level = sector`, `group = sector name`
- industry-level: `date`, `level = industry`, `group = industry name`

Normalize dates before joining. The repo writes normalized midnight timestamps
in parquet.

## Suggested Daily Checks

After state build:

```bash
python - <<'PY'
import pandas as pd
states = pd.read_parquet('data/decel_states.parquet', columns=['date', 'ticker', 'state'])
breadth = pd.read_parquet('data/group_breadth.parquet', columns=['date', 'level', 'group', 'watchout'])
print('states rows', len(states), 'dates', states.date.min(), states.date.max(), 'tickers', states.ticker.nunique())
print('breadth rows', len(breadth), 'dates', breadth.date.min(), breadth.date.max())
print('latest overall watchout')
print(breadth[(breadth.level == 'overall') & (breadth.group == 'S&P 900')].tail(1))
PY
```

Expected sanity bounds:

- `decel_states.parquet` has one row per ticker/date in the S&P 900 input.
- latest date equals the latest completed date in the upstream indicator file.
- `group_breadth.parquet` has overall, sector, and industry rows for the latest
  date.
- `h1_asymmetry_feature.parquet` has the same row count as `decel_states`.
- `h3_watchout_daily.parquet` has one row per date/group.
- `h2b_breakdown_screen.parquet`, if run, is much smaller than `decel_states`.

## Operational Notes

- `features/` and `plots/` are generated outputs and ignored by git.
- `data/decel_states.parquet` is ignored by git because it is large.
- Smaller research artifacts under `data/` are committed only when running a
  deliberate validation update.
- If the upstream parquet schema changes, run `python -m decel.build_states` on
  a small ticker subset first and inspect `data/decel_states.parquet`.
- If DB access is unavailable for plotting, use `--prices-input`.

