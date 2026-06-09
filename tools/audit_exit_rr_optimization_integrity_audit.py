"""Static audit for CleanFull v0.45.6.8."""
from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "research/exit_rr_optimization_integrity_constants.py",
    "research/exit_rr_optimization_integrity_engine.py",
    "tests/test_exit_rr_optimization_integrity_static.py",
    "docs/EXIT_RR_OPTIMIZATION_INTEGRITY_AUDIT.md",
    "requirements-exit-rr-optimization-integrity.txt",
    "RUN_CLEANFULL_v0.45.6.8.ps1",
]

REQUIRED_TOKENS = [
    "EXIT_RR_OPTIMIZATION_INTEGRITY_AUDIT_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "Forward-Looking Exit/R:R Review",
    "integrity_passed",
    "PNL_RECONCILIATION_WITH_SOURCE_REPORT",
    "NO_FUTURE_OR_LOOKAHEAD_COLUMNS",
    "REVIEW_ROWS_PER_TRADE_BOUND",
    "source_exit_rr_baseline_locked_if_optimization_underperforms",
    "HARD_EXIT",
    "TRAILING_ACTIVATION",
    "virtual_trader_only",
]

FORBIDDEN_TOKENS = [
    "send_order",
    "create_order",
    "real_order_request_created = True",
    "live_trading_enabled = True",
    "api_key_required = True",
    "signed_request",
    "private_endpoint",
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

    combined = "\n".join(_read(ROOT / rel) for rel in REQUIRED_FILES if (ROOT / rel).exists())
    for token in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if token in combined else "FAIL", "check": "REQUIRED_TOKEN", "detail": token})

    for token in FORBIDDEN_TOKENS:
        findings.append({"status": "PASS" if token not in combined else "FAIL", "check": "FORBIDDEN_TOKEN_ABSENT", "detail": token})

    fail_count = sum(1 for item in findings if item["status"] == "FAIL")
    return {
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": sum(1 for item in findings if item["status"] == "PASS"),
        "fail_count": fail_count,
        "findings": findings,
    }


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2))
