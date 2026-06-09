"""
Data-layer entry point for AlSultanBot r56.0 AutoEdge Discovery Engine Design Contract.

This module owns its CLI instead of acting as a thin import-only shim. It is still a
No Activation contract runner: no discovery execution, no network, no orders.
"""

import argparse
import sys
from pathlib import Path
from typing import Sequence

# When executed as a direct file on Windows, sys.path[0] can be the data/ folder.
# Add the project root so `research.*` imports are stable for both:
#   python -u -m data.auto_edge_discovery_engine_r56 ...
#   python data/auto_edge_discovery_engine_r56.py ...
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research.auto_edge_discovery_engine_r56 import (  # noqa: E402
    DEFAULT_OUTPUT_DIR,
    _print_report,
    run_auto_edge_design_contract,
)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -u -m data.auto_edge_discovery_engine_r56",
        description=(
            "Run r56.0 AutoEdge Discovery Engine design-contract freeze. "
            "No discovery, no OOS tuning, no network, no orders, no activation."
        ),
    )
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="Output directory for r56.0 artifacts.")
    parser.add_argument("--overwrite-output", action="store_true", help="Overwrite existing r56.0 contract artifacts.")
    parser.add_argument("--overwrite", action="store_true", help="Alias for --overwrite-output.")
    parser.add_argument("--progress", action="store_true", help="Print heartbeat/progress lines before the final report.")
    parser.add_argument(
        "--module-level",
        action="store_true",
        help="Emit a data-module-owned entrypoint marker in the report; useful for CLI smoke checks.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    report = run_auto_edge_design_contract(
        output_dir=Path(args.output_dir),
        overwrite=bool(args.overwrite_output or args.overwrite),
        progress=args.progress,
    )
    if args.module_level:
        report = dict(report)
        report["data_module_level_entrypoint"] = True
    _print_report(report)
    if args.module_level:
        print("data_module_level_entrypoint=True")
    return 0 if report.get("r56_0_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
