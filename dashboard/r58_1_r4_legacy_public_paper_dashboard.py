"""Wrapper for r58.1-r4 legacy public-paper dashboard files.
The runner writes dashboard_snapshot.html into memory/r58_1_dashboard_latest.
This wrapper exists for project dashboard discovery only and does not use network or orders.
"""
from __future__ import annotations

from pathlib import Path
import webbrowser

LATEST = Path("memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/dashboard_snapshot.html")


def main() -> int:
    if not LATEST.exists():
        print(f"dashboard_missing={LATEST}")
        return 1
    webbrowser.open(LATEST.resolve().as_uri())
    print(f"dashboard_opened={LATEST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
