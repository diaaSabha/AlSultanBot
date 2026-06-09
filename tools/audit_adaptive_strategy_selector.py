from __future__ import annotations

import ast
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "research/adaptive_strategy_selector_constants.py",
    "research/adaptive_strategy_permission_matrix.py",
    "research/adaptive_strategy_virtual_trader.py",
    "research/adaptive_strategy_selector_engine.py",
    "tests/test_adaptive_strategy_selector_static.py",
    "docs/ADAPTIVE_STRATEGY_SELECTOR.md",
    "RUN_CLEANFULL_v0.45.5.0.ps1",
]

REQUIRED_TOKENS = {
    "research/adaptive_strategy_selector_engine.py": [
        "MARKET_STATE_ENGINE_READY_FOR_STRATEGY_SELECTOR_REVIEW",
        "SELECTOR_VIRTUAL_CANDIDATE",
        "ADAPTIVE_STRATEGY_SELECTOR_READY_FOR_OPPORTUNITY_SCORING_REVIEW",
        "real_money_execution_enabled",
        "real_order_request_created",
        "live_trading_enabled",
        "strategy_permission_matrix.csv",
        "adaptive_strategy_virtual_trader_decisions.csv",
    ],
    "research/adaptive_strategy_permission_matrix.py": [
        "QUIET_BULL",
        "VOLATILE_BULL",
        "QUIET_BEAR",
        "VOLATILE_BEAR",
        "QUIET_RANGE",
        "CHOPPY_RANDOM_WALK",
        "Kill switch",
    ],
    "research/adaptive_strategy_virtual_trader.py": [
        "ADAPTIVE_VIRTUAL_ENTER",
        "ADAPTIVE_VIRTUAL_EXIT",
        "ADAPTIVE_VIRTUAL_SKIP",
        "max_holding_bars",
    ],
}

FORBIDDEN_TOKENS = [
    "create_order",
    "futures_create_order",
    "signed_request",
    "api_secret",
    "real_order_submitted",
    "live_trading_enabled = True",
    "real_money_execution_enabled = True",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def run_audit() -> Dict[str, object]:
    findings: List[Dict[str, str]] = []
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        findings.append({"status": "PASS" if path.exists() else "FAIL", "check": "FILE_EXISTS", "detail": rel})
        if path.exists() and path.suffix == ".py":
            try:
                ast.parse(_read(path))
                findings.append({"status": "PASS", "check": "AST_PARSE", "detail": rel})
            except SyntaxError as exc:
                findings.append({"status": "FAIL", "check": "AST_PARSE", "detail": f"{rel}: {exc}"})

    for rel, tokens in REQUIRED_TOKENS.items():
        text = _read(ROOT / rel)
        for token in tokens:
            findings.append({"status": "PASS" if token in text else "FAIL", "check": "REQUIRED_TOKEN", "detail": f"{rel}: {token}"})

    code_files = list((ROOT / "research").glob("adaptive_strategy*.py"))
    for token in FORBIDDEN_TOKENS:
        offenders = [str(p.relative_to(ROOT)) for p in code_files if token in _read(p)]
        findings.append({"status": "PASS" if not offenders else "FAIL", "check": "FORBIDDEN_TOKEN_ABSENT", "detail": f"{token}: {offenders}"})

    fail_count = sum(1 for f in findings if f["status"] != "PASS")
    return {
        "audit_name": "ADAPTIVE_STRATEGY_SELECTOR_AUDIT",
        "version": "CleanFull v0.45.5.0",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": sum(1 for f in findings if f["status"] == "PASS"),
        "fail_count": fail_count,
        "findings": findings,
    }


if __name__ == "__main__":
    report = run_audit()
    print(f"overall_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    for finding in report["findings"]:
        if finding["status"] != "PASS":
            print(f"FAIL {finding['check']} {finding['detail']}")
