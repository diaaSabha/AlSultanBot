from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_FILES = [
    "data/r60_18_force_legacy_r58_dashboard_bridge.py",
    "tools/audit_r60_18_force_legacy_r58_dashboard_bridge.py",
    "tests/test_r60_18_force_legacy_r58_dashboard_bridge.py",
]

REQUIRED_TERMS = [
    "r60.18 Force Bridge to Existing r58/r59 Legacy Public-Paper Dashboard",
    "memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest",
    "memory/auto_edge_discovery_engine_r56/r59_0_dashboard_latest",
    "latest_runtime_status.json",
    "regime_evidence_latest.json",
    "closed_observation_count",
    "active_regime",
    "detected_regime",
    "evidence_regime",
    "open_observation_count",
    "position_symbol",
    "position_entry_mode",
    "OBSERVATION",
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

    module_path = root / "data/r60_18_force_legacy_r58_dashboard_bridge.py"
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
        "audit_name": "R60_18_HF3_FORCE_LEGACY_R58_DASHBOARD_BRIDGE_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
    }


def main() -> None:
    report = run_audit()
    print(f"r60_18_force_legacy_r58_dashboard_bridge_audit_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={[f for f in report['findings'] if f['status'] == 'FAIL']}")


if __name__ == "__main__":
    main()
