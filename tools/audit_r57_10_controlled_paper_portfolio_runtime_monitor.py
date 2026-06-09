"""Static audit for r57.10 Controlled Paper Portfolio Runtime Monitor."""
from __future__ import annotations

import json
from pathlib import Path

VERSION = "0.45.7.57-r57.10-audit"
REQUIRED_FILES = [
    "data/autoedge_controlled_paper_portfolio_runtime_monitor_r57_10.py",
    "tools/audit_r57_10_controlled_paper_portfolio_runtime_monitor.py",
    "tests/test_autoedge_controlled_paper_portfolio_runtime_monitor_r57_10.py",
    "docs/R57_10_CONTROLLED_PAPER_PORTFOLIO_RUNTIME_MONITOR.md",
    "README_R57_10.txt",
]
REQUIRED_TOKENS = [
    "CONTROLLED_PAPER_PORTFOLIO_RUNTIME_MONITOR",
    "LOCAL_READ_ONLY_RUNTIME_MONITOR_NO_NETWORK_NO_ORDERS",
    "SOURCE_R57_9_REPORT",
    "SOURCE_R57_9_RUNTIME_STATE",
    "max_paper_positions",
    "runtime_monitor_armed",
    "price_integrity_monitor_ready",
    "exposure_monitor_ready",
    "position_cap_monitor_ready",
    "ledger_integrity_monitor_ready",
    "kill_switch_monitor_armed",
    "manual_stop_monitor_ready",
    "open_position_count",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading",
    "network_used",
    "runner_execution_started",
    "signal_pump_started",
]
FORBIDDEN_TOKENS = [
    "requests.post",
    "requests.put",
    "requests.delete",
    "create_order",
    "fapiPrivate",
    "/api/v3/order",
    "/fapi/v1/order",
    "signed_request",
    "api_secret",
    "live_trading=True",
    "real_order_submitted=True",
    "paper_order_request_created=True",
    "runner_execution_started=True",
    "signal_pump_started=True",
]


def audit(root: Path | None = None) -> dict:
    root = Path.cwd() if root is None else Path(root)
    findings = []

    for rel in REQUIRED_FILES:
        path = root / rel
        findings.append({"check": f"file_exists:{rel}", "passed": path.exists()})

    module_path = root / "data/autoedge_controlled_paper_portfolio_runtime_monitor_r57_10.py"
    module_text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""

    for token in REQUIRED_TOKENS:
        findings.append({"check": f"required_token:{token}", "passed": token in module_text})

    for token in FORBIDDEN_TOKENS:
        findings.append({"check": f"forbidden_token_absent:{token}", "passed": token not in module_text})

    findings.append({"check": "monitor_reads_r57_9_runtime_state", "passed": "r57_9_paper_portfolio_runtime_state.json" in module_text})
    findings.append({"check": "default_position_cap_5", "passed": "DEFAULT_MAX_PAPER_POSITIONS = 5" in module_text})
    findings.append({"check": "next_step_is_signal_pump_not_real_orders", "passed": "R57_11_CONTROLLED_PUBLIC_PAPER_PORTFOLIO_SIGNAL_PUMP_LEDGER_WRITER_NO_REAL_ORDERS" in module_text})

    failures = [f for f in findings if not f["passed"]]
    result = {
        "r57_10_audit_status": "PASS" if not failures else "FAIL",
        "overall_status": "PASS" if not failures else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": len(findings) - len(failures),
        "fail_count": len(failures),
        "failures": failures,
    }
    return result


def main() -> int:
    result = audit()
    print(f"r57_10_audit_status={result['r57_10_audit_status']}")
    print(f"overall_status={result['overall_status']}")
    print(f"version={result['version']}")
    print(f"finding_count={result['finding_count']}")
    print(f"pass_count={result['pass_count']}")
    print(f"fail_count={result['fail_count']}")
    print(f"failures={json.dumps(result['failures'], ensure_ascii=False)}")
    return 0 if result["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
