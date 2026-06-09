"""Static audit for CleanFull v0.45.6.10-r3 Entry Recalibration Forward Revalidation."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "research/entry_recalibration_forward_revalidation_constants.py",
    "research/entry_recalibration_forward_revalidation_engine.py",
    "tests/test_entry_recalibration_forward_revalidation_static.py",
    "docs/ENTRY_RECALIBRATION_FORWARD_REVALIDATION.md",
    "requirements-entry-recalibration-forward-revalidation.txt",
    "RUN_CLEANFULL_v0.45.6.10-r3.ps1",
]

REQUIRED_TOKENS = [
    "FORWARD_REVALIDATION_FOR_ENTRY_RECALIBRATED_DYNAMIC_ZONE_EXIT_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "ENTRY_RECALIBRATION_FORWARD_REVALIDATION_COMPLETED",
    "ENTRY_RECALIBRATION_FORWARD_REVALIDATION_READY_FOR_EXPANDED_SAMPLE_RETEST",
    "DISABLE_WORST_3_CELLS",
    "forward_window_id",
    "MIN_TRAIN_WINDOWS",
    "forward_revalidated_oos_net_pnl_points",
    "forward_oos_pnl_difference_vs_baseline_points",
    "oos_positive_window_share_percent",
    "entry_recalibration_forward_window_metrics.csv",
    "entry_recalibration_forward_disabled_cells.csv",
]

FORBIDDEN_RUNTIME_TOKENS = [
    "send_order(",
    "create_order(",
    "real_order_request_created = True",
    "live_trading_enabled = True",
    "api_key_required = True",
    "signed_request",
    "private endpoint",
]

RUNTIME_FILES = [
    "research/entry_recalibration_forward_revalidation_constants.py",
    "research/entry_recalibration_forward_revalidation_engine.py",
    "RUN_CLEANFULL_v0.45.6.10-r3.ps1",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""


def run_audit() -> Dict[str, object]:
    findings: List[Dict[str, str]] = []
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        findings.append({"status": "PASS" if path.exists() else "FAIL", "check": "REQUIRED_FILE", "detail": rel})
        if path.exists() and rel.endswith(".py"):
            try:
                ast.parse(_read(path))
                findings.append({"status": "PASS", "check": "AST_PARSE", "detail": rel})
            except SyntaxError as exc:
                findings.append({"status": "FAIL", "check": "AST_PARSE", "detail": f"{rel}: {exc}"})

    combined = "\n".join(_read(ROOT / rel) for rel in REQUIRED_FILES if (ROOT / rel).exists())
    for token in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if token in combined else "FAIL", "check": "REQUIRED_TOKEN", "detail": token})

    runtime_text = "\n".join(_read(ROOT / rel) for rel in RUNTIME_FILES if (ROOT / rel).exists())
    for token in FORBIDDEN_RUNTIME_TOKENS:
        findings.append({"status": "PASS" if token not in runtime_text else "FAIL", "check": "FORBIDDEN_TOKEN_ABSENT", "detail": token})

    fail_count = sum(1 for item in findings if item["status"] == "FAIL")
    pass_count = sum(1 for item in findings if item["status"] == "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": pass_count, "fail_count": fail_count, "findings": findings}


if __name__ == "__main__":
    report = run_audit()
    print(json.dumps(report, indent=2))
    print(f"overall_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
