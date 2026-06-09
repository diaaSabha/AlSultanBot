from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "research/strategy_state_edge_attribution_constants.py",
    "research/strategy_state_edge_attribution_engine.py",
    "tests/test_strategy_state_edge_attribution_static.py",
    "docs/STRATEGY_STATE_EDGE_ATTRIBUTION.md",
    "requirements-strategy-state-edge-attribution.txt",
    "RUN_CLEANFULL_v0.45.6.3.ps1",
]

REQUIRED_TOKENS = [
    "STRATEGY_STATE_EDGE_ATTRIBUTION_DISABLE_MATRIX_VIRTUAL_TRADER_ONLY",
    "STRATEGY_STATE_EDGE_ATTRIBUTION_COMPLETED",
    "strategy_state_edge_attribution.csv",
    "strategy_state_disable_matrix.csv",
    "strategy_state_score_band_attribution.csv",
    "strategy_state_disabled_opportunity_decisions.csv",
    "strategy_state_disabled_virtual_trader_decisions.csv",
    "disabled_cell_reasons.csv",
    "data_driven_disable_matrix_used",
    "build_strategy_state_edge_attribution",
    "build_disable_matrix",
    "apply_disable_matrix",
    "run_intraday_opportunity_virtual_trader",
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
        path = ROOT / rel
        findings.append({"status": "PASS" if path.exists() else "FAIL", "check": "REQUIRED_FILE", "detail": rel})
        if path.suffix == ".py" and path.exists():
            try:
                ast.parse(_read(path))
                findings.append({"status": "PASS", "check": "AST_PARSE", "detail": rel})
            except SyntaxError as exc:
                findings.append({"status": "FAIL", "check": "AST_PARSE", "detail": f"{rel}: {exc}"})

    combined = "\n".join(_read(ROOT / rel) for rel in REQUIRED_FILES if (ROOT / rel).exists())
    code_combined = "\n".join(_read(ROOT / rel) for rel in ["research/strategy_state_edge_attribution_constants.py", "research/strategy_state_edge_attribution_engine.py"] if (ROOT / rel).exists())
    for token in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if token in combined else "FAIL", "check": "REQUIRED_TOKEN", "detail": token})
    for token in FORBIDDEN_TOKENS:
        findings.append({"status": "PASS" if token not in code_combined else "FAIL", "check": "FORBIDDEN_TOKEN_ABSENT", "detail": token})

    fail_count = sum(1 for item in findings if item["status"] != "PASS")
    pass_count = sum(1 for item in findings if item["status"] == "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": pass_count, "fail_count": fail_count, "findings": findings}


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2))
