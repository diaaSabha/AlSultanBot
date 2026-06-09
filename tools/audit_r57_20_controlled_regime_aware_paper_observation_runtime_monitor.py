from __future__ import annotations

import ast
import json
from pathlib import Path

VERSION = "0.45.7.57-r57.20-audit"
MODULE = Path("data/controlled_regime_aware_paper_observation_runtime_monitor_r57_20.py")
TEST = Path("tests/test_controlled_regime_aware_paper_observation_runtime_monitor_r57_20.py")
DOC = Path("docs/R57_20_CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_RUNTIME_MONITOR.md")

REQUIRED_STRINGS = [
    "CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_RUNTIME_MONITOR_COMPLETED",
    "SOURCE_R57_19_PASSED",
    "MONITOR_IS_PAPER_ONLY",
    "NO_ORDER_REQUESTS_CREATED",
    "NO_PRIVATE_SIGNED_OR_ORDER_ENDPOINTS",
    "HWM_PROFIT_LOCKING_MONITORED",
    "REGIME_AWARE_CIRCUIT_BREAKER_MONITORED",
    "paper_order_request_created",
    "real_order_request_created",
    "order_endpoint_used",
    "live_trading",
]

FORBIDDEN_STRINGS = [
    "create_order(", ".futures_create_order", "signed_request=True", "private_endpoint_used=True",
    "real_order_submitted=True", "live_trading=True", "api_key", "secret_key",
]


def audit() -> dict:
    findings = []
    def add(name: str, passed: bool, detail: str = "") -> None:
        findings.append({"name": name, "passed": bool(passed), "detail": detail})

    for path in [MODULE, TEST, DOC]:
        add(f"FILE_EXISTS::{path}", path.exists(), str(path))

    text = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
    try:
        ast.parse(text)
        add("MODULE_SYNTAX_VALID", True)
    except SyntaxError as e:
        add("MODULE_SYNTAX_VALID", False, str(e))

    for s in REQUIRED_STRINGS:
        add(f"REQUIRED_STRING::{s}", s in text, s)
    for s in FORBIDDEN_STRINGS:
        add(f"FORBIDDEN_STRING_ABSENT::{s}", s not in text, s)

    add("SOURCE_R57_19_READ_REQUIRED", "SOURCE_REPORT" in text and "r57_19" in text)
    add("OPEN_POSITIONS_READ_REQUIRED", "SOURCE_POSITIONS" in text and "r57_19_open_paper_observation_positions.csv" in text)
    add("RUNTIME_MONITOR_LEDGER_CREATED", "r57_20_runtime_monitor_ledger.csv" in text)
    add("DASHBOARD_STATUS_CREATED", "r57_20_dashboard_status.json" in text)
    add("NO_NETWORK_DEFAULT", '"network_used": False' in text)

    pass_count = sum(1 for f in findings if f["passed"])
    fail_count = len(findings) - pass_count
    report = {
        "r57_20_controlled_regime_aware_paper_observation_runtime_monitor_audit_status": "PASS" if fail_count == 0 else "FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "failures": [f for f in findings if not f["passed"]],
    }
    return report


if __name__ == "__main__":
    r = audit()
    for k in ["r57_20_controlled_regime_aware_paper_observation_runtime_monitor_audit_status", "overall_status", "version", "finding_count", "pass_count", "fail_count"]:
        print(f"{k}={r[k]}")
    print("failures=" + json.dumps(r["failures"], ensure_ascii=False))
