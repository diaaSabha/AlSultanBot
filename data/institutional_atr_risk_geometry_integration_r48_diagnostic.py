
from __future__ import annotations

import argparse
from pathlib import Path

from research.institutional_atr_risk_geometry_integration import (
    DEFAULT_OUTPUT_DIR,
    DEFAULT_SOURCE_CANDLES_PATH,
    DEFAULT_SOURCE_REPORT_PATH,
    report_print_keys,
    run_institutional_atr_risk_geometry_integration_diagnostic,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="r48.9-r7 Institutional ATR Risk Geometry Integration Diagnostic — local memory only, no network, no orders"
    )
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--source-report", default=str(DEFAULT_SOURCE_REPORT_PATH))
    parser.add_argument("--source-candles", default=str(DEFAULT_SOURCE_CANDLES_PATH))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()

    if args.progress:
        print(f"loading_source_report={args.source_report}")
        print(f"loading_source_candles={args.source_candles}")
        print(f"writing_output_dir={args.output_dir}")
        print("network_fetch_disabled=True")
        print("runtime_publish_disabled=True")
        print("paper_start_disabled=True")

    report = run_institutional_atr_risk_geometry_integration_diagnostic(
        source_report_path=Path(args.source_report),
        source_candles_path=Path(args.source_candles),
        output_dir=Path(args.output_dir),
        overwrite_output=args.overwrite_output,
    )

    for key in report_print_keys():
        print(f"{key}={report.get(key)}")


if __name__ == "__main__":
    main()
