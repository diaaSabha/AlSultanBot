from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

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


def run_audit() -> Dict[str, object]:
    findings: List[Finding] = []
    required_files = [
        "research/intraday_opportunity_scoring_constants.py",
        "research/intraday_opportunity_scoring_engine.py",
        "research/intraday_opportunity_virtual_trader.py",
        "tests/test_intraday_opportunity_scoring_static.py",
        "tools/audit_intraday_opportunity_scoring.py",
        "docs/INTRADAY_OPPORTUNITY_SCORING_ENGINE.md",
        "RUN_CLEANFULL_v0.45.6.0.ps1",
        "requirements-intraday-opportunity-scoring.txt",
    ]
    for rel in required_files:
        path = ROOT / rel
        findings.append(Finding("PASS" if path.exists() else "FAIL", "FILE_EXISTS", rel))

    py_files = [ROOT / rel for rel in required_files if rel.endswith(".py")]
    for path in py_files:
        findings.append(Finding("PASS" if _ast_ok(path) else "FAIL", "AST_PARSE", str(path.relative_to(ROOT))))

    engine = _read(ROOT / "research/intraday_opportunity_scoring_engine.py")
    virtual = _read(ROOT / "research/intraday_opportunity_virtual_trader.py")
    constants = _read(ROOT / "research/intraday_opportunity_scoring_constants.py")

    required_tokens = [
        "setup_quality_score",
        "entry_quality_score",
        "volatility_quality_score",
        "liquidity_quality_score",
        "false_entry_risk_score",
        "reward_risk_score",
        "timing_quality_score",
        "opportunity_score",
        "ADAPTIVE_STRATEGY_SELECTOR_READY_FOR_OPPORTUNITY_SCORING_REVIEW",
        "INTRADAY_OPPORTUNITY_SCORING_READY_FOR_FILTER_VALIDATION_REVIEW",
        "real_money_execution_enabled",
        "real_order_request_created",
        "live_trading_enabled",
    ]
    for token in required_tokens:
        findings.append(Finding("PASS" if token in engine else "FAIL", "ENGINE_TOKEN", token))

    for token in ["OPPORTUNITY_VIRTUAL_ENTER", "OPPORTUNITY_VIRTUAL_EXIT", "OPPORTUNITY_VIRTUAL_SKIP", "false_entry_risk_score"]:
        findings.append(Finding("PASS" if token in virtual else "FAIL", "VIRTUAL_TRADER_TOKEN", token))

    for token in ["STRATEGY_SCORE_MINIMUMS", "STATE_SCORE_MULTIPLIERS", "OPPORTUNITY_VIRTUAL_CANDIDATE_APPROVED"]:
        findings.append(Finding("PASS" if token in constants else "FAIL", "CONSTANTS_TOKEN", token))

    forbidden = ["send_order", "create_order", "signed_request", "private_endpoint", "live_trading_enabled=True", "real_money_execution_enabled=True"]
    combined = "\n".join([engine, virtual, constants])
    for pattern in forbidden:
        findings.append(Finding("PASS" if pattern not in combined else "FAIL", "FORBIDDEN_PATTERN", pattern))

    fail_count = sum(1 for f in findings if f.status != "PASS")
    report = {
        "audit_name": "INTRADAY_OPPORTUNITY_SCORING_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": sum(1 for f in findings if f.status == "PASS"),
        "fail_count": fail_count,
        "findings": [f.__dict__ for f in findings],
    }
    return report


if __name__ == "__main__":
    report = run_audit()
    print(f"overall_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    if report["fail_count"]:
        for f in report["findings"]:
            if f["status"] != "PASS":
                print(f"FAIL {f['check']}: {f['detail']}")
