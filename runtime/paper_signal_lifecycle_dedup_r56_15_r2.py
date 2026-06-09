from __future__ import annotations

import argparse
import time
from typing import Optional, Sequence

from research import paper_signal_lifecycle_dedup_r56_15_r2 as engine


def build_parser() -> argparse.ArgumentParser:
    parser = engine.build_parser()
    parser.add_argument("--loop", action="store_true", help="Run the lifecycle pump continuously.")
    parser.add_argument("--interval-seconds", type=float, default=60.0)
    parser.add_argument("--max-cycles", type=int, default=0, help="Optional cap for smoke testing. 0 means unlimited.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    # The runtime must never reset ledgers unless the operator explicitly passed --overwrite-output.
    cycles = 0
    while True:
        report = engine.run_once(args)
        if args.progress:
            engine.print_report(report)
        cycles += 1
        if not args.loop:
            break
        if args.max_cycles and cycles >= args.max_cycles:
            break
        time.sleep(float(args.interval_seconds))


if __name__ == "__main__":
    main()
