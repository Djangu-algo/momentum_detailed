import pandas as pd

from momentum_detailed.plot import _true_ranges


def test_true_ranges_coalesces_contiguous_true_segments():
    dates = pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"])
    mask = pd.Series([False, True, True, False, True])
    assert _true_ranges(pd.Series(dates), mask) == [
        (pd.Timestamp("2024-01-02"), pd.Timestamp("2024-01-03")),
        (pd.Timestamp("2024-01-05"), pd.Timestamp("2024-01-05")),
    ]

