from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_FILES = [
    "data/institutional_continuous_runner_r60_17.py",
    "tools/audit_r60_17_continuous_runner.py",
    "tests/test_continuous_runner_r60_17.py",
]

REQUIRED_TERMS = [
    "VIRTUAL_CAPITAL_USD = 10000.0",
    "PIPELINE_CHECK_INTERVAL_SECONDS",
    "POSITION_MONITOR_INTERVAL_SECONDS",
    "POST_TRADE_COOLDOWN_SECONDS",
    "DAILY_LOSS_LIMIT_USD",
    "MAX_CONSECUTIVE_LOSSES",
    "MAX_POSITION_AGE_SECONDS",
    "SafetyGuard",
    "PipelineRunner",
    "PositionManager",
    "InstitutionalContinuousRunner",
    "run_forever",
    "run_for_cycles",
    "_monitor_open_position_once",
    "_update_session_stats",
    "LIVE_TRADING = False",
    "REAL_ORDER_SUBMITTED = False",
    "PAPER_ONLY = True",
    "PUBLIC_DATA_ONLY = True",
    "r60_17_runner_state.json",
    "r60_17_trade_ledger.csv",
    "r60_17_session_ledger.csv",
    "r60_17_latest_runtime_status.json",
    "r60_17_dashboard_latest",
    "latest_runtime_status.json",
    "/api/v3/ticker/price",
    "/api/v3/klines",
    "no_r60_14_direct_run",
]

_FORBIDDEN_PARTS = [
    (".", "create_order", "("),
    (".", "submit_order", "("),
    ("LIVE_TRADING", " = ", "True"),
    ("REAL_ORDER_SUBMITTED", " = ", "True"),
    ("private_endpoint_used", "=", "True"),
    ("signed_request_used", "=", "True"),
    ("order_endpoint_used", "=", "True"),
    ("real_order_submitted", "=", "True"),
    ("live_trading", "=", "True"),
    ("runtime_publish_allowed", "=", "True"),
    ("config_write_allowed", "=", "True"),
]


def _forbidden_terms() -> list[str]:
    return ["".join(parts) for parts in _FORBIDDEN_PARTS]


def run_audit() -> dict:
    root = Path.cwd()
    findings = []

    def add(check: str, detail: str, passed: bool):
        findings.append({"check": check, "detail": detail, "status": "PASS" if passed else "FAIL"})

    for rel in REQUIRED_FILES:
        add("REQUIRED_FILE", rel, (root / rel).exists())

    module_path = root / "data/institutional_continuous_runner_r60_17.py"
    text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""

    try:
        ast.parse(text)
        add("AST_PARSE", str(module_path), True)
    except Exception as exc:
        add("AST_PARSE", repr(exc), False)

    for term in REQUIRED_TERMS:
        add(f"REQUIRED_TERM::{term}", term, term in text)

    for term in _forbidden_terms():
        add(f"FORBIDDEN_TERM::{term}", term, term not in text)

    fail_count = sum(1 for f in findings if f["status"] == "FAIL")
    return {
        "audit_name": "R60_17_INSTITUTIONAL_CONTINUOUS_RUNNER_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
    }


def main() -> None:
    report = run_audit()
    print(f"r60_17_continuous_runner_audit_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={[f for f in report['findings'] if f['status'] == 'FAIL']}")


if __name__ == "__main__":
    main()
