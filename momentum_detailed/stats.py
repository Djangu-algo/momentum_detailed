from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats


@dataclass(frozen=True)
class CompareResult:
    n_event: int
    n_baseline: int
    event_median: float
    baseline_median: float
    event_p05: float
    baseline_p05: float
    median_diff: float
    mean_diff: float
    ci_low_median: float
    ci_high_median: float
    ci_low_mean: float
    ci_high_mean: float
    mannwhitney_p: float
    ks_p: float


def compare_samples(
    event_values: pd.Series,
    baseline_values: pd.Series,
    bootstrap_samples: int,
    seed: int,
    baseline_sample_size: int = 5_000,
) -> CompareResult:
    a = event_values.dropna().to_numpy(dtype=float)
    b_full = baseline_values.dropna().to_numpy(dtype=float)
    if len(a) == 0 or len(b_full) == 0:
        nan = float("nan")
        return CompareResult(len(a), len(b_full), nan, nan, nan, nan, nan, nan, nan, nan, nan, nan, nan, nan)

    rng = np.random.default_rng(seed)
    if len(b_full) > baseline_sample_size:
        b = rng.choice(b_full, size=baseline_sample_size, replace=False)
    else:
        b = b_full

    mean_ci, median_ci = _bootstrap_diffs(a, b, bootstrap_samples, rng)
    mw = stats.mannwhitneyu(a, b, alternative="two-sided")
    ks = stats.ks_2samp(a, b, alternative="two-sided", mode="auto")
    return CompareResult(
        n_event=len(a),
        n_baseline=len(b_full),
        event_median=float(np.median(a)),
        baseline_median=float(np.median(b_full)),
        event_p05=float(np.percentile(a, 5)),
        baseline_p05=float(np.percentile(b_full, 5)),
        median_diff=float(np.median(a) - np.median(b_full)),
        mean_diff=float(a.mean() - b_full.mean()),
        ci_low_median=float(median_ci[0]),
        ci_high_median=float(median_ci[1]),
        ci_low_mean=float(mean_ci[0]),
        ci_high_mean=float(mean_ci[1]),
        mannwhitney_p=float(mw.pvalue),
        ks_p=float(ks.pvalue),
    )


def _bootstrap_diffs(
    a: np.ndarray,
    b: np.ndarray,
    samples: int,
    rng: np.random.Generator,
) -> tuple[tuple[float, float], tuple[float, float]]:
    mean_diffs = np.empty(samples, dtype=float)
    median_diffs = np.empty(samples, dtype=float)
    for i in range(samples):
        a_sample = rng.choice(a, size=len(a), replace=True)
        b_sample = rng.choice(b, size=len(b), replace=True)
        mean_diffs[i] = a_sample.mean() - b_sample.mean()
        median_diffs[i] = np.median(a_sample) - np.median(b_sample)
    return tuple(np.percentile(mean_diffs, [2.5, 97.5])), tuple(np.percentile(median_diffs, [2.5, 97.5]))


def date_matched_sample(
    all_returns: pd.DataFrame,
    event_dates: pd.Series,
    n: int = 5000,
    seed: int = 42,
) -> pd.DataFrame:
    pool = all_returns.dropna(subset=["date"]).copy().reset_index(drop=True)
    if pool.empty:
        return pool
    pool["_month"] = pool["date"].dt.month
    event_months = pd.to_datetime(event_dates.dropna()).dt.month
    if event_months.empty:
        return pool.iloc[0:0].drop(columns=["_month"])
    weights = event_months.value_counts(normalize=True)
    rng = np.random.default_rng(seed)
    picks = []
    for month, frac in weights.items():
        sub = pool.loc[pool["_month"] == month]
        if sub.empty:
            continue
        k = max(1, int(round(n * float(frac))))
        idx = rng.choice(sub.index.to_numpy(), size=k, replace=True)
        picks.append(pool.loc[idx])
    if not picks:
        return pool.iloc[0:0].drop(columns=["_month"])
    return pd.concat(picks, ignore_index=True).drop(columns=["_month"])


def event_study_table(
    events: pd.DataFrame,
    all_returns: pd.DataFrame,
    horizons: list[int],
    bootstrap_samples: int,
    seed: int,
    baseline_sample_size: int = 5_000,
    s2_states: pd.DataFrame | None = None,
) -> pd.DataFrame:
    matched = date_matched_sample(
        all_returns,
        events["date"],
        n=min(max(len(events) * 10, 1000), baseline_sample_size),
        seed=seed,
    )
    baselines = [("unconditional", all_returns), ("date_matched", matched)]
    if s2_states is not None and not s2_states.empty:
        ev_with_s2 = events.merge(s2_states, on="date", how="left")
        ret_with_s2 = all_returns.merge(s2_states, on="date", how="left")
        regime_weights = ev_with_s2["s2_state"].fillna("UNDEFINED").value_counts(normalize=True)
        regime_matched = sample_by_regime(ret_with_s2, regime_weights, baseline_sample_size, seed)
        baselines.append(("s2_matched", regime_matched))

    rows = []
    for horizon in horizons:
        col = f"fwd_logret_{horizon}d"
        if col not in events.columns or col not in all_returns.columns:
            continue
        for baseline_name, baseline in baselines:
            result = compare_samples(
                events[col],
                baseline[col],
                bootstrap_samples,
                seed + horizon,
                baseline_sample_size=baseline_sample_size,
            )
            rows.append({"horizon": horizon, "baseline": baseline_name, **result.__dict__})
    return pd.DataFrame(rows)


def sample_by_regime(
    all_returns: pd.DataFrame,
    regime_weights: pd.Series,
    n: int,
    seed: int = 42,
) -> pd.DataFrame:
    pool = all_returns.copy().reset_index(drop=True)
    if pool.empty or regime_weights.empty or "s2_state" not in pool.columns:
        return pool.iloc[0:0]
    pool["s2_state"] = pool["s2_state"].fillna("UNDEFINED")
    rng = np.random.default_rng(seed)
    picks = []
    for regime, frac in regime_weights.items():
        sub = pool.loc[pool["s2_state"] == regime]
        if sub.empty:
            continue
        k = max(1, int(round(n * float(frac))))
        idx = rng.choice(sub.index.to_numpy(), size=k, replace=True)
        picks.append(pool.loc[idx])
    if not picks:
        return pool.iloc[0:0]
    return pd.concat(picks, ignore_index=True)


def bearish_pass(table: pd.DataFrame, horizon: int = 20) -> bool:
    if table is None or table.empty:
        return False
    row = table[(table["horizon"] == horizon) & (table["baseline"] == "unconditional")]
    if row.empty:
        return False
    r = row.iloc[0]
    return bool(
        pd.notna(r["median_diff"])
        and r["median_diff"] < 0
        and pd.notna(r["ci_high_median"])
        and r["ci_high_median"] < 0
        and r["event_p05"] < r["baseline_p05"]
    )
