
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/shadow_integration_readiness_advisory_bridge.py",
    "data/shadow_integration_readiness_r48_smoke.py",
    "tests/test_shadow_integration_readiness_advisory_bridge.py",
    "tools/audit_r48_7_shadow_integration_readiness.py",
    "docs/R48_7_SHADOW_INTEGRATION_READINESS_ADVISORY_BRIDGE.md",
]
REQUIRED_TOKENS = [
    "PipelineLayerStatus",
    "IntegrationCheck",
    "IntegrationAdvisoryReport",
    "Advisory",
    "OperatorSignOff",
    "EXPECTED_LAYERS",
    "EXPECTED_ADVISORIES",
    "INTEGRATION_ACCEPTANCE_GATES",
    "PAPER_READINESS_CHECKLIST",
    "check_contract_compatibility",
    "verify_field_compatibility",
    "check_data_flow_integrity",
    "check_governance_consistency",
    "check_performance_baseline",
    "check_paper_trading_readiness",
    "compute_integration_score",
    "paper_trading_gate_open",
    "requires_operator_sign_off",
    "auto_approve_allowed",
    "run_default_shadow_integration_readiness",
    "r48_7_layer_status.csv",
    "r48_7_integration_checks.csv",
    "r48_7_advisories.csv",
    "r48_7_paper_readiness_checklist.csv",
    "r48_7_integration_advisory_report.json",
]
FORBIDDEN_TOKENS = [
    "create_order",
    "submit_order",
    "send_order",
    "market_order",
    "LIMIT_BUY",
    "LIMIT_SELL",
    "paper_trading_gate_open=True",
    "auto_approve_allowed=True",
    "live_trading_approved=True",
    "xgb_retrained=True",
    "sizing_modified=True",
    "activation_created=True",
    "live_trading=True",
    "requests.get",
    "requests.post",
]


def main() -> None:
    checks = []
    for rel in REQUIRED_FILES:
        checks.append((f"REQUIRED_FILE::{rel}", (ROOT / rel).exists()))
    core_path = ROOT / "research/shadow_integration_readiness_advisory_bridge.py"
    text = core_path.read_text(encoding="utf-8") if core_path.exists() else ""
    for token in REQUIRED_TOKENS:
        checks.append((f"REQUIRED_TOKEN::{token}", token in text))
    for token in FORBIDDEN_TOKENS:
        checks.append((f"NO_FORBIDDEN_TOKEN::{token}", token not in text))
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        if path.exists() and path.suffix == ".py":
            try:
                ast.parse(path.read_text(encoding="utf-8"))
                ok = True
            except SyntaxError:
                ok = False
            checks.append((f"AST_PARSE::{rel}", ok))
    passed = sum(1 for _, ok in checks if ok)
    failed = [(name, ok) for name, ok in checks if not ok]
    print("R48_7_SHADOW_INTEGRATION_READINESS_AUDIT")
    print(f"r48_7_audit_status={'PASS' if not failed else 'FAIL'}")
    print(f"r48_7_audit_pass_count={passed}")
    print(f"r48_7_audit_fail_count={len(failed)}")
    print(f"r48_7_audit_failures={[name for name, _ in failed]}")
    for name, ok in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
    raise SystemExit(0 if not failed else 1)

if __name__ == "__main__":
    main()
