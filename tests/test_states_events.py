import pandas as pd

from momentum_detailed.events import watchout_flip_events
from momentum_detailed.events import state_entry_events
from momentum_detailed.regime import normalize_s2_states
from momentum_detailed.states import apply_state_hysteresis


def test_state_hysteresis_confirms_upgrades_and_downgrades_to_zero_immediately():
    raw = pd.Series([0, 1, 1, 2, 0, 3, 3])
    filtered = apply_state_hysteresis(raw, confirm_bars=2)
    assert filtered.tolist() == [0, 0, 1, 1, 0, 0, 3]


def test_watchout_flip_events_detects_false_to_true_per_group():
    breadth = pd.DataFrame(
        {
            "date": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-01", "2024-01-02"]),
            "level": ["sector", "sector", "sector", "sector", "sector"],
            "group": ["Tech", "Tech", "Tech", "Energy", "Energy"],
            "watchout": [False, True, True, True, False],
            "n_tickers": [10, 10, 10, 8, 8],
        }
    )
    events = watchout_flip_events(breadth, min_group_tickers=5)
    got = events[["date", "group"]].sort_values(["group", "date"]).values.tolist()
    assert got == [[pd.Timestamp("2024-01-01"), "Energy"], [pd.Timestamp("2024-01-02"), "Tech"]]


def test_state_entry_events_supports_breakdown_event_type():
    states = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=5),
            "ticker": ["A"] * 5,
            "sector": ["Tech"] * 5,
            "industry": ["Software"] * 5,
            "state": [0, 2, 3, 4, 0],
            "state_label": ["BENIGN", "COHERENCE_LOSS", "MAGNITUDE_ROLLOVER", "BROKEN", "BENIGN"],
        }
    )
    events = state_entry_events(
        states,
        target_states=(4,),
        source_states=(2, 3),
        event_type="H2B_STATE_4_BREAKDOWN",
    )
    assert events[["date", "event_type"]].values.tolist() == [
        [pd.Timestamp("2024-01-04"), "H2B_STATE_4_BREAKDOWN"]
    ]


def test_normalize_s2_states_derives_regime_label():
    raw = pd.DataFrame(
        {
            "date": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]),
            "s1_regime": ["risk_on", "risk_on", "recovery"],
            "credit_stress_active": [False, True, False],
            "regime_unconfirmed": [False, False, True],
        }
    )
    out = normalize_s2_states(raw)
    assert out["s2_state"].tolist() == ["RISK_ON", "RISK_OFF", "CAUTION"]
