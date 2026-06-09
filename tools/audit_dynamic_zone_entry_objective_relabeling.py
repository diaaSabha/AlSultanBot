"""Static audit for CleanFull v0.45.6.11-r4 Dynamic Zone Entry Objective Relabeling."""
from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/dynamic_zone_entry_objective_constants.py",
    "research/dynamic_zone_entry_objective_engine.py",
    "tools/audit_dynamic_zone_entry_objective_relabeling.py",
    "tests/test_dynamic_zone_entry_objective_relabeling_static.py",
    "docs/DYNAMIC_ZONE_ENTRY_OBJECTIVE_RELABELING.md",
    "requirements-dynamic-zone-entry-objective.txt",
    "RUN_CLEANFULL_v0.45.6.11-r4.ps1",
]
REQUIRED_TOKENS = [
    "DYNAMIC_ZONE_ENTRY_OBJECTIVE_RELABELING_MFE_MAE_FORENSICS_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "LABEL_TP1_BEFORE_DSL",
    "LABEL_DSL_BEFORE_TP1",
    "LABEL_MFE_REACHED_1R",
    "LABEL_STRUCTURAL_TARGET_REACHABLE",
    "LABEL_GOOD_DYNAMIC_ZONE_ENTRY",
    "P(TP1 before DSL)",
    "MFE_R",
    "MAE_R",
    "QUIET_RANGE_EDGE_REJECTION",
    "QUIET_RANGE_MIDDLE_NO_TRADE",
    "QUIET_RANGE_BREAKOUT_RISK",
    "dynamic_zone_entry_objective_dataset.csv",
    "dynamic_zone_feature_signal_correlation.csv",
    "dynamic_zone_target_recommendations.csv",
]
FORBIDDEN_RUNTIME_TOKENS = [
    "send_order",
    "create_order",
    "real_order_request_created = True",
    "live_trading_enabled = True",
    "api_key_required = True",
]
RUNTIME_FILES = [
    "research/dynamic_zone_entry_objective_constants.py",
    "research/dynamic_zone_entry_objective_engine.py",
    "RUN_CLEANFULL_v0.45.6.11-r4.ps1",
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
        findings.append({"status": "PASS" if token not in runtime_text else "FAIL", "check": "FORBIDDEN_TOKEN_ABSENT", "detail": token})
    fail_count = sum(1 for item in findings if item["status"] != "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": len(findings) - fail_count, "fail_count": fail_count, "findings": findings}


if __name__ == "__main__":
    report = audit()
    print(json.dumps(report, indent=2))
    print(f"overall_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    raise SystemExit(0 if report["overall_status"] == "PASS" else 1)
