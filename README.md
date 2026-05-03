# Momentum Deceleration Detail

Ticker-level S&P 900 momentum deceleration research. This repo adapts the
`/home/denys/momentum_deceleration` hypotheses from SPY/sectors to individual
S&P 900 constituents, then reports the results by:

- overall S&P 900
- sector
- industry

The core idea is that many individual tickers can lose momentum before the
market or a group rolls over.

## Input

Default input:

```bash
/mnt/h/results_indicators__test_2_indicators__at__2026-03-25.gzip
```

Despite the suffix, this file is Parquet. The CLI reads only the columns needed
for the study and filters to `s_p_900_current_past == 1`.

## Hypotheses

`H1`: asymmetric degradation lead time. For each ticker, when the upper-envelope
Theil-Sen slope delta crosses below zero, does the central Theil-Sen slope delta
follow within 60 trading days? If those precomputed columns are unavailable, the
repo falls back to the original EMA-distance high/close slope test. Reports
aggregate the per-ticker lead distributions by group.

`H2A`: ticker state-entry forward returns. For each ticker, deterioration from
state 0/1 into state 2/3 is an event. This preserves the v1 event.

`H2B`: ticker breakdown forward returns. For each ticker, transition from state
2/3 into state 4 is an event. This tests whether the actual loss of long-term
trend support carries the signal that H2A did not.

H2A/H2B events are pooled within sector, industry, and overall, then compared
with unconditional, month-matched, and S2-regime-matched baseline forward
returns.

`H3`: group deceleration-breadth watchout. A group-level watchout flips true
when the fraction of tickers in state >= 2 is above its trailing 80th percentile
and the fraction with positive asymmetry is above its trailing median. The test
compares equal-weight group forward returns after watchout flips to baseline
group returns.

The old repo's S1/S2 regime-conditioned H4 is intentionally omitted here
because the Parquet input does not contain those regime features.

## Per-Ticker Features

The loader pulls OHLCV plus the useful precomputed indicator columns from the
Parquet file. The state machine prefers the precomputed Theil-Sen feature path
when these columns are available.

Raw precomputed columns used:

- `slope`, `upper_slope`, `lower_slope`
- `ts_error`, `ts_error_positive`, `ts_error_negative`
- `ts_10_error_mean`, `ts_10_error_var`, `proportion_in_2_range`
- `efficiency_ratio_60`
- `return_t_20`, `return_t_60`, `return_t_125`, `return_t_200`
- `pct_from_50d_ma`, `pct_from_125d_ma`, `pct_from_200d_ma`
- `above_50d_ma`, `above_125d_ma`, `above_200d_ma`
- `ma_20_above_50`, `ma_50_above_200`, `ma_bullish_aligned`, `ma_bearish_aligned`
- `strong_uptrend`, `moderate_uptrend`, `strong_downtrend`, `moderate_downtrend`, `choppy`
- `rolling_30_max_drawdown`, `rolling_60_max_drawdown`, `rolling_90_max_drawdown`
- `in_drawdown_5pct`, `in_drawdown_10pct`, `in_drawdown_15pct`, `in_drawdown_20pct`
- `rsi`, `willr`, `rsi_overbought`, `rsi_oversold`, `willr_overbought`, `willr_oversold`

Derived per-ticker columns used in state logic:

- `ts_slope_norm = slope / close`
- `ts_upper_slope_norm = upper_slope / close`
- `ts_lower_slope_norm = lower_slope / close`
- `ts_slope_delta_20 = ts_slope_norm - ts_slope_norm.shift(20)`
- `ts_upper_slope_delta_20 = ts_upper_slope_norm - ts_upper_slope_norm.shift(20)`
- `ts_asymmetry = ts_slope_delta_20 - ts_upper_slope_delta_20`
- trailing percentile thresholds for `efficiency_ratio_60`, `ts_10_error_var`, and `proportion_in_2_range`

The older EMA-distance features (`ema125`, `d_close`, `d_high`,
`slope_d_close_20`, `slope_d_high_20`, `asymmetry`, `er_60`, `r2_60`) are still
computed as a fallback and for comparison in the artifacts.

## Run

Install:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
```

Smoke run on a small ticker subset:

```bash
python -m momentum_detailed.cli \
  --start 2020-01-01 \
  --end 2021-12-31 \
  --tickers A AAPL MSFT XOM JPM \
  --bootstrap-samples 100 \
  --output-dir /tmp/momentum_detailed_smoke
```

Full run:

```bash
python -m momentum_detailed.cli \
  --start 2000-01-01 \
  --input /mnt/h/results_indicators__test_2_indicators__at__2026-03-25.gzip \
  --output-dir .
```

By default the CLI loads S2 states from the local Postgres table
`s2_overlay_state` using `REGIME_DB_URL` or the repo default DB URL. To use a
frozen S2 parquet instead:

```bash
python -m momentum_detailed.cli \
  --start 2000-01-01 \
  --input /mnt/h/results_indicators__test_2_indicators__at__2026-03-25.gzip \
  --s2-states-path /home/denys/model_regimes_s/daily_regime_output_2026-03-25/s2_regime_history.parquet \
  --output-dir .
```

Useful options:

| Option | Default | Notes |
| --- | --- | --- |
| `--bootstrap-samples` | `1000` | Bootstrap samples for event-vs-baseline CIs. |
| `--baseline-sample-size` | `5000` | Large baselines are sampled for bootstrap and rank tests, while full baseline counts and medians are still reported. Raise this for slower, tighter inference. |
| `--asymmetry-mode` | `semantic` | Positive asymmetry means highs are degrading faster than closes. |
| `--tickers` | none | Optional subset, useful for smoke runs. |
| `--s2-states-path` | none | Optional S2 parquet override. Without it, S2 states are loaded from DB. |
| `--db-url` | `REGIME_DB_URL` or repo default | DB URL used for S2 state loading. |

## Outputs

Reports:

- `reports/validation_summary.md`
- `reports/validation_summary_v2.md`
- `reports/H1_asymmetry_lead_time.md`
- `reports/H2A_state_entry_forward_returns.md`
- `reports/H2B_state_breakdown_forward_returns.md`
- `reports/H2_compare_entry_vs_breakdown.md`
- `reports/H3_group_breadth_watchout.md`

Artifacts:

- `data/decel_states.parquet`
- `data/group_breadth.parquet`
- `data/h1_per_ticker.parquet`
- `data/h1_by_group.parquet`
- `data/h2a_events.parquet`
- `data/h2a_event_study.parquet`
- `data/h2b_events.parquet`
- `data/h2b_event_study.parquet`
- `data/h3_group_watchout_events.parquet`
- `data/h3_group_watchout_event_study.parquet`
- `data/s2_states.parquet`

## Production Feature Extracts

The validation reports are research outputs. The regime classifier and daily
position-sizing path should consume compact feature extracts built from
`data/decel_states.parquet` and `data/group_breadth.parquet`.

Finding 1: one row per ticker per date with four columns:
`date`, `ticker`, `h1_asymmetry`, `h1_asymmetry_z_60`.

```bash
python -m decel.extract h1-feature \
  --states-input ./data/decel_states.parquet \
  --output ./features/h1_asymmetry_feature.parquet
```

Finding 2: daily group watchout flags for the regime composite. Load this into
the regime composite and use `watchout` as one input alongside the existing
four-state regime output and credit features.

```bash
python -m decel.extract h3-watchout \
  --breadth-input ./data/group_breadth.parquet \
  --output ./features/h3_watchout_daily.parquet \
  --levels overall sector industry
```

Finding 3: optional breakdown-bounce stock-day universe. This emits the event
day plus the next `max_event_age_days - 1` trading rows for each state 2/3 -> 4
breakdown. With `--max-event-age-days 5`, expect roughly five stock-days per
entry event.

```bash
python -m decel.extract h2b-screen \
  --states-input ./data/decel_states.parquet \
  --output ./features/h2b_breakdown_screen.parquet \
  --max-event-age-days 5
```

Generated feature files are ignored by git under `features/`.

## Daily State Refresh

For ongoing updates, you do not need the full validation event-study/reporting
path. Refresh only the upstream artifacts needed by extraction:

```bash
python -m decel.build_states \
  --start 2000-01-01 \
  --input /mnt/h/results_indicators__test_2_indicators__at__2026-03-25.gzip \
  --output-dir .
```

This writes only:

- `data/decel_states.parquet`
- `data/group_breadth.parquet`

The daily extract commands can then run against those two files.

Detailed operational guidance is in
`docs/daily_incremental_implementation.md`.

## Plots

Generate an interactive SPY/RSP overlay with shaded deceleration outputs:

```bash
python -m decel.plot spy-rsp \
  --output ./plots/spy_rsp_decel_overlay.html \
  --start 2000-01-01
```

By default this loads SPY/RSP prices from the local `pricehistory` DB table and
overlays:

- red shading: H3 overall S&P 900 watchout windows
- orange shading: high H2B breakdown-pressure windows
- S2 state shading: risk-off, caution, and recovery regimes when `data/s2_states.parquet` exists
- line overlays: normalized SPY/RSP price and S&P 900 `pct_state_ge2`

All lines, bars, and shaded overlays are regular Plotly legend traces, so they
can be switched on/off by clicking the legend.

Use `--prices-input` with a parquet containing `date`/`datetime`,
`ticker`/`symbol`, and `close` to avoid DB loading.

## Tests

```bash
pytest -q
```
