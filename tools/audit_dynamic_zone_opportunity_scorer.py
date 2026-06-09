"""Static audit for CleanFull v0.45.6.11-r5 MFE/MAE Opportunity Scorer."""
from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/dynamic_zone_opportunity_scorer_constants.py",
    "research/dynamic_zone_opportunity_scorer_engine.py",
    "tools/audit_dynamic_zone_opportunity_scorer.py",
    "tests/test_dynamic_zone_opportunity_scorer_static.py",
    "docs/DYNAMIC_ZONE_OPPORTUNITY_SCORER.md",
    "requirements-dynamic-zone-opportunity-scorer.txt",
    "RUN_CLEANFULL_v0.45.6.11-r5.ps1",
]
REQUIRED_TOKENS = [
    "MFE_MAE_OPPORTUNITY_SCORER_DYNAMIC_ZONE_ENTRY_QUALITY_ENGINE_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "class OpportunityScorer",
    "def calculate_historical_efficiency",
    "def predict_opportunity_score",
    "MFE_Ratio",
    "MAE_Ratio",
    "Efficiency_Score",
    "mfe_ratio",
    "mae_ratio",
    "efficiency_score",
    "mfe_mae_opportunity_score",
    "SNIPER_SETUP",
    "STANDARD_SETUP",
    "TRASH_SETUP_VETO",
    "historical_mu_mfe_ratio_used",
    "historical_mu_mae_ratio_used",
    "volatility_penalty",
    "label_tp1_before_dsl",
    "label_dsl_before_tp1",
]
FORBIDDEN_RUNTIME_TOKENS = [
    "send_order",
    "create_order",
    "real_order_request_created = True",
    "live_trading_enabled = True",
    "api_key_required = True",
    "private_endpoint_used = True",
]
RUNTIME_FILES = [
    "research/dynamic_zone_opportunity_scorer_constants.py",
    "research/dynamic_zone_opportunity_scorer_engine.py",
    "RUN_CLEANFULL_v0.45.6.11-r5.ps1",
]


def run_audit() -> dict:
    findings = []
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        exists = path.exists()
        findings.append({"status": "PASS" if exists else "FAIL", "check": "REQUIRED_FILE", "detail": rel})
        if exists and path.suffix == ".py":
            try:
                ast.parse(path.read_text(encoding="utf-8"))
                findings.append({"status": "PASS", "check": "AST_PARSE", "detail": rel})
            except SyntaxError as exc:
                findings.append({"status": "FAIL", "check": "AST_PARSE", "detail": f"{rel}: {exc}"})
    combined = "\n".join((ROOT / rel).read_text(encoding="utf-8", errors="ignore") for rel in REQUIRED_FILES if (ROOT / rel).exists())
    for tok in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if tok in combined else "FAIL", "check": "REQUIRED_TOKEN", "detail": tok})
    runtime_text = "\n".join((ROOT / rel).read_text(encoding="utf-8", errors="ignore") for rel in RUNTIME_FILES if (ROOT / rel).exists())
    for tok in FORBIDDEN_RUNTIME_TOKENS:
        findings.append({"status": "PASS" if tok not in runtime_text else "FAIL", "check": "FORBIDDEN_TOKEN_ABSENT", "detail": tok})
    fail_count = sum(1 for f in findings if f["status"] != "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": len(findings) - fail_count, "fail_count": fail_count, "findings": findings}


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2))
