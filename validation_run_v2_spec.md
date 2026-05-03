# Validation Run v2 Spec

Second pass of the deceleration validation. Three changes vs. v1: a new breakdown event for H2, extended forward-return horizons, and an S2-regime-matched baseline. Tightens the test where v1 was uninformative; defers external macro conditioning to a later run.

## Summary of changes vs. v1

| Area               | v1                                  | v2                                                                |
| ------------------ | ----------------------------------- | ----------------------------------------------------------------- |
| H2 event           | state 0/1 → 2/3 only                | **add** state 2/3 → 4 (BREAKDOWN); keep v1 events for compare     |
| Forward horizons   | [1, 3, 5, 10, 20]                   | **[1, 3, 5, 10, 20, 60, 125]**                                    |
| H2/H3 baselines    | unconditional + date-matched        | **add** S2-regime-matched (per-day S2 state passed in)            |
| State-3 gating     | requires `above_long_ma`            | **sensitivity variant**: drop the gate; rerun H2 entry            |
| Macro conditioning | none                                | deferred — see §6                                                 |

Everything else stays: pass rule (`median_diff < 0` ∧ `ci_high_median < 0` ∧ `event_p05 < baseline_p05`), bootstrap config, group levels.

---

## 1. New H2 event: state 2/3 → 4 (BREAKDOWN)

The v1 H2 event tested whether names entering state 2/3 from 0/1 had weaker forward returns. They don't, because state 2 and state 3 are by construction *still bullish-context* (slope > 0 in state 2; above 125dMA in state 3). The v1 event is asking whether mean-reversion candidates revert. Empirically, they continue grinding higher.

The v2 event tests the actual breakdown: a confirmed transition from state 2 or 3 into state 4 (BROKEN). State 4 requires `~above_long_ma`, so this is the moment a decelerating name loses its long-term trend support.

### Event definition

```python
# events.py — generalize state_entry_events to support both calls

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
        return pd.DataFrame(columns=[
            "date", "ticker", "sector", "industry", "state", "state_label", "event_type"
        ])
    out = pd.concat(rows, ignore_index=True)
    out["event_type"] = event_type
    return out
```

### CLI orchestration

Run both event types through the existing event-study pipeline:

```python
# cli.py — replace single h2_events call with two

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

h2a_tables = _run_h2_by_group(h2a_events, ticker_returns, cfg)
h2b_tables = _run_h2_by_group(h2b_events, ticker_returns, cfg)
```

### Expected event volume (sanity bound)

v1 H2 produced 77,070 events across 26 years and 2,123 tickers. State 4 is by construction a smaller set than state 2/3 — most decelerations don't progress to a long-MA breach within the hysteresis window, and many names skip past 4 quickly. Order-of-magnitude expectation: 15k–35k v2 H2B events. Below ~5k → check the event detection, hysteresis path may be eating transitions.

### Reports

Two separate H2 reports plus a side-by-side comparison:

- `H2A_state_entry_forward_returns.md` — same content as v1's `H2_state_entry_forward_returns.md` (rename for clarity)
- `H2B_state_breakdown_forward_returns.md` — new
- `H2_compare_entry_vs_breakdown.md` — overall S&P 900 row from each, side-by-side at every horizon, plus pass-grid at horizons 20 / 60 / 125

Artifact filenames: `data/h2a_events.parquet`, `data/h2a_event_study.parquet`, `data/h2b_events.parquet`, `data/h2b_event_study.parquet`.

---

## 2. Extended horizons: 60d and 125d

```python
# config.py
HORIZONS = [1, 3, 5, 10, 20, 60, 125]
```

### Implications

- `add_forward_returns()` already loops over horizons; no logic change.
- Last 125 bars per ticker have NaN `fwd_logret_125d`. Bootstrap and event-study aggregation already drop NaN, so this is fine.
- `attach_event_forward_returns` cols expand automatically.
- `_write_artifacts` state column list needs the two new `fwd_logret_*d` columns added.
- `bearish_pass(table, horizon=...)` is parametric — reusable as-is.
- `_summary_pass_rate` needs to be called for additional horizons in `write_summary`. Suggest reporting passes at 20d, 60d, and 125d in the summary table, with 20d as the historical anchor.

### Why these horizons

If deceleration is a slow-burn regime indicator rather than a 1–4 week momentum signal, the H2/H3 effect should appear at multi-month horizons. The kinematic asymmetry result from H1 (~7d median lead between high-slope and close-slope rollover) is consistent with deceleration being a late-cycle signal where the realized return penalty takes weeks-to-months to compound, not days. v1 tested the wrong scale for that mechanism.

### Edge case: `event_study_table` baseline pool

`event_study_table` calls `date_matched_sample(..., n=min(max(len(events) * 10, 1000), baseline_sample_size))`. With longer horizons the baseline still draws from `all_returns`, which has the new `fwd_logret_60d` and `fwd_logret_125d` columns added by `add_forward_returns`. The horizon loop in `event_study_table` skips columns not present in both events and baseline, so missing cols self-handle. No change needed unless we want different baseline_sample_size at long horizons (probably not — 5k is fine).

---

## 3. S2-regime-matched baseline

v1 used `unconditional` (random ticker-day) and `date_matched` (month-of-year) baselines. The month match is near-uniform; the unconditional pool conflates regime with signal. A regime-matched baseline asks the sharper question: *given the market is in S2 state X, do tickers that just decelerated underperform other tickers in state X?*

### Wiring

S2 produces a per-date regime label (RISK_ON / CAUTION / RISK_OFF / RECOVERY). Pass it into the validation pipeline as a parquet keyed on date.

```python
# new CLI arg
parser.add_argument("--s2-states-path", default=None,
                    help="Parquet with columns [date, s2_state]; enables regime-matched baseline.")
```

```python
# stats.py — extend event_study_table

def event_study_table(
    events: pd.DataFrame,
    all_returns: pd.DataFrame,
    horizons: list[int],
    bootstrap_samples: int,
    seed: int,
    baseline_sample_size: int = 5_000,
    s2_states: pd.DataFrame | None = None,   # cols: date, s2_state
) -> pd.DataFrame:
    ...
    baselines = [("unconditional", all_returns), ("date_matched", matched)]
    if s2_states is not None:
        ev_with_s2 = events.merge(s2_states, on="date", how="left")
        ret_with_s2 = all_returns.merge(s2_states, on="date", how="left")
        # regime distribution of events
        regime_weights = ev_with_s2["s2_state"].value_counts(normalize=True)
        # sample baseline matching that distribution
        regime_matched = _sample_by_regime(ret_with_s2, regime_weights, baseline_sample_size, seed)
        baselines.append(("s2_matched", regime_matched))
    ...
```

The `_sample_by_regime` helper mirrors `date_matched_sample`'s month-weighting structure but on the s2_state column.

### What this changes in the pass test

Three baselines per (level, group, horizon) row instead of two. Pass criterion still uses `unconditional` as the headline (for continuity with v1) but report `s2_matched` results in the same long-form table. If the v1 H3 left-tail signal is genuinely tail-conditional on regime, the s2_matched diff should be smaller than the unconditional diff for `RISK_ON`-heavy events and larger for `CAUTION`/`RISK_OFF`-heavy events.

### Output column

Add a `baseline = "s2_matched"` block to `H2A`, `H2B`, and `H3` long-form tables. Pass-grid in reports stays on `unconditional` to keep the comparison to v1 clean.

---

## 4. Sensitivity variant: drop `above_long_ma` in state 3

Optional second run, same v2 pipeline:

```python
# states.py — variant flag

def raw_precomputed_ts_state(
    group: pd.DataFrame,
    state3_require_above_long_ma: bool = True,
) -> pd.Series:
    ...
    if state3_require_above_long_ma:
        state3 = above_long_ma & (slope_weakening | (group["ts_slope_norm"] < 0)) & _short_return_weak(group)
    else:
        state3 = (slope_weakening | (group["ts_slope_norm"] < 0)) & _short_return_weak(group)
    state4 = ~above_long_ma if state3_require_above_long_ma else (group["d_close"] < -0.05)
    ...
```

If the state-3 gate is the reason H2A finds nothing (uptrending names rolling over but still trend-supported don't break), dropping the gate should make state 3 fire earlier and capture more genuine deceleration. The risk is conflating state 3 with state 4.

Run this only if the primary v2 run (with the gate intact) still produces no H2A signal. Otherwise it's data-dredging.

---

## 5. Acceptance for v2

What "v2 worked" looks like:

| Result                                                                | Read                                                                          |
| --------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| H2B passes overall + ≥3 sectors at 60d                                | Breakdown event has signal that the entry event didn't. Wire to per-name use. |
| H3 overall passes at 60d under unconditional, more groups under s2_matched | Breadth watchout is a regime-conditional tail flag. Use as size penalty.      |
| H2A still no-passes; H2B passes at 60d/125d                          | State 2/3 entry confirmed as non-signal; only state 4 breach is actionable.   |
| Both H2A and H2B fail at all horizons                                 | Per-name state machine offered no usable directional signal. Retire it.      |
| H3 left-tail gap survives s2_matched baseline                         | Tail-risk content of breadth watchout is not just regime confound.            |

Headline pass count to report: H2A and H2B at horizons 20 / 60 / 125, all three baselines.

---

## 6. Deferred to a later iteration

External macro/credit conditioning. The v1 H3 watchout misses fast crashes (only 2 flips during COVID, both post-bottom) and false-positives in mid-cycle pauses (2004, 2005, 2013, 2017, 2024). Both failure modes are the known signature of pure-equity breadth divergence signals — they need credit/macro state to be useful.

Specific data series to consider when this gets revisited:

- **Credit spreads**: HY OAS (BAML H0A0), IG OAS (BAML C0A0), HY−IG differential. Most direct macro signal for risk-off conditions; should turn before equity breadth in slow regimes and *with* equity in fast crashes (improves COVID detection).
- **Term structure**: 10y–3m, 10y–2y. Lead time on real economy regime, not directly on equity drawdown but useful as a slow filter.
- **Financial conditions**: Chicago Fed NFCI, Goldman FCI. Composite, lower noise.
- **Volatility regime**: VIX level vs. VIX trailing percentile, MOVE for rates vol. Not strictly macro but a regime conditioner.
- **Realized cross-asset correlation**: SPY-TLT, SPY-DXY. Spike in correlation → systemic risk-off.

Integration model when this happens: not as a separate hypothesis but as an additional baseline (`macro_matched`) and as a gate on H3 watchout (`watchout AND credit_stress`). That converts the H3 result from a noisy standalone signal into a regime-conditional one, which is where it should live operationally.

Out of scope for v2.

---

## 7. Implementation checklist

- [ ] `config.py`: extend `HORIZONS` to `[1, 3, 5, 10, 20, 60, 125]`
- [ ] `events.py`: generalize `state_entry_events` signature (target/source/event_type params); existing v1 call site keeps current defaults
- [ ] `cli.py`: instantiate H2A and H2B event sets; pipe both through `_run_h2_by_group`; add `--s2-states-path` CLI arg
- [ ] `stats.py`: extend `event_study_table` to accept optional `s2_states`; add `_sample_by_regime` helper
- [ ] `reports.py`: add `write_h2a_report`, `write_h2b_report`, `write_h2_compare_report`; update pass-grid columns to include 20d / 60d / 125d
- [ ] `cli.py::_write_artifacts`: add new `fwd_logret_60d`, `fwd_logret_125d` to `state_cols`; write `h2a_*` and `h2b_*` parquets
- [ ] Smoke run on a 50-ticker subset before the full run; verify event volumes and that bootstrap CI doesn't blow up at 125d (long horizon → fewer non-NaN rows per group)
- [ ] Full run; archive `validation_summary.md` as `validation_summary_v2.md`

Estimated runtime impact vs. v1: +30–50%. Two new event sets each go through the full event-study pipeline (the dominant cost), and the s2_matched baseline adds one more compare per row. The 60d/125d additions are cheap (vectorized shift). Total wall time on the full 5.93M-row dataset should still fit in the same overnight window.
