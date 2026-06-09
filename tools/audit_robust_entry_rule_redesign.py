"""Static audit for CleanFull v0.45.6.11-r3 Robust Entry Rule Redesign."""
from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/robust_entry_rule_redesign_constants.py",
    "research/robust_entry_rule_redesign_engine.py",
    "tests/test_robust_entry_rule_redesign_static.py",
    "tools/audit_robust_entry_rule_redesign.py",
    "docs/ROBUST_ENTRY_RULE_REDESIGN.md",
    "requirements-robust-entry-rule-redesign.txt",
    "RUN_CLEANFULL_v0.45.6.11-r3.ps1",
]
REQUIRED_TOKENS = [
    "ROBUST_ENTRY_RULE_REDESIGN_DYNAMIC_ZONE_EXIT_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "GENERAL_CONFIDENCE_GEOMETRY_RULES_NOT_PNL_ONLY_CELL_DISABLE",
    "symbol_specific_disable_used",
    "pnl_only_cell_disable_used",
    "worst_cell_disable_used",
    "dynamic_margin",
    "initial_risk_atr",
    "structural_rr",
    "QUIET_RANGE_STRUCTURAL_GUARD",
    "ROBUST_ENTRY_RULE_REDESIGN_READY_FOR_FORWARD_REVALIDATION",
]
FORBIDDEN_RUNTIME_TOKENS = [
    "send_order(",
    "create_order(",
    "real_order_request_created = True",
    "live_trading_enabled = True",
    "api_key_required = True",
]
RUNTIME_FILES = [
    "research/robust_entry_rule_redesign_constants.py",
    "research/robust_entry_rule_redesign_engine.py",
    "RUN_CLEANFULL_v0.45.6.11-r3.ps1",
]


def audit() -> Dict[str, object]:
    findings: List[Dict[str, str]] = []
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        findings.append({"status": "PASS" if path.exists() else "FAIL", "check": "REQUIRED_FILE", "detail": rel})
        if path.exists() and path.suffix == ".py":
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
    fail_count = sum(1 for f in findings if f["status"] != "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": len(findings) - fail_count, "fail_count": fail_count, "findings": findings}


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
