from __future__ import annotations

import ast
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "research/dynamic_opportunity_threshold_constants.py",
    "research/dynamic_opportunity_threshold_engine.py",
    "tests/test_dynamic_opportunity_threshold_static.py",
    "docs/DYNAMIC_OPPORTUNITY_THRESHOLD_ENGINE.md",
    "requirements-dynamic-opportunity-thresholds.txt",
    "RUN_CLEANFULL_v0.45.6.2.ps1",
]
REQUIRED_TOKENS = [
    "REGIME_AWARE_DYNAMIC_OPPORTUNITY_THRESHOLD_ENGINE_VIRTUAL_TRADER_ONLY",
    "manual_thresholds_used_for_trading",
    "manual_values_used_as_guardrails_only",
    "dynamic_threshold_computation_enabled",
    "regime_aware_thresholds_enabled",
    "dynamic_threshold_matrix.csv",
    "score_band_performance_by_regime.csv",
    "strategy_state_threshold_attribution.csv",
    "dynamic_threshold_decisions.csv",
    "dynamic_threshold_virtual_trader_decisions.csv",
    "run_intraday_opportunity_virtual_trader",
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
        p = ROOT / rel
        findings.append(Finding("PASS" if p.exists() else "FAIL", "REQUIRED_FILE", rel))
        if p.suffix == ".py" and p.exists():
            try:
                ast.parse(_read(p))
                findings.append(Finding("PASS", "AST_PARSE", rel))
            except SyntaxError as exc:
                findings.append(Finding("FAIL", "AST_PARSE", f"{rel}: {exc}"))
    joined = "\n".join(_read(ROOT / rel) for rel in REQUIRED_FILES if (ROOT / rel).exists())
    for token in REQUIRED_TOKENS:
        findings.append(Finding("PASS" if token in joined else "FAIL", "REQUIRED_TOKEN", token))
    for token in FORBIDDEN_TOKENS:
        findings.append(Finding("PASS" if token not in joined else "FAIL", "FORBIDDEN_TOKEN_ABSENT", token))
    fail_count = sum(1 for f in findings if f.status != "PASS")
    report = {
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": sum(1 for f in findings if f.status == "PASS"),
        "fail_count": fail_count,
        "findings": [asdict(f) for f in findings],
    }
    return report


if __name__ == "__main__":
    report = run_audit()
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["overall_status"] == "PASS" else 1)
