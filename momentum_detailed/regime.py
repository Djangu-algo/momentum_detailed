from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text


def normalize_date(series: pd.Series) -> pd.Series:
    dt = pd.to_datetime(series, errors="coerce")
    if getattr(dt.dt, "tz", None) is not None:
        dt = dt.dt.tz_localize(None)
    return dt.dt.normalize()


def make_engine(db_url: str):
    url = db_url
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return create_engine(url)


def load_s2_states(
    start: str,
    end: str | None,
    db_url: str,
    s2_states_path: str | Path | None = None,
) -> pd.DataFrame:
    if s2_states_path:
        raw = pd.read_parquet(s2_states_path)
    else:
        raw = _load_s2_from_db(start, end, db_url)
    return normalize_s2_states(raw)


def _load_s2_from_db(start: str, end: str | None, db_url: str) -> pd.DataFrame:
    query = """
        SELECT date, s1_regime, credit_stress_active, regime_unconfirmed, s2_allocation
        FROM s2_overlay_state
        WHERE date >= :start
          AND (:end_date IS NULL OR date <= :end_date)
        ORDER BY date
    """
    engine = make_engine(db_url)
    return pd.read_sql(text(query), engine, params={"start": start, "end_date": end})


def normalize_s2_states(raw: pd.DataFrame) -> pd.DataFrame:
    if raw is None or raw.empty:
        return pd.DataFrame(columns=["date", "s2_state"])
    df = raw.copy()
    if "date" not in df.columns:
        if "datetime" in df.columns:
            df = df.rename(columns={"datetime": "date"})
        else:
            raise ValueError("S2 states must contain a date or datetime column.")
    df["date"] = normalize_date(df["date"])

    if "s2_state" in df.columns:
        state = df["s2_state"]
    elif "selected_regime" in df.columns:
        state = df["selected_regime"]
    elif "s1_regime" in df.columns:
        state = df["s1_regime"]
    else:
        state = pd.Series("UNDEFINED", index=df.index)
    state = state.astype("string").str.upper().str.replace(" ", "_").str.replace("-", "_")
    state = state.replace({"NAN": pd.NA, "NONE": pd.NA, "HOLD_PREVIOUS": pd.NA})

    credit_col = _first_existing(df, ["credit_stress_active", "credit_stress", "s2_credit_stress"])
    unconfirmed_col = _first_existing(df, ["regime_unconfirmed", "s2_vol_shock"])
    credit_stress = df[credit_col].fillna(False).astype(bool) if credit_col else pd.Series(False, index=df.index)
    unconfirmed = df[unconfirmed_col].fillna(False).astype(bool) if unconfirmed_col else pd.Series(False, index=df.index)

    df["s2_state"] = np.select(
        [credit_stress, unconfirmed],
        ["RISK_OFF", "CAUTION"],
        default=state.fillna("UNDEFINED"),
    )
    df["s2_state"] = pd.Series(df["s2_state"], index=df.index).replace({"": "UNDEFINED"}).fillna("UNDEFINED")
    return df[["date", "s2_state"]].dropna(subset=["date"]).drop_duplicates("date", keep="last")


def _first_existing(df: pd.DataFrame, names: list[str]) -> str | None:
    for name in names:
        if name in df.columns:
            return name
    return None
