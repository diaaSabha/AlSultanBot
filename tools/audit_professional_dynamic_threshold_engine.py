from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Dict, List

REQUIRED_FILES = [
    "research/professional_dynamic_threshold_constants.py",
    "research/professional_dynamic_threshold_engine.py",
    "tests/test_professional_dynamic_threshold_static.py",
    "docs/PROFESSIONAL_DYNAMIC_THRESHOLD_ENGINE.md",
    "requirements-professional-dynamic-threshold-engine.txt",
    "RUN_CLEANFULL_v0.45.6.6-r2.ps1",
]

REQUIRED_TOKENS = [
    "PROFESSIONAL_DYNAMIC_THRESHOLD_ENGINE_AI_LEARNED_K_OPTIMIZED_WEIGHTS_VOLATILITY_AI_EQUITY_FEEDBACK_VIRTUAL_TRADER_ONLY",
    "XGBRegressor",
    "ai_learned_k_multiplier",
    "optimized_weight_search_enabled",
    "volatility_adjusted_threshold_enabled",
    "ai_confidence_threshold_enabled",
    "equity_curve_feedback_loop_enabled",
    "do_no_harm_baseline_protection_enabled",
    "Threshold_Price = rolling_mean_price +/- (AI_learned_K * sigma_dynamic)",
    "Penalty = max(0, (Peak_Equity - Current_Equity) / Peak_Equity)",
    "baseline_protection_passed",
]

FORBIDDEN_TOKENS = [
    "send_order",
    "create_order",
    "real_order_request_created = True",
    "live_trading_enabled = True",
    "api_key_required = True",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def run_audit() -> Dict[str, object]:
    findings: List[Dict[str, str]] = []
    for rel in REQUIRED_FILES:
        path = Path(rel)
        findings.append({"status": "PASS" if path.exists() else "FAIL", "check": "REQUIRED_FILE", "detail": rel})
        if path.suffix == ".py" and path.exists():
            try:
                ast.parse(_read(path))
                findings.append({"status": "PASS", "check": "AST_PARSE", "detail": rel})
            except SyntaxError as exc:
                findings.append({"status": "FAIL", "check": "AST_PARSE", "detail": f"{rel}: {exc}"})

    scan_files = [rel for rel in REQUIRED_FILES if rel.startswith("research/") or rel.startswith("docs/") or rel.endswith(".ps1")]
    combined = "\n".join(_read(Path(rel)) for rel in scan_files if Path(rel).exists())
    for token in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if token in combined else "FAIL", "check": "REQUIRED_TOKEN", "detail": token})
    for token in FORBIDDEN_TOKENS:
        findings.append({"status": "PASS" if token not in combined else "FAIL", "check": "FORBIDDEN_TOKEN_ABSENT", "detail": token})

    fail_count = sum(1 for f in findings if f["status"] != "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": len(findings) - fail_count, "fail_count": fail_count, "findings": findings}


def main() -> None:
    print(json.dumps(run_audit(), indent=2))


if __name__ == "__main__":
    main()
