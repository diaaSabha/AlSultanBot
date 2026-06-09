from __future__ import annotations

import ast
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List


@dataclass
class Finding:
    status: str
    check: str
    detail: str


REQUIRED_FILES = [
    "research/expanded_dynamic_threshold_revalidation_constants.py",
    "research/expanded_dynamic_threshold_revalidation_engine.py",
    "tests/test_expanded_dynamic_threshold_revalidation_static.py",
    "docs/EXPANDED_DYNAMIC_THRESHOLD_REVALIDATION.md",
    "requirements-expanded-dynamic-threshold-revalidation.txt",
    "RUN_CLEANFULL_v0.45.6.5.ps1",
]
REQUIRED_TOKENS = [
    "EXPANDED_DYNAMIC_THRESHOLD_REVALIDATION_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "dynamic_threshold_computation_enabled",
    "regime_aware_thresholds_enabled",
    "manual_thresholds_used_for_trading",
    "manual_values_used_as_guardrails_only",
    "expanded_dynamic_threshold_matrix.csv",
    "expanded_score_band_performance_by_regime.csv",
    "expanded_dynamic_threshold_cell_attribution.csv",
    "expanded_dynamic_threshold_decisions.csv",
    "expanded_dynamic_threshold_virtual_trader_decisions.csv",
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


def run_audit() -> dict:
    findings: List[Finding] = []
    for rel in REQUIRED_FILES:
        p = Path(rel)
        findings.append(Finding("PASS" if p.exists() else "FAIL", "REQUIRED_FILE", rel))
        if p.suffix == ".py" and p.exists():
            try:
                ast.parse(_read(p))
                findings.append(Finding("PASS", "AST_PARSE", rel))
            except SyntaxError as exc:
                findings.append(Finding("FAIL", "AST_PARSE", f"{rel}: {exc}"))

    corpus = "\n".join(_read(Path(rel)) for rel in REQUIRED_FILES if Path(rel).exists() and not rel.startswith("tools/") and not rel.startswith("tests/"))
    for token in REQUIRED_TOKENS:
        findings.append(Finding("PASS" if token in corpus else "FAIL", "REQUIRED_TOKEN", token))
    for token in FORBIDDEN_TOKENS:
        findings.append(Finding("PASS" if token not in corpus else "FAIL", "FORBIDDEN_TOKEN_ABSENT", token))

    fail_count = sum(1 for f in findings if f.status != "PASS")
    return {
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": sum(1 for f in findings if f.status == "PASS"),
        "fail_count": fail_count,
        "findings": [asdict(f) for f in findings],
    }


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2, ensure_ascii=False))
