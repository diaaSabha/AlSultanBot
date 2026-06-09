"""Supervised heartbeat runner for r56.15.

Manual-only wrapper around the r56.15 paper pilot cycle. It can be run once or as a
local loop. It writes local heartbeat/ledger/status files only and never creates orders.
"""
from __future__ import annotations

import argparse
import time
from typing import Optional, Sequence

from research.paper_runtime_24h_manual_pilot_start_r56_15 import run_paper_runtime_24h_manual_pilot_start


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="r56.15 supervised paper heartbeat")
    parser.add_argument("--root", default=".")
    parser.add_argument("--manual-start-pilot", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--loop", action="store_true")
    parser.add_argument("--interval-seconds", type=int, default=60)
    parser.add_argument("--max-cycles", type=int, default=0, help="0 means unlimited when --loop is used")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = build_arg_parser().parse_args(argv)
    cycles = 0
    while True:
        cycles += 1
        run_paper_runtime_24h_manual_pilot_start(
            root=args.root,
            overwrite_output=True,
            progress=args.progress,
            manual_start_pilot=args.manual_start_pilot,
            cycle_count=cycles,
        )
        if not args.loop:
            break
        if args.max_cycles and cycles >= args.max_cycles:
            break
        time.sleep(max(5, int(args.interval_seconds)))


if __name__ == "__main__":
    main()
