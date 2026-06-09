from __future__ import annotations

from pathlib import Path

VERSION = "0.45.7.57-r57.12-dashboard-r4-complete-portfolio-view-audit"
FILES = [
    Path("dashboard/r57_12_read_only_dashboard.py"),
    Path("tests/test_r57_12_dashboard_complete_portfolio_view_patch.py"),
    Path("docs/R57_12_DASHBOARD_COMPLETE_PORTFOLIO_VIEW_PATCH.md"),
]
REQUIRED_SNIPPETS = {
    Path("dashboard/r57_12_read_only_dashboard.py"): [
        "R57_12_READ_ONLY_DASHBOARD_READY_COMPLETE_PORTFOLIO_VIEW",
        "summarize_portfolio_edges",
        "summarize_portfolio_symbols",
        "compact_open_positions",
        "compact_closed_positions",
        "Capital",
        "Total Portfolio",
        "Open Positions — Live Paper Portfolio",
        "Edge Portfolio Overview",
        "Symbol Portfolio Overview",
        "No Real Orders",
        "market_data_fetch_enabled=False",
        "payload_writer_enabled=False",
        "live_trading=False",
    ],
}


def main() -> None:
    failures: list[str] = []
    pass_count = 0
    for path in FILES:
        if path.exists():
            pass_count += 1
        else:
            failures.append(f"MISSING_FILE:{path}")
    for path, snippets in REQUIRED_SNIPPETS.items():
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        for snippet in snippets:
            if snippet in text:
                pass_count += 1
            else:
                failures.append(f"MISSING_SNIPPET:{path}:{snippet}")
    print("r57_12_dashboard_complete_portfolio_view_audit_status=" + ("PASS" if not failures else "FAIL"))
    print("overall_status=" + ("PASS" if not failures else "FAIL"))
    print(f"version={VERSION}")
    print(f"finding_count={pass_count + len(failures)}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
