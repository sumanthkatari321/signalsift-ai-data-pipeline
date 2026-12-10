"""Command-line interface for SignalSift."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from signalsift.pipeline import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="signalsift", description="Build telemetry features and score unusual records.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    run = subparsers.add_parser("run", help="Run the full CSV-to-anomaly-score pipeline")
    run.add_argument("--input", type=Path, required=True, help="Path to source telemetry CSV")
    run.add_argument("--output", type=Path, default=Path("artifacts"), help="Directory for generated outputs")
    run.add_argument("--contamination", type=float, default=0.04, help="Expected anomaly share, between 0.001 and 0.5")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "run":
        summary = run_pipeline(args.input, args.output, args.contamination)
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
