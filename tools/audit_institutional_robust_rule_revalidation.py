"""Static audit for CleanFull v0.45.6.11-r8."""
from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/institutional_robust_rule_revalidation_constants.py",
    "research/institutional_robust_rule_revalidation_engine.py",
    "tools/audit_institutional_robust_rule_revalidation.py",
    "tests/test_institutional_robust_rule_revalidation_static.py",
    "docs/INSTITUTIONAL_ROBUST_RULE_REVALIDATION.md",
    "requirements-institutional-robust-rule-revalidation.txt",
    "RUN_CLEANFULL_v0.45.6.11-r8.ps1",
]
REQUIRED_TOKENS = [
    "ROBUST_RULE_REVALIDATION_WITH_INSTITUTIONAL_COMPOSITE_SCORE_REAL_DATA_VIRTUAL_TRADER_ONLY_NO_REAL_MONEY_EXECUTION",
    "zero_based_parameter_assessment_passed",
    "hardcoded_static_entry_threshold_used",
    "rolling_percentile_thresholds_used",
    "institutional_composite_score_used",
    "regime_conditioned_rules_created",
    "walk_forward_window_count",
    "monte_carlo_noise_pass_share_percent",
    "WALK_FORWARD_OOS_DEGRADATION_TOO_HIGH",
]
FORBIDDEN_RUNTIME_TOKENS = [
    "send_order(", "create_order(", "place_order(", "real_order_request_created = True", "live_trading_enabled = True", "api_key_required = True"
]
RUNTIME_FILES = [
    "research/institutional_robust_rule_revalidation_constants.py",
    "research/institutional_robust_rule_revalidation_engine.py",
    "RUN_CLEANFULL_v0.45.6.11-r8.ps1",
]


def audit() -> dict:
    findings = []
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        ok = path.exists()
        findings.append({"status": "PASS" if ok else "FAIL", "check": "REQUIRED_FILE", "detail": rel})
        if ok and path.suffix == ".py":
            try:
                ast.parse(path.read_text(encoding="utf-8"))
                findings.append({"status": "PASS", "check": "AST_PARSE", "detail": rel})
            except SyntaxError as exc:
                findings.append({"status": "FAIL", "check": "AST_PARSE", "detail": f"{rel}: {exc}"})
    combined = "\n".join((ROOT / rel).read_text(encoding="utf-8", errors="ignore") for rel in REQUIRED_FILES if (ROOT / rel).exists())
    for token in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if token in combined else "FAIL", "check": "REQUIRED_TOKEN", "detail": token})
    runtime_text = "\n".join((ROOT / rel).read_text(encoding="utf-8", errors="ignore") for rel in RUNTIME_FILES if (ROOT / rel).exists())
    for token in FORBIDDEN_RUNTIME_TOKENS:
        findings.append({"status": "PASS" if token not in runtime_text else "FAIL", "check": "FORBIDDEN_RUNTIME_TOKEN_ABSENT", "detail": token})
    fail_count = sum(1 for f in findings if f["status"] == "FAIL")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": len(findings) - fail_count, "fail_count": fail_count, "findings": findings}


if __name__ == "__main__":
    report = audit()
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["overall_status"] == "PASS" else 1)
