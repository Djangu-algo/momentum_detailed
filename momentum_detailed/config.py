from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


DEFAULT_INPUT = "/mnt/h/results_indicators__test_2_indicators__at__2026-03-25.gzip"
DEFAULT_DB_URL = "postgresql+psycopg2://postgres:Nefertiti7@192.168.116.64:5432/postgres"
HORIZONS = [1, 3, 5, 10, 20, 60, 125]
GROUP_LEVELS = ["overall", "sector", "industry"]


@dataclass(frozen=True)
class RunConfig:
    input_path: str = DEFAULT_INPUT
    start: str = "2000-01-01"
    end: str | None = None
    output_dir: Path = Path(".")
    db_url: str = os.environ.get("REGIME_DB_URL", DEFAULT_DB_URL)
    s2_states_path: str | None = None
    bootstrap_samples: int = 1000
    random_seed: int = 42
    h1_max_lead_days: int = 60
    baseline_sample_size: int = 5_000
    min_group_tickers: int = 5
    distribution_threshold: float = -0.002
