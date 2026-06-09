"""CLI wrapper for r48.1 Dynamic Regime Classifier + State Stability."""
from __future__ import annotations

import argparse
from pathlib import Path

from research.dynamic_regime_classifier import run_default_dynamic_regime_classifier_state_stability


def main() -> None:
    parser = argparse.ArgumentParser(description="Run r48.1 dynamic regime classifier state stability smoke.")
    parser.add_argument("--output-dir", default="memory/dynamic_regime_classifier_state_stability")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    report = run_default_dynamic_regime_classifier_state_stability(
        Path(args.output_dir),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
        project_root=Path("."),
    )
    if args.progress:
        print(f"r48_1_report_path={Path(args.output_dir) / 'r48_1_regime_classifier_report.json'}", flush=True)
    if not report.get("r48_1_passed"):
        # The module remains diagnostic-only.  A non-zero exit is used only to
        # make failed acceptance gates visible in local validation workflows.
        raise SystemExit(1)


if __name__ == "__main__":
    main()
