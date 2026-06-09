
from pathlib import Path

VERSION = "0.45.7.57-r57.12-dashboard-r5-winrate-clarity-audit"
TARGET = Path("dashboard/r57_12_read_only_dashboard.py")

REQUIRED = [
    "closed_win_rate_percent",
    "win_rate_scope",
    "closed_positions_only",
    "compute_open_position_share",
    "open_position_positive_share_percent",
    "open_positive_count",
    "open_negative_count",
    "open_flat_count",
    "Open Positive Share",
    "Closed Win Rate",
    "open_positions_unrealized_only",
    "dashboard_read_only",
    "payload_writer_enabled",
    "market_data_fetch_enabled",
    "order_endpoint_used",
    "live_trading",
]
FORBIDDEN = [
    "send_order(", "create_order(", "signed", "api_key", "secret_key",
]

def main():
    failures=[]
    if not TARGET.exists():
        failures.append(f"MISSING_TARGET:{TARGET}")
        text=""
    else:
        text=TARGET.read_text(encoding="utf-8")
    for item in REQUIRED:
        if item not in text:
            failures.append(f"MISSING_REQUIRED:{item}")
    for item in FORBIDDEN:
        if item in text:
            failures.append(f"FORBIDDEN_TOKEN:{item}")
    pass_count=len(REQUIRED)+len(FORBIDDEN)+1-len(failures)
    print("r57_12_dashboard_winrate_clarity_audit_status=" + ("PASS" if not failures else "FAIL"))
    print("overall_status=" + ("PASS" if not failures else "FAIL"))
    print("version=" + VERSION)
    print(f"finding_count={len(REQUIRED)+len(FORBIDDEN)+1}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
