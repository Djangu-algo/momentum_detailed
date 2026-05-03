from __future__ import annotations

import argparse
from pathlib import Path

from .build import build_states, write_state_artifacts
from .config import DEFAULT_INPUT, RunConfig


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build only decel_states.parquet and group_breadth.parquet for daily feature extraction."
    )
    parser.add_argument("--input", default=DEFAULT_INPUT)
    parser.add_argument("--start", default="2000-01-01")
    parser.add_argument("--end", default=None)
    parser.add_argument("--output-dir", default=".")
    parser.add_argument("--tickers", nargs="*", default=None)
    parser.add_argument("--asymmetry-mode", choices=["semantic", "spec"], default="semantic")
    parser.add_argument(
        "--include-forward-returns",
        action="store_true",
        help="Include validation forward-return columns in decel_states.parquet. Daily extraction does not need them.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    cfg = RunConfig(
        input_path=args.input,
        start=args.start,
        end=args.end,
        output_dir=Path(args.output_dir),
    )
    result = build_states(
        cfg,
        tickers=args.tickers,
        asymmetry_mode=args.asymmetry_mode,
        include_forward_returns=args.include_forward_returns,
    )
    write_state_artifacts(cfg.output_dir, result.states, result.breadth)
    print(f"Wrote state artifacts under {cfg.output_dir.resolve() / 'data'}")


if __name__ == "__main__":
    main()

