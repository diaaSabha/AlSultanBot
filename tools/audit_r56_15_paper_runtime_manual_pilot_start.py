"""Static/safety audit for r56.15 paper runtime manual pilot start."""
from __future__ import annotations

from pathlib import Path

VERSION = "0.45.7.56-r56.15-audit"
FILES = [
    Path("research/paper_runtime_24h_manual_pilot_start_r56_15.py"),
    Path("data/paper_runtime_24h_manual_pilot_start_r56_15.py"),
    Path("runtime/paper_runtime_supervised_heartbeat_r56_15.py"),
    Path("tests/test_paper_runtime_manual_pilot_start_r56_15.py"),
]
FORBIDDEN_CALLS = [
    "create_order(",
    "submit_order(",
    "send_order(",
    "cancel_order(",
    "private_endpoint(",
    "signed_request(",
    "api_key=",
    "secret_key=",
    "live_trading=True",
    "real_order_submitted=True",
    "paper_order_request_created=True",
]
REQUIRED_SNIPPETS = [
    "--manual-start-pilot",
    "PAPER_RUNTIME_24H_PILOT_MANUAL_START_ACCEPTED_SUPERVISED_HEARTBEAT_ACTIVE_NO_ORDERS",
    "paper_runtime_autostart_enabled",
    "real_credentials_loaded",
    "paper_order_request_created",
    "r56_15_supervised_heartbeat.json",
    "r56_15_paper_runtime_pilot_ledger.csv",
]


def main() -> None:
    failures = []
    text = ""
    for file in FILES:
        if not file.exists():
            failures.append(f"MISSING_FILE:{file.as_posix()}")
            continue
        text += "\n" + file.read_text(encoding="utf-8")
    for needle in FORBIDDEN_CALLS:
        if needle in text:
            failures.append(f"FORBIDDEN_RUNTIME_STRING:{needle}")
    for needle in REQUIRED_SNIPPETS:
        if needle not in text:
            failures.append(f"MISSING_REQUIRED_SNIPPET:{needle}")
    findings = len(FILES) + len(FORBIDDEN_CALLS) + len(REQUIRED_SNIPPETS)
    pass_count = findings - len(failures)
    status = "PASS" if not failures else "FAIL"
    print(f"r56_15_paper_runtime_manual_pilot_start_audit_status={status}")
    print(f"overall_status={status}")
    print(f"version={VERSION}")
    print(f"finding_count={findings}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    print("network_used=False")
    print("api_key_required=False")
    print("private_endpoint_used=False")
    print("signed_request_used=False")
    print("order_endpoint_used=False")
    print("paper_order_request_created=False")
    print("real_order_request_created=False")
    print("real_order_submitted=False")
    print("paper_runtime_autostart_enabled=False")
    print("live_trading_enabled=False")
    print("runtime_publish_allowed=False")
    print("config_write_allowed=False")
    raise SystemExit(0 if not failures else 1)


if __name__ == "__main__":
    main()
