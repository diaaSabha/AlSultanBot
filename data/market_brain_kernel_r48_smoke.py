"""r48.0 smoke runner for the Market Brain Kernel source-of-truth layer."""
from __future__ import annotations

import argparse
from pathlib import Path

from research.market_brain_kernel import run_market_brain_kernel_source_of_truth


def main() -> None:
    parser = argparse.ArgumentParser(description="Run r48.0 Market Brain Kernel smoke.")
    parser.add_argument("--output-dir", default="memory/market_brain_kernel_source_of_truth")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    report = run_market_brain_kernel_source_of_truth(
        Path(args.output_dir),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )
    if args.progress:
        print(f"r48_0_passed={report['source_of_truth_passed']}", flush=True)


if __name__ == "__main__":
    main()
