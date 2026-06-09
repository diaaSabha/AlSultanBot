"""Static audit for CleanFull v0.45.6.9-r3 Entry Recalibration Review."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/entry_recalibration_dynamic_zone_constants.py",
    "research/entry_recalibration_dynamic_zone_engine.py",
    "tools/audit_entry_recalibration_dynamic_zone.py",
    "tests/test_entry_recalibration_dynamic_zone_static.py",
    "docs/ENTRY_RECALIBRATION_DYNAMIC_ZONE_REVIEW.md",
    "requirements-entry-recalibration-dynamic-zone.txt",
    "RUN_CLEANFULL_v0.45.6.9-r3.ps1",
]
REQUIRED_TOKENS = [
    "ENTRY_RECALIBRATION_REVIEW_FOR_DYNAMIC_ZONE_EXIT_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "professional_exit_rr_virtual_trader_decisions.csv",
    "professional_dynamic_threshold_decisions.csv",
    "exit_rr_realized_pnl_points",
    "exit_rr_realized_pnl_r",
    "ENTRY_RECALIBRATION_REVIEW_READY_FOR_FORWARD_REVALIDATION",
    "entry_recalibration_threshold_sweep.csv",
    "entry_recalibration_disable_or_recalibrate_candidates.csv",
    "ENTRY_RECALIBRATION_REVIEW_COMPLETED",
]
RUNTIME_FILES = [
    "research/entry_recalibration_dynamic_zone_constants.py",
    "research/entry_recalibration_dynamic_zone_engine.py",
    "RUN_CLEANFULL_v0.45.6.9-r3.ps1",
]
FORBIDDEN_TOKENS = [
    "send_order(", "create_order(", "real_order_request_created = True", "live_trading_enabled = True", "api_key_required = True",
    "requests.post", "requests.get", "signed_request", "private_endpoint",
]


def audit() -> dict:
    findings = []
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        if path.exists():
            findings.append({"status": "PASS", "check": "REQUIRED_FILE", "detail": rel})
            if path.suffix == ".py":
                try:
                    ast.parse(path.read_text(encoding="utf-8"))
                    findings.append({"status": "PASS", "check": "AST_PARSE", "detail": rel})
                except SyntaxError as exc:
                    findings.append({"status": "FAIL", "check": "AST_PARSE", "detail": f"{rel}: {exc}"})
        else:
            findings.append({"status": "FAIL", "check": "REQUIRED_FILE", "detail": rel})
    combined = "\n".join((ROOT / rel).read_text(encoding="utf-8", errors="ignore") for rel in REQUIRED_FILES if (ROOT / rel).exists())
    for token in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if token in combined else "FAIL", "check": "REQUIRED_TOKEN", "detail": token})
    runtime_text = "\n".join((ROOT / rel).read_text(encoding="utf-8", errors="ignore") for rel in RUNTIME_FILES if (ROOT / rel).exists())
    for token in FORBIDDEN_TOKENS:
        findings.append({"status": "PASS" if token not in runtime_text else "FAIL", "check": "FORBIDDEN_TOKEN_ABSENT", "detail": token})
    pass_count = sum(1 for item in findings if item["status"] == "PASS")
    fail_count = sum(1 for item in findings if item["status"] == "FAIL")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": pass_count, "fail_count": fail_count, "findings": findings}


if __name__ == "__main__":
    result = audit()
    print(f"overall_status={result['overall_status']}")
    print(f"pass_count={result['pass_count']}")
    print(f"fail_count={result['fail_count']}")
    for finding in result["findings"]:
        print(f"{finding['status']}|{finding['check']}|{finding['detail']}")
