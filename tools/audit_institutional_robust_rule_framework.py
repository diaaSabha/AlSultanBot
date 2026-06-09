"""Static audit for CleanFull v0.45.6.11-r6-r1."""
from __future__ import annotations
import ast
import json
from pathlib import Path

REQUIRED_FILES = [
    "research/institutional_robust_rule_constants.py",
    "research/institutional_robust_rule_engine.py",
    "tools/audit_institutional_robust_rule_framework.py",
    "tests/test_institutional_robust_rule_framework_static.py",
    "docs/INSTITUTIONAL_ROBUST_RULE_FRAMEWORK.md",
    "requirements-institutional-robust-rule-framework.txt",
    "RUN_CLEANFULL_v0.45.6.11-r6-r2.ps1",
]
REQUIRED_TOKENS = [
    "INSTITUTIONAL_ROBUST_RULE_FRAMEWORK_ZERO_BASED_REGIME_COMPOSITE_WALK_FORWARD_MONTE_CARLO_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "Zero-Based Parameter Assessment",
    "rolling_percentile",
    "institutional_composite_score",
    "regime_conditioned_threshold",
    "walk_forward",
    "monte_carlo",
    "degrees_of_freedom",
    "_normalize_entry_id",
    "CHOPPY_KILL_REGIMES",
    "REAL_MONEY_EXECUTION_ENABLED = False",
    "LIVE_TRADING_ENABLED = False",
]
FORBIDDEN_RUNTIME_TOKENS = ["send_order", "create_order", "real_order_request_created = True", "live_trading_enabled = True", "api_key_required = True"]
RUNTIME_FILES = [
    "research/institutional_robust_rule_constants.py",
    "research/institutional_robust_rule_engine.py",
    "RUN_CLEANFULL_v0.45.6.11-r6-r2.ps1",
]

def run_audit(root: str | Path = ".") -> dict:
    root = Path(root)
    findings = []
    for f in REQUIRED_FILES:
        p = root / f
        findings.append({"status": "PASS" if p.exists() else "FAIL", "check": "REQUIRED_FILE", "detail": f})
        if p.exists() and p.suffix == ".py":
            try:
                ast.parse(p.read_text(encoding="utf-8"))
                findings.append({"status": "PASS", "check": "AST_PARSE", "detail": f})
            except SyntaxError as exc:
                findings.append({"status": "FAIL", "check": "AST_PARSE", "detail": f"{f}: {exc}"})
    all_text = "\n".join((root / f).read_text(encoding="utf-8", errors="ignore") for f in REQUIRED_FILES if (root / f).exists())
    for token in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if token in all_text else "FAIL", "check": "REQUIRED_TOKEN", "detail": token})
    runtime_text = "\n".join((root / f).read_text(encoding="utf-8", errors="ignore") for f in RUNTIME_FILES if (root / f).exists())
    for token in FORBIDDEN_RUNTIME_TOKENS:
        findings.append({"status": "PASS" if token not in runtime_text else "FAIL", "check": "FORBIDDEN_RUNTIME_TOKEN_ABSENT", "detail": token})
    fail_count = sum(1 for f in findings if f["status"] != "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": len(findings) - fail_count, "fail_count": fail_count, "findings": findings}

if __name__ == "__main__":
    report = run_audit(Path.cwd())
    print(json.dumps(report, indent=2))
    print(f"overall_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    raise SystemExit(0 if report["overall_status"] == "PASS" else 1)
