
from __future__ import annotations
from pathlib import Path

VERSION = "0.45.7.58-r58.1-dashboard-oldstyle-audit"
TARGETS = [
    Path("dashboard/r58_1_oldstyle_read_only_dashboard.py"),
    Path("tools/start_r58_1_oldstyle_dashboard.ps1"),
    Path("tools/stop_r58_1_oldstyle_dashboard.ps1"),
    Path("tests/test_r58_1_oldstyle_read_only_dashboard.py"),
]
REQUIRED_SNIPPETS = [
    "READ_ONLY_FLAGS",
    "payload_writer_enabled\": False",
    "market_data_fetch_enabled\": False",
    "runtime_control_enabled\": False",
    "public_network_requests_executed_by_dashboard\": False",
    "r58_1_portfolio_pnl_timeseries.csv",
    "r58_1_closed_paper_positions.csv",
]
FORBIDDEN_SNIPPETS = [
    "requests.get(", "urllib.request", "api_key =", "secret_key", "signed_request(", "create_order", "submit_order", "order_endpoint_used = True", "live_trading = True",
]

def main() -> int:
    failures = []
    for path in TARGETS:
        if not path.exists():
            failures.append(f"MISSING_FILE:{path}")
    text = ""
    if TARGETS[0].exists():
        text = TARGETS[0].read_text(encoding="utf-8")
        for snippet in REQUIRED_SNIPPETS:
            if snippet not in text:
                failures.append(f"MISSING_SNIPPET:{snippet}")
        lowered = text.lower()
        for snippet in FORBIDDEN_SNIPPETS:
            if snippet.lower() in lowered:
                failures.append(f"FORBIDDEN_SNIPPET:{snippet}")
    pass_count = 18 - len(failures)
    overall = "PASS" if not failures else "FAIL"
    print(f"r58_1_oldstyle_read_only_dashboard_audit_status={overall}")
    print(f"overall_status={overall}")
    print(f"version={VERSION}")
    print("finding_count=18")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1

if __name__ == "__main__":
    raise SystemExit(main())
