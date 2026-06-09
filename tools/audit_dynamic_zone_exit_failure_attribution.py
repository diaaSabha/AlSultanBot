"""Static audit for CleanFull v0.45.6.8-r3 Dynamic Zone Exit PnL Integrity + Failure Attribution."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/dynamic_zone_exit_failure_attribution_constants.py",
    "research/dynamic_zone_exit_failure_attribution_engine.py",
    "tools/audit_dynamic_zone_exit_failure_attribution.py",
    "tests/test_dynamic_zone_exit_failure_attribution_static.py",
    "docs/DYNAMIC_ZONE_EXIT_FAILURE_ATTRIBUTION.md",
    "requirements-dynamic-zone-exit-failure-attribution.txt",
    "RUN_CLEANFULL_v0.45.6.8-r3.ps1",
]
REQUIRED_TOKENS = [
    "DYNAMIC_ZONE_EXIT_PNL_INTEGRITY_FAILURE_ATTRIBUTION_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "exit_rr_realized_pnl_points",
    "exit_rr_realized_pnl_r",
    "dynamic_zone_failure_symbol_attribution.csv",
    "dynamic_zone_failure_timeframe_attribution.csv",
    "dynamic_zone_failure_market_state_attribution.csv",
    "dynamic_zone_failure_strategy_attribution.csv",
    "dynamic_zone_failure_cell_attribution.csv",
    "dynamic_zone_failure_exit_reason_attribution.csv",
    "dynamic_zone_tp_progress_attribution.csv",
    "dynamic_zone_probability_band_attribution.csv",
    "dynamic_zone_failure_recalibration_candidates.csv",
    "pnl_integrity_passed",
    "DYNAMIC_ZONE_EXIT_FAILURE_ATTRIBUTION_READY_FOR_ENTRY_RECALIBRATION_REVIEW",
]
RUNTIME_FILES_FOR_FORBIDDEN_SCAN = [
    "research/dynamic_zone_exit_failure_attribution_constants.py",
    "research/dynamic_zone_exit_failure_attribution_engine.py",
    "RUN_CLEANFULL_v0.45.6.8-r3.ps1",
]
FORBIDDEN_TOKENS = [
    "send_order(",
    "create_order(",
    "real_order_request_created = True",
    "live_trading_enabled = True",
    "api_key_required = True",
    "requests.get(",
    "requests.post(",
]


def run_audit() -> dict:
    findings = []
    combined_runtime = ""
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
    for rel in RUNTIME_FILES_FOR_FORBIDDEN_SCAN:
        path = ROOT / rel
        if path.exists():
            combined_runtime += "\n" + path.read_text(encoding="utf-8", errors="ignore")
    combined_all = "\n".join((ROOT / rel).read_text(encoding="utf-8", errors="ignore") for rel in REQUIRED_FILES if (ROOT / rel).exists())
    for token in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if token in combined_all else "FAIL", "check": "REQUIRED_TOKEN", "detail": token})
    for token in FORBIDDEN_TOKENS:
        findings.append({"status": "PASS" if token not in combined_runtime else "FAIL", "check": "FORBIDDEN_TOKEN_ABSENT", "detail": token})
    fail_count = sum(1 for f in findings if f["status"] == "FAIL")
    pass_count = sum(1 for f in findings if f["status"] == "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": pass_count, "fail_count": fail_count, "findings": findings}


if __name__ == "__main__":
    report = run_audit()
    print(f"overall_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    for finding in report["findings"]:
        print(f"{finding['status']}|{finding['check']}|{finding['detail']}")
