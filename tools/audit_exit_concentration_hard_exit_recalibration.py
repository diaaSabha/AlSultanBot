from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "research/exit_concentration_hard_exit_recalibration_constants.py",
    "research/exit_concentration_hard_exit_recalibration_engine.py",
    "tests/test_exit_concentration_hard_exit_recalibration_static.py",
    "docs/EXIT_CONCENTRATION_HARD_EXIT_RECALIBRATION.md",
    "requirements-exit-concentration-hard-exit-recalibration.txt",
    "RUN_CLEANFULL_v0.45.6.10.ps1",
]
REQUIRED_TOKENS = [
    "EXIT_CONCENTRATION_HARD_EXIT_RECALIBRATION_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "MAX_HARD_EXIT_SHARE_PERCENT",
    "MAX_SINGLE_SYMBOL_PNL_CONCENTRATION_PERCENT",
    "HARD_EXIT_CONVERTED_TO_STAGED_EXIT",
    "exit_symbol_concentration_report.csv",
    "exit_concentration_recalibrated_decisions.csv",
    "source_baseline_retained_under_safety_recalibration",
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


def run_audit() -> dict:
    findings = []
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        findings.append({"status": "PASS" if path.exists() else "FAIL", "check": "REQUIRED_FILE", "detail": rel})
        if path.suffix == ".py" and path.exists():
            try:
                ast.parse(_read(path))
                findings.append({"status": "PASS", "check": "AST_PARSE", "detail": rel})
            except SyntaxError as exc:
                findings.append({"status": "FAIL", "check": "AST_PARSE", "detail": f"{rel}: {exc}"})
    engine_text = _read(ROOT / "research/exit_concentration_hard_exit_recalibration_engine.py") + _read(ROOT / "research/exit_concentration_hard_exit_recalibration_constants.py")
    for token in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if token in engine_text else "FAIL", "check": "REQUIRED_TOKEN", "detail": token})
    for token in FORBIDDEN_TOKENS:
        findings.append({"status": "PASS" if token not in engine_text else "FAIL", "check": "FORBIDDEN_TOKEN_ABSENT", "detail": token})
    fail_count = sum(1 for item in findings if item["status"] != "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": len(findings) - fail_count, "fail_count": fail_count, "findings": findings}


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2))
