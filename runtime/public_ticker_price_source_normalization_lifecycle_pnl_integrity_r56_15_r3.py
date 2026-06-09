from __future__ import annotations

import argparse
import time
from pathlib import Path
from typing import Optional, Sequence

from research.public_ticker_price_source_normalization_lifecycle_pnl_integrity_r56_15_r3 import (
    run_default_public_ticker_price_source_normalization_lifecycle_pnl_integrity,
)


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="r56.15-r3 lifecycle price integrity runtime loop")
    p.add_argument("--root", default=".")
    p.add_argument("--loop", action="store_true")
    p.add_argument("--once", action="store_true")
    p.add_argument("--interval-seconds", type=int, default=60)
    p.add_argument("--allow-public-network", action="store_true")
    p.add_argument("--ignore-dashboard-payload", action="store_true", default=True)
    p.add_argument("--overwrite-output", action="store_true")
    p.add_argument("--progress", action="store_true")
    return p


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = build_arg_parser().parse_args(argv)
    first = True
    while True:
        run_default_public_ticker_price_source_normalization_lifecycle_pnl_integrity(
            root=Path(args.root),
            overwrite_output=args.overwrite_output and first,
            progress=args.progress,
            allow_public_network=args.allow_public_network,
            ignore_dashboard_payload=args.ignore_dashboard_payload,
        )
        first = False
        if args.once or not args.loop:
            break
        time.sleep(max(1, int(args.interval_seconds)))


if __name__ == "__main__":
    main()
