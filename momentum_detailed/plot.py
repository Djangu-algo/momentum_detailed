from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from sqlalchemy import bindparam, text

from .config import DEFAULT_DB_URL
from .regime import make_engine


DEFAULT_COLORS = {
    "h3_watchout": "rgba(220, 38, 38, 0.18)",
    "h2b_pressure": "rgba(245, 158, 11, 0.18)",
    "s2_risk_off": "rgba(127, 29, 29, 0.14)",
    "s2_caution": "rgba(202, 138, 4, 0.12)",
    "s2_recovery": "rgba(22, 163, 74, 0.09)",
}


def load_prices_from_db(
    db_url: str,
    tickers: list[str],
    start: str,
    end: str | None,
) -> pd.DataFrame:
    query = text(
        """
        SELECT datetime::date AS date, symbol AS ticker, close
        FROM pricehistory
        WHERE symbol IN :symbols
          AND datetime::date >= :start
          AND (:end_date IS NULL OR datetime::date <= :end_date)
        ORDER BY symbol, datetime
        """
    ).bindparams(bindparam("symbols", expanding=True))
    engine = make_engine(db_url)
    df = pd.read_sql(query, engine, params={"symbols": tickers, "start": start, "end_date": end})
    return _clean_prices(df, tickers)


def load_prices_from_parquet(path: str | Path, tickers: list[str], start: str, end: str | None) -> pd.DataFrame:
    df = pd.read_parquet(path)
    if "date" not in df.columns:
        if "datetime" in df.columns:
            df = df.rename(columns={"datetime": "date"})
        else:
            raise ValueError("prices input must contain date or datetime.")
    if "ticker" not in df.columns:
        if "symbol" in df.columns:
            df = df.rename(columns={"symbol": "ticker"})
        else:
            raise ValueError("prices input must contain ticker or symbol.")
    if "close" not in df.columns:
        raise ValueError("prices input must contain close.")
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    df = df.loc[df["date"] >= pd.Timestamp(start)]
    if end is not None:
        df = df.loc[df["date"] <= pd.Timestamp(end)]
    df = df.loc[df["ticker"].isin(tickers)]
    return _clean_prices(df[["date", "ticker", "close"]], tickers)


def build_spy_rsp_overlay(
    prices: pd.DataFrame,
    breadth: pd.DataFrame,
    h2b_events: pd.DataFrame | None = None,
    s2_states: pd.DataFrame | None = None,
    title: str = "SPY/RSP Deceleration Overlay",
) -> go.Figure:
    price_wide = _normalized_price_wide(prices)
    if price_wide.empty:
        raise ValueError("No usable SPY/RSP prices loaded.")

    overall = _overall_breadth(breadth)
    pressure = (
        _h2b_pressure(h2b_events, price_wide.index)
        if h2b_events is not None and not h2b_events.empty else pd.DataFrame()
    )
    y0, y1 = _shade_y_bounds(price_wide)

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    if not overall.empty:
        _add_bool_shading(
            fig, overall["date"], overall["watchout"],
            DEFAULT_COLORS["h3_watchout"], "H3 watchout", y0, y1,
        )

    if not pressure.empty:
        _add_bool_shading(
            fig, pressure["date"], pressure["h2b_pressure_high"],
            DEFAULT_COLORS["h2b_pressure"], "H2B pressure high", y0, y1,
        )

    if s2_states is not None and not s2_states.empty:
        s2 = s2_states.copy()
        s2["date"] = pd.to_datetime(s2["date"]).dt.normalize()
        for state, color, label in [
            ("RISK_OFF", DEFAULT_COLORS["s2_risk_off"], "S2 risk off"),
            ("CAUTION", DEFAULT_COLORS["s2_caution"], "S2 caution"),
            ("RECOVERY", DEFAULT_COLORS["s2_recovery"], "S2 recovery"),
        ]:
            _add_bool_shading(fig, s2["date"], s2["s2_state"].eq(state), color, label, y0, y1)

    for ticker, color in [("SPY", "#111827"), ("RSP", "#2563eb")]:
        if ticker in price_wide.columns:
            fig.add_trace(
                go.Scatter(
                    x=price_wide.index,
                    y=price_wide[ticker],
                    mode="lines",
                    name=f"{ticker} normalized",
                    line=dict(color=color, width=2),
                ),
                secondary_y=False,
            )

    if not overall.empty:
        fig.add_trace(
            go.Scatter(
                x=overall["date"],
                y=overall["pct_state_ge2"],
                mode="lines",
                name="S&P 900 pct state >= 2",
                line=dict(color="#7c3aed", width=1.4),
            ),
            secondary_y=True,
        )

    if not pressure.empty:
        fig.add_trace(
            go.Bar(
                x=pressure["date"],
                y=pressure["h2b_breakdown_count"],
                name="H2B breakdown count",
                marker_color="rgba(245, 158, 11, 0.35)",
            ),
            secondary_y=True,
        )

    fig.update_layout(
        title=title,
        template="plotly_white",
        hovermode="x unified",
        barmode="overlay",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        margin=dict(l=60, r=60, t=80, b=50),
    )
    fig.update_yaxes(title_text="Normalized price, first date = 100", secondary_y=False)
    fig.update_yaxes(title_text="Breadth / event count", secondary_y=True, rangemode="tozero")
    fig.update_xaxes(title_text="Date")
    return fig


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plot deceleration overlays on SPY/RSP.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("spy-rsp", help="Interactive SPY/RSP chart with shaded deceleration outputs.")
    p.add_argument("--output", default="./plots/spy_rsp_decel_overlay.html")
    p.add_argument("--start", default="2000-01-01")
    p.add_argument("--end", default=None)
    p.add_argument("--db-url", default=DEFAULT_DB_URL)
    p.add_argument("--prices-input", default=None, help="Optional parquet with date/ticker/close. If omitted, DB pricehistory is used.")
    p.add_argument("--breadth-input", default="./data/group_breadth.parquet")
    p.add_argument("--h2b-events-input", default="./data/h2b_events.parquet")
    p.add_argument("--s2-states-input", default="./data/s2_states.parquet")
    p.add_argument("--tickers", nargs="*", default=["SPY", "RSP"])
    p.add_argument("--title", default="SPY/RSP Deceleration Overlay")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.cmd != "spy-rsp":
        raise ValueError(f"Unknown plot command: {args.cmd}")

    tickers = [t.upper() for t in args.tickers]
    if args.prices_input:
        prices = load_prices_from_parquet(args.prices_input, tickers, args.start, args.end)
    else:
        prices = load_prices_from_db(args.db_url, tickers, args.start, args.end)

    breadth = pd.read_parquet(args.breadth_input)
    h2b_events = _read_optional_parquet(args.h2b_events_input)
    s2_states = _read_optional_parquet(args.s2_states_input)
    fig = build_spy_rsp_overlay(prices, breadth, h2b_events, s2_states, title=args.title)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(output, include_plotlyjs="cdn")
    print(f"Wrote plot to {output}")


def _clean_prices(df: pd.DataFrame, tickers: list[str]) -> pd.DataFrame:
    out = df.copy()
    out["date"] = pd.to_datetime(out["date"]).dt.normalize()
    out["ticker"] = out["ticker"].astype(str).str.upper()
    out["close"] = pd.to_numeric(out["close"], errors="coerce")
    out = out.dropna(subset=["date", "ticker", "close"])
    out = out.loc[out["ticker"].isin(tickers) & (out["close"] > 0)]
    out = out.drop_duplicates(["date", "ticker"], keep="last").sort_values(["ticker", "date"])
    missing = sorted(set(tickers) - set(out["ticker"].unique()))
    if missing:
        raise ValueError(f"No prices found for: {missing}")
    return out.reset_index(drop=True)


def _normalized_price_wide(prices: pd.DataFrame) -> pd.DataFrame:
    wide = prices.pivot(index="date", columns="ticker", values="close").sort_index()
    first = wide.apply(lambda s: s.dropna().iloc[0] if s.notna().any() else pd.NA)
    return wide.divide(first).multiply(100.0)


def _shade_y_bounds(price_wide: pd.DataFrame) -> tuple[float, float]:
    values = price_wide.to_numpy(dtype=float)
    y_min = float(pd.Series(values.ravel()).dropna().min())
    y_max = float(pd.Series(values.ravel()).dropna().max())
    pad = max((y_max - y_min) * 0.03, 1.0)
    return y_min - pad, y_max + pad


def _overall_breadth(breadth: pd.DataFrame) -> pd.DataFrame:
    df = breadth.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    out = df.loc[(df["level"] == "overall") & (df["group"] == "S&P 900")].copy()
    return out.sort_values("date")


def _h2b_pressure(events: pd.DataFrame, calendar: pd.Index) -> pd.DataFrame:
    df = events.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    counts = df.groupby("date").size().rename("h2b_breakdown_count")
    out = pd.DataFrame({"date": pd.to_datetime(calendar).normalize()})
    out = out.merge(counts.reset_index(), on="date", how="left")
    out["h2b_breakdown_count"] = out["h2b_breakdown_count"].fillna(0).astype(int)
    threshold = out["h2b_breakdown_count"].rolling(252, min_periods=126).quantile(0.80)
    out["h2b_breakdown_count_p80_252"] = threshold
    out["h2b_pressure_high"] = out["h2b_breakdown_count"] > threshold
    return out


def _add_bool_shading(
    fig: go.Figure,
    dates: pd.Series,
    mask: pd.Series,
    color: str,
    label: str,
    y0: float,
    y1: float,
) -> None:
    ranges = _true_ranges(pd.to_datetime(dates).dt.normalize(), mask.fillna(False).astype(bool))
    if not ranges:
        return
    x_values = []
    y_values = []
    for start, end in ranges:
        x_values.extend([start, end, end, start, start, None])
        y_values.extend([y0, y0, y1, y1, y0, None])
    fig.add_trace(
        go.Scatter(
            x=x_values,
            y=y_values,
            mode="lines",
            fill="toself",
            fillcolor=color,
            line=dict(width=0, color=color),
            name=label,
            showlegend=True,
            hoverinfo="skip",
        ),
        secondary_y=False,
    )


def _true_ranges(dates: pd.Series, mask: pd.Series) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    frame = pd.DataFrame({"date": dates, "mask": mask}).sort_values("date").reset_index(drop=True)
    ranges = []
    start = None
    prev = None
    for _, row in frame.iterrows():
        if row["mask"] and start is None:
            start = row["date"]
        elif not row["mask"] and start is not None:
            ranges.append((start, prev))
            start = None
        prev = row["date"]
    if start is not None and prev is not None:
        ranges.append((start, prev))
    return ranges


def _read_optional_parquet(path: str | Path | None) -> pd.DataFrame | None:
    if not path:
        return None
    p = Path(path)
    if not p.exists():
        return None
    return pd.read_parquet(p)


if __name__ == "__main__":
    main()
