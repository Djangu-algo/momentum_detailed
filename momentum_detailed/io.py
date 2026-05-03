from __future__ import annotations

from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


BASE_COLUMNS = [
    "datetime",
    "symbol",
    "ticker",
    "sector",
    "industry",
    "s_p_900_current_past",
    "open",
    "high",
    "low",
    "close",
    "volume",
]

PRECOMPUTED_COLUMNS = [
    "slope",
    "lower_slope",
    "upper_slope",
    "ts_error",
    "ts_error_positive",
    "ts_error_negative",
    "ts_10_error_mean",
    "ts_10_error_var",
    "proportion_in_2_range",
    "efficiency_ratio_60",
    "return_t_20",
    "return_t_60",
    "return_t_125",
    "return_t_200",
    "pct_from_50d_ma",
    "pct_from_125d_ma",
    "pct_from_200d_ma",
    "above_50d_ma",
    "above_125d_ma",
    "above_200d_ma",
    "ma_20_above_50",
    "ma_50_above_200",
    "ma_bullish_aligned",
    "ma_bearish_aligned",
    "strong_uptrend",
    "moderate_uptrend",
    "strong_downtrend",
    "moderate_downtrend",
    "choppy",
    "rolling_30_max_drawdown",
    "rolling_60_max_drawdown",
    "rolling_90_max_drawdown",
    "in_drawdown_5pct",
    "in_drawdown_10pct",
    "in_drawdown_15pct",
    "in_drawdown_20pct",
    "rsi",
    "willr",
    "rsi_overbought",
    "rsi_oversold",
    "willr_overbought",
    "willr_oversold",
]


def load_sp900_bars(
    path: str | Path,
    start: str,
    end: str | None = None,
    tickers: list[str] | None = None,
) -> pd.DataFrame:
    """Load S&P 900 rows from the Parquet input with only required columns."""
    available = set(pq.ParquetFile(path).schema.names)
    columns = [c for c in [*BASE_COLUMNS, *PRECOMPUTED_COLUMNS] if c in available]
    filters: list[tuple[str, str, object]] = [("s_p_900_current_past", "=", 1)]
    start_ts = pd.Timestamp(start)
    filters.append(("datetime", ">=", start_ts.to_pydatetime()))
    if end is not None:
        filters.append(("datetime", "<=", pd.Timestamp(end).to_pydatetime()))

    table = pq.read_table(path, columns=columns, filters=filters)
    df = table.to_pandas(types_mapper=_types_mapper)
    if df.empty:
        return _empty_bars()

    df = df.rename(columns={"datetime": "date"})
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    df["ticker"] = df["ticker"].fillna(df["symbol"]).astype(str).str.upper()
    if tickers:
        wanted = {t.upper() for t in tickers}
        df = df.loc[df["ticker"].isin(wanted)].copy()

    for col in ["sector", "industry"]:
        df[col] = df[col].fillna("UNKNOWN").astype(str).replace("", "UNKNOWN")

    numeric = [
        c for c in ["open", "high", "low", "close", "volume", *PRECOMPUTED_COLUMNS]
        if c in df.columns
    ]
    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["date", "ticker", "open", "high", "low", "close"])
    df = df.loc[(df["close"] > 0) & (df["high"] > 0) & (df["low"] > 0)].copy()
    df = df.drop_duplicates(["ticker", "date"], keep="last")
    out_cols = ["date", "ticker", "sector", "industry", *numeric]
    out_cols = list(dict.fromkeys(out_cols))
    return df[out_cols].sort_values(
        ["ticker", "date"]
    ).reset_index(drop=True)


def _types_mapper(pa_type: pa.DataType) -> object | None:
    if pa.types.is_string(pa_type):
        return pd.StringDtype()
    return None


def _empty_bars() -> pd.DataFrame:
    return pd.DataFrame(
        columns=["date", "ticker", "sector", "industry", "open", "high", "low", "close", "volume"]
    )
