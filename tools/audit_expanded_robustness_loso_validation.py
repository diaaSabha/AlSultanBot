from __future__ import annotations

import ast
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "research/expanded_robustness_loso_constants.py",
    "research/expanded_robustness_loso_engine.py",
    "tests/test_expanded_robustness_loso_static.py",
    "docs/EXPANDED_ROBUSTNESS_LOSO_VALIDATION.md",
    "requirements-expanded-robustness-loso.txt",
    "RUN_CLEANFULL_v0.45.6.11.ps1",
]

REQUIRED_TOKENS = [
    "EXPANDED_ROBUSTNESS_LOSO_VALIDATION_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "leave_one_symbol_out_validation.csv",
    "expanded_robustness_symbol_attribution.csv",
    "expanded_robustness_timeframe_attribution.csv",
    "expanded_robustness_market_state_attribution.csv",
    "pnl_without_leading_symbol_points",
    "leading_symbol_pnl_concentration_percent",
    "EXPANDED_ROBUSTNESS_LOSO_READY_FOR_PORTFOLIO_CAP_REVIEW",
]

FORBIDDEN_TOKENS = [
    "send_order",
    "create_order",
    "real_order_request_created = True",
    "live_trading_enabled = True",
    "api_key_required = True",
]

@dataclass
class Finding:
    status: str
    check: str
    detail: str


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def run_audit() -> dict:
    findings: List[Finding] = []
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        findings.append(Finding("PASS" if path.exists() else "FAIL", "REQUIRED_FILE", rel))
        if path.suffix == ".py" and path.exists():
            try:
                ast.parse(_read(path))
                findings.append(Finding("PASS", "AST_PARSE", rel))
            except SyntaxError as exc:
                findings.append(Finding("FAIL", "AST_PARSE", f"{rel}: {exc}"))

    combined = "\n".join(_read(ROOT / rel) for rel in REQUIRED_FILES if (ROOT / rel).exists())
    runtime_scan_files = [
        "research/expanded_robustness_loso_constants.py",
        "research/expanded_robustness_loso_engine.py",
        "RUN_CLEANFULL_v0.45.6.11.ps1",
    ]
    runtime_text = "\n".join(_read(ROOT / rel) for rel in runtime_scan_files if (ROOT / rel).exists())

    for token in REQUIRED_TOKENS:
        findings.append(Finding("PASS" if token in combined else "FAIL", "REQUIRED_TOKEN", token))
    for token in FORBIDDEN_TOKENS:
        findings.append(Finding("PASS" if token not in runtime_text else "FAIL", "FORBIDDEN_TOKEN_ABSENT", token))

    fail_count = sum(1 for f in findings if f.status != "PASS")
    return {
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": sum(1 for f in findings if f.status == "PASS"),
        "fail_count": fail_count,
        "findings": [asdict(f) for f in findings],
    }

if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2))
