from __future__ import annotations

import ast
import json
from dataclasses import asdict, dataclass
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
    except SyntaxError:
        return False


def run_audit() -> dict:
    findings: List[Finding] = []
    required = [
        "research/expanded_replay_coverage_validation_constants.py",
        "research/expanded_replay_coverage_validation_engine.py",
        "tests/test_expanded_replay_coverage_validation_static.py",
        "docs/EXPANDED_REPLAY_COVERAGE_VALIDATION.md",
        "requirements-expanded-replay-coverage-validation.txt",
        "RUN_CLEANFULL_v0.45.6.4.ps1",
    ]
    for rel in required:
        path = ROOT / rel
        findings.append(Finding("PASS" if path.exists() else "FAIL", "REQUIRED_FILE", rel))
        if path.suffix == ".py" and path.exists():
            findings.append(Finding("PASS" if _ast_ok(path) else "FAIL", "AST_PARSE", rel))

    combined = "\n".join(_read(ROOT / rel) for rel in required if (ROOT / rel).exists())
    code_and_docs = "\n".join(_read(ROOT / rel) for rel in required if (ROOT / rel).exists() and not rel.startswith("tools/") and not rel.startswith("tests/"))
    required_tokens = [
        "EXPANDED_REPLAY_COVERAGE_VALIDATION_REAL_DATA_ONLY_VIRTUAL_TRADER_ONLY",
        "Expanded Replay Coverage Validation",
        "prepared_real_data_sample",
        "run_professional_market_state_engine",
        "run_adaptive_strategy_selector",
        "run_intraday_opportunity_scoring",
        "run_strategy_state_edge_attribution",
        "expanded_source_sample_manifest.csv",
        "expanded_replay_coverage_validation_report.json",
        "synthetic_data_created",
        "real_money_execution_enabled",
        "virtual_trader_enabled",
    ]
    for token in required_tokens:
        findings.append(Finding("PASS" if token in combined else "FAIL", "REQUIRED_TOKEN", token))

    forbidden = ["send_order", "create_order", "real_order_request_created = True", "live_trading_enabled = True", "api_key_required = True"]
    for token in forbidden:
        findings.append(Finding("PASS" if token not in code_and_docs else "FAIL", "FORBIDDEN_TOKEN_ABSENT", token))

    fail_count = sum(1 for f in findings if f.status != "PASS")
    return {
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": sum(1 for f in findings if f.status == "PASS"),
        "fail_count": fail_count,
        "findings": [asdict(f) for f in findings],
    }


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2))
