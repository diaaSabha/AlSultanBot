from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_FILES = [
    "data/virtual_paper_observation_runner_r60_18.py",
    "tools/audit_r60_18_virtual_observation_runner.py",
    "tests/test_virtual_paper_observation_runner_r60_18.py",
]

REQUIRED_TERMS = [
    "VIRTUAL_CAPITAL_USD = 10000.0",
    "DEFAULT_RUN_HOURS = 24.0",
    "ENTRY_MODE_STRICT",
    "ENTRY_MODE_OBSERVATION",
    "OBSERVATION_STRICT_BLOCKED_ATTRIBUTION",
    "strict_pipeline_approval_count",
    "observation_entry_count",
    "blocked_strict_observation_entry_count",
    "r60_18_strict_vs_observation_attribution.csv",
    "r60_18_dashboard_latest",
    "latest_runtime_status.json",
    "VirtualObservationRunner",
    "PipelineRunner",
    "PositionManager",
    "SafetyGuard",
    "extract_observation_candidates",
    "LIVE_TRADING = False",
    "REAL_ORDER_SUBMITTED = False",
    "PAPER_ONLY = True",
    "PUBLIC_DATA_ONLY = True",
    "/api/v3/ticker/price",
    "/api/v3/klines",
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

    module_path = root / "data/virtual_paper_observation_runner_r60_18.py"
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
        "audit_name": "R60_18_VIRTUAL_OBSERVATION_RUNNER_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
    }


def main() -> None:
    report = run_audit()
    print(f"r60_18_virtual_observation_runner_audit_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={[f for f in report['findings'] if f['status'] == 'FAIL']}")


if __name__ == "__main__":
    main()
