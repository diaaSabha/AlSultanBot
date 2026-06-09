from __future__ import annotations

import argparse
import time
from pathlib import Path
from typing import Optional, Sequence

from research.live_public_paper_signal_pump_r56_15_r1 import R56_15_R1_PID, main as pump_main


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="r56.15-r1 signal pump loop")
    parser.add_argument("--loop", action="store_true", help="Run continuously until manually stopped.")
    parser.add_argument("--interval-seconds", type=float, default=60.0)
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--allow-public-network", action="store_true")
    parser.add_argument("--local-public-fallback", action="store_true", default=True)
    parser.add_argument("--market-snapshot-csv", default="")
    parser.add_argument("--max-signals-per-edge-per-cycle", type=int, default=2)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = build_parser().parse_args(argv)
    R56_15_R1_PID.parent.mkdir(parents=True, exist_ok=True)
    try:
        import os
        R56_15_R1_PID.write_text(str(os.getpid()), encoding="utf-8")
    except Exception:
        pass

    def once() -> None:
        pump_args = ["--once"]
        if args.progress:
            pump_args.append("--progress")
        if args.allow_public_network:
            pump_args.append("--allow-public-network")
        if args.local_public_fallback:
            pump_args.append("--local-public-fallback")
        if args.market_snapshot_csv:
            pump_args.extend(["--market-snapshot-csv", args.market_snapshot_csv])
        pump_args.extend(["--max-signals-per-edge-per-cycle", str(args.max_signals_per_edge_per_cycle)])
        pump_main(pump_args)

    if not args.loop:
        once()
        return

    while True:
        once()
        time.sleep(max(1.0, args.interval_seconds))


if __name__ == "__main__":
    main()
