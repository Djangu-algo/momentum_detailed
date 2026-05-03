import pandas as pd

from momentum_detailed.extract import (
    H1_OUTPUT_COLUMNS,
    extract_h1_features,
    extract_h2b_screen,
    extract_h3_watchout,
)


def test_extract_h1_features_outputs_four_joinable_columns():
    states = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=25).tolist() * 2,
            "ticker": ["A"] * 25 + ["B"] * 25,
            "ts_asymmetry": list(range(25)) + list(range(25, 50)),
        }
    )
    out = extract_h1_features(states)
    assert out.columns.tolist() == H1_OUTPUT_COLUMNS
    assert len(out) == 50
    assert out[["date", "ticker"]].duplicated().sum() == 0


def test_extract_h3_watchout_filters_levels_and_keeps_watchout_columns():
    breadth = pd.DataFrame(
        {
            "date": pd.to_datetime(["2024-01-01", "2024-01-01"]),
            "level": ["overall", "sector"],
            "group": ["S&P 900", "Tech"],
            "n_tickers": [900, 100],
            "pct_state_ge2": [0.2, 0.3],
            "pct_state_ge2_trailing80": [0.25, 0.35],
            "pct_asymmetry": [0.4, 0.5],
            "pct_asymmetry_trailing50": [0.35, 0.45],
            "watchout": [True, False],
        }
    )
    out = extract_h3_watchout(breadth, levels=["overall"])
    assert out["level"].tolist() == ["overall"]
    assert out["watchout"].tolist() == [True]


def test_extract_h2b_screen_uses_event_day_plus_window_length():
    states = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=8),
            "ticker": ["A"] * 8,
            "sector": ["Tech"] * 8,
            "industry": ["Software"] * 8,
            "state": [0, 2, 3, 4, 4, 4, 4, 0],
            "state_label": ["BENIGN", "COHERENCE_LOSS", "MAGNITUDE_ROLLOVER", "BROKEN", "BROKEN", "BROKEN", "BROKEN", "BENIGN"],
        }
    )
    out = extract_h2b_screen(states, max_event_age_days=3)
    assert out["h2b_event_age_days"].tolist() == [0, 1, 2]
    assert out["breakdown_date"].tolist() == [pd.Timestamp("2024-01-04")] * 3
