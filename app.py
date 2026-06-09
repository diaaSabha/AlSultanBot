"""AlSultanBot Clean Full Rebuild app entry point."""
from __future__ import annotations

from monitoring.diagnostics import run_diagnostics


def main() -> None:
    result = run_diagnostics()
    print("ALSULTANBOT_CLEAN_FULL_REBUILD")
    print("version=" + str(result["version"]))
    print("overall_status=" + str(result["overall_status"]))
    print("runtime_enabled=False")
    print("live_trading_enabled=False")


if __name__ == "__main__":
    main()
