"""Static audit for CleanFull v0.45.6.12 expanded sample multi-timeframe validation."""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/expanded_sample_multitimeframe_constants.py",
    "research/expanded_sample_multitimeframe_engine.py",
    "tests/test_expanded_sample_multitimeframe_static.py",
    "docs/EXPANDED_SAMPLE_MULTI_TIMEFRAME_ROBUSTNESS_VALIDATION.md",
    "requirements-expanded-sample-multitimeframe.txt",
    "RUN_CLEANFULL_v0.45.6.12.ps1",
]
REQUIRED_TOKENS = [
    "EXPANDED_SAMPLE_SIZE_MULTI_TIMEFRAME_ROBUSTNESS_VALIDATION_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "expanded_sample_multitimeframe_robustness_report.json",
    "expanded_sample_source_file_inventory.csv",
    "expanded_sample_multitimeframe_validation_events.csv",
    "expanded_sample_symbol_attribution.csv",
    "expanded_sample_timeframe_attribution.csv",
    "expanded_sample_market_state_attribution.csv",
    "expanded_sample_leave_one_symbol_out.csv",
    "expanded_sample_period_stability.csv",
    "prepared_timeframe_count",
    "expanded_candle_record_count",
    "EXPANDED_SAMPLE_MULTI_TIMEFRAME_ROBUSTNESS_READY_FOR_PORTFOLIO_CAP_REVIEW",
]
RUNTIME_FILES_FOR_FORBIDDEN_SCAN = [
    "research/expanded_sample_multitimeframe_constants.py",
    "research/expanded_sample_multitimeframe_engine.py",
    "RUN_CLEANFULL_v0.45.6.12.ps1",
]
FORBIDDEN_TOKENS = [
    "send" + "_order",
    "create" + "_order",
    "real_order_request_created = True",
    "live_trading_enabled = True",
    "api_key_required = True",
    "requests.get",
    "requests.post",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def audit() -> Dict[str, object]:
    findings: List[Dict[str, str]] = []
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        exists = path.exists()
        findings.append({"status": "PASS" if exists else "FAIL", "check": "REQUIRED_FILE", "detail": rel})
        if exists and path.suffix == ".py":
            try:
                ast.parse(_read(path), filename=str(path))
                findings.append({"status": "PASS", "check": "AST_PARSE", "detail": rel})
            except SyntaxError as exc:
                findings.append({"status": "FAIL", "check": "AST_PARSE", "detail": f"{rel}: {exc}"})

    combined = "\n".join(_read(ROOT / rel) for rel in REQUIRED_FILES if (ROOT / rel).exists())
    for token in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if token in combined else "FAIL", "check": "REQUIRED_TOKEN", "detail": token})

    runtime_text = "\n".join(_read(ROOT / rel) for rel in RUNTIME_FILES_FOR_FORBIDDEN_SCAN if (ROOT / rel).exists())
    for token in FORBIDDEN_TOKENS:
        findings.append({"status": "PASS" if token not in runtime_text else "FAIL", "check": "FORBIDDEN_TOKEN_ABSENT", "detail": token})

    fail_count = sum(1 for f in findings if f["status"] == "FAIL")
    pass_count = sum(1 for f in findings if f["status"] == "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": pass_count, "fail_count": fail_count, "findings": findings}


def main() -> None:
    report = audit()
    print(f"overall_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    for finding in report["findings"]:
        print(f"{finding['status']}|{finding['check']}|{finding['detail']}")


if __name__ == "__main__":
    main()
