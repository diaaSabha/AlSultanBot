from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Finding:
    status: str
    check: str
    detail: str


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _ast_ok(path: Path) -> bool:
    try:
        ast.parse(_read(path))
        return True
    except Exception:
        return False


def run_audit() -> dict:
    required_files = [
        ROOT / "research" / "opportunity_filter_validation_constants.py",
        ROOT / "research" / "opportunity_filter_validation_engine.py",
        ROOT / "tests" / "test_opportunity_filter_validation_static.py",
        ROOT / "docs" / "OPPORTUNITY_FILTER_VALIDATION.md",
        ROOT / "requirements-opportunity-filter-validation.txt",
        ROOT / "RUN_CLEANFULL_v0.45.6.1.ps1",
    ]
    findings: List[Finding] = []
    for path in required_files:
        findings.append(Finding("PASS" if path.exists() else "FAIL", "FILE_EXISTS", str(path.relative_to(ROOT))))
    for path in required_files[:3]:
        findings.append(Finding("PASS" if _ast_ok(path) else "FAIL", "AST_PARSE", str(path.relative_to(ROOT))))

    engine = _read(ROOT / "research" / "opportunity_filter_validation_engine.py")
    constants = _read(ROOT / "research" / "opportunity_filter_validation_constants.py")
    docs = _read(ROOT / "docs" / "OPPORTUNITY_FILTER_VALIDATION.md")

    required_engine_tokens = [
        "BASE_READY_DECISION",
        "threshold_sweep",
        "build_score_band_attribution",
        "apply_threshold_config",
        "run_intraday_opportunity_virtual_trader",
        "real_data_only",
        "virtual_trader_enabled",
        "real_money_execution_enabled",
        "real_order_request_created",
        "live_trading_enabled",
    ]
    for token in required_engine_tokens:
        findings.append(Finding("PASS" if token in engine else "FAIL", "ENGINE_TOKEN", token))

    required_constants_tokens = [
        "CleanFull v0.45.6.1",
        "OPPORTUNITY_SCORE_THRESHOLDS",
        "FALSE_ENTRY_RISK_CAPS",
        "REWARD_RISK_MINIMUMS",
        "TIMING_QUALITY_MINIMUMS",
        "MIN_VIRTUAL_ENTERS_FOR_READY",
    ]
    for token in required_constants_tokens:
        findings.append(Finding("PASS" if token in constants else "FAIL", "CONSTANTS_TOKEN", token))

    required_docs_tokens = [
        "Opportunity Filter Validation",
        "Threshold Calibration",
        "Virtual Trader Only",
        "No Real Money Execution",
    ]
    for token in required_docs_tokens:
        findings.append(Finding("PASS" if token in docs else "FAIL", "DOC_TOKEN", token))

    forbidden = ["signed_request", "private_endpoint", "real_order_submitted", "live_trading_enabled = True"]
    code = engine + "\n" + constants
    for token in forbidden:
        findings.append(Finding("PASS" if token not in code else "FAIL", "FORBIDDEN_TOKEN", token))

    fail_count = sum(1 for f in findings if f.status != "PASS")
    result = {
        "audit_name": "audit_opportunity_filter_validation",
        "version": "CleanFull v0.45.6.1",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": sum(1 for f in findings if f.status == "PASS"),
        "fail_count": fail_count,
        "findings": [f.__dict__ for f in findings],
    }
    return result


if __name__ == "__main__":
    report = run_audit()
    print(f"overall_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    for f in report["findings"]:
        if f["status"] != "PASS":
            print(f"FAIL {f['check']}: {f['detail']}")
