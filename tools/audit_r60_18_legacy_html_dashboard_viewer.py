from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_FILES = [
    "data/r60_18_legacy_html_dashboard_viewer.py",
    "tools/audit_r60_18_legacy_html_dashboard_viewer.py",
    "tests/test_r60_18_legacy_html_dashboard_viewer.py",
]

REQUIRED_TERMS = [
    "Legacy-Style HTML Live Dashboard Viewer",
    "r60_18_dashboard_latest",
    "index.html",
    "latest_runtime_status.json",
    "AL SULTAN TRADING",
    "Strict vs Observation",
    "Virtual Capital",
    "Session PnL",
    "Win Rate",
    "Observation Entries",
    "fetch(\"latest_runtime_status.json",
    "http://localhost:8765/memory/institutional_runner_v2/r60_18_dashboard_latest/index.html",
    "paper_only",
    "real_order_submitted",
    "live_trading",
]

_FORBIDDEN_PARTS = [
    (".", "create_order", "("),
    (".", "submit_order", "("),
    ("real_order_submitted", "=", "True"),
    ("live_trading", "=", "True"),
    ("private_endpoint_used", "=", "True"),
    ("signed_request_used", "=", "True"),
    ("order_endpoint_used", "=", "True"),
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

    module_path = root / "data/r60_18_legacy_html_dashboard_viewer.py"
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
        "audit_name": "R60_18_LEGACY_HTML_DASHBOARD_VIEWER_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
    }

def main() -> None:
    report = run_audit()
    print(f"r60_18_legacy_html_dashboard_viewer_audit_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={[f for f in report['findings'] if f['status'] == 'FAIL']}")

if __name__ == "__main__":
    main()
