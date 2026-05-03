from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq


H1_OUTPUT_COLUMNS = ["date", "ticker", "h1_asymmetry", "h1_asymmetry_z_60"]

H3_OUTPUT_COLUMNS = [
    "date",
    "level",
    "group",
    "n_tickers",
    "pct_state_ge2",
    "pct_state_ge2_trailing80",
    "pct_asymmetry",
    "pct_asymmetry_trailing50",
    "watchout",
]

H2B_OUTPUT_COLUMNS = [
    "date",
    "ticker",
    "sector",
    "industry",
    "breakdown_date",
    "h2b_event_age_days",
    "h2b_breakdown_screen",
    "state",
    "state_label",
]


def extract_h1_features(states: pd.DataFrame) -> pd.DataFrame:
    """One row per ticker-date with two H1 asymmetry features plus join keys."""
    asym_col = _first_existing(states, ["ts_asymmetry", "asymmetry"])
    if asym_col is None:
        raise ValueError("states input must contain ts_asymmetry or asymmetry.")
    needed = ["date", "ticker", asym_col]
    missing = [c for c in needed if c not in states.columns]
    if missing:
        raise ValueError(f"states input missing required columns: {missing}")

    df = states[needed].copy()
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    df = df.sort_values(["ticker", "date"])
    df["h1_asymmetry"] = pd.to_numeric(df[asym_col], errors="coerce")
    roll = df.groupby("ticker", sort=False)["h1_asymmetry"].rolling(60, min_periods=20)
    mean = roll.mean().reset_index(level=0, drop=True)
    std = roll.std().reset_index(level=0, drop=True)
    df["h1_asymmetry_z_60"] = (df["h1_asymmetry"] - mean) / std.replace(0, np.nan)
    return df[H1_OUTPUT_COLUMNS].reset_index(drop=True)


def extract_h3_watchout(breadth: pd.DataFrame, levels: list[str] | None = None) -> pd.DataFrame:
    """Daily group watchout feature for regime composite ingestion."""
    df = breadth.copy()
    if levels:
        df = df.loc[df["level"].isin(levels)].copy()
    missing = [c for c in H3_OUTPUT_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"breadth input missing required columns: {missing}")
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    df["watchout"] = df["watchout"].fillna(False).astype(bool)
    return df[H3_OUTPUT_COLUMNS].sort_values(["level", "group", "date"]).reset_index(drop=True)


def extract_h2b_screen(states: pd.DataFrame, max_event_age_days: int = 5) -> pd.DataFrame:
    """Stock-days in the post-breakdown screen window.

    `max_event_age_days=5` emits five rows per qualifying event when data exists:
    event day plus ages 1, 2, 3, and 4.
    """
    required = ["date", "ticker", "sector", "industry", "state", "state_label"]
    missing = [c for c in required if c not in states.columns]
    if missing:
        raise ValueError(f"states input missing required columns: {missing}")
    if max_event_age_days < 1:
        raise ValueError("--max-event-age-days must be >= 1")

    frames = []
    for _, group in states[required].sort_values(["ticker", "date"]).groupby("ticker", sort=False):
        g = group.copy().reset_index(drop=True)
        entry = g["state"].eq(4) & g["state"].shift(1).isin([2, 3])
        entry_dates = pd.Series(pd.NaT, index=g.index, dtype="datetime64[ns]")
        entry_dates.loc[entry.fillna(False)] = pd.to_datetime(g.loc[entry.fillna(False), "date"]).values
        breakdown_date = entry_dates.ffill()
        entry_idx = pd.Series(np.where(entry.fillna(False), np.arange(len(g)), np.nan), index=g.index).ffill()
        age = pd.Series(np.arange(len(g)), index=g.index) - entry_idx
        in_window = age.ge(0) & age.lt(max_event_age_days)
        out = g.loc[in_window].copy()
        if out.empty:
            continue
        out["breakdown_date"] = breakdown_date.loc[in_window].values
        out["h2b_event_age_days"] = age.loc[in_window].astype("int16").values
        out["h2b_breakdown_screen"] = True
        frames.append(out[H2B_OUTPUT_COLUMNS])

    if not frames:
        return pd.DataFrame(columns=H2B_OUTPUT_COLUMNS)
    out = pd.concat(frames, ignore_index=True)
    out["date"] = pd.to_datetime(out["date"]).dt.normalize()
    return out.sort_values(["date", "ticker"]).reset_index(drop=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract production-facing deceleration features.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("h1-feature", help="Per-ticker H1 asymmetry feature for regime/position sizing models.")
    p1.add_argument("--states-input", default="./data/decel_states.parquet")
    p1.add_argument("--output", default="./features/h1_asymmetry_feature.parquet")

    p3 = sub.add_parser("h3-watchout", help="Daily group watchout flag for the regime composite.")
    p3.add_argument("--breadth-input", default="./data/group_breadth.parquet")
    p3.add_argument("--output", default="./features/h3_watchout_daily.parquet")
    p3.add_argument("--levels", nargs="*", default=["overall", "sector", "industry"])

    p2b = sub.add_parser("h2b-screen", help="Optional breakdown-bounce screen stock-day universe.")
    p2b.add_argument("--states-input", default="./data/decel_states.parquet")
    p2b.add_argument("--output", default="./features/h2b_breakdown_screen.parquet")
    p2b.add_argument("--max-event-age-days", type=int, default=5)

    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)

    if args.cmd == "h1-feature":
        states = _read_parquet_columns(
            args.states_input,
            ["date", "ticker", "ts_asymmetry", "asymmetry"],
        )
        out = extract_h1_features(states)
    elif args.cmd == "h3-watchout":
        breadth = _read_parquet_columns(args.breadth_input, H3_OUTPUT_COLUMNS)
        out = extract_h3_watchout(breadth, args.levels)
    elif args.cmd == "h2b-screen":
        states = _read_parquet_columns(
            args.states_input,
            ["date", "ticker", "sector", "industry", "state", "state_label"],
        )
        out = extract_h2b_screen(states, args.max_event_age_days)
    else:
        raise ValueError(f"Unknown command: {args.cmd}")

    out.to_parquet(output, index=False, compression="zstd")
    print(f"Wrote {len(out):,} rows to {output}")


def _read_parquet_columns(path: str | Path, desired: list[str]) -> pd.DataFrame:
    available = set(pq.ParquetFile(path).schema.names)
    columns = [c for c in desired if c in available]
    missing_required = [c for c in desired if c not in available and c not in {"ts_asymmetry", "asymmetry"}]
    if missing_required:
        raise ValueError(f"{path} missing required columns: {missing_required}")
    return pd.read_parquet(path, columns=columns)


def _first_existing(df: pd.DataFrame, names: list[str]) -> str | None:
    for name in names:
        if name in df.columns:
            return name
    return None


if __name__ == "__main__":
    main()

