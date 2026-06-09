"""Static audit for CleanFull v0.45.6.8-r2."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/exit_rr_pnl_integrity_repair_constants.py",
    "research/exit_rr_pnl_integrity_repair_engine.py",
    "tests/test_exit_rr_pnl_integrity_repair_static.py",
    "docs/EXIT_RR_PNL_INTEGRITY_REPAIR.md",
    "requirements-exit-rr-pnl-integrity-repair.txt",
    "RUN_CLEANFULL_v0.45.6.8-r2.ps1",
]
REQUIRED_TOKENS = [
    "EXIT_RR_TRADE_LEVEL_PNL_MAPPING_FIX_NO_FALLBACK_REVALIDATION_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "NO_PER_TRADE_PNL_AVAILABLE_NO_FALLBACK_ALLOWED",
    "pnl_fallback_used",
    "time_decay_pnl_multiplier_used",
    "trade_level_pnl_reconstruction.csv",
    "exit_variant_integrity_results.csv",
    "EXIT_RR_PNL_INTEGRITY_REPAIR_READY_FOR_FORWARD_WALK_REVALIDATION",
    "exit_rr_realized_pnl_points",
    "professional_exit_rr_virtual_trader_decisions.csv",
    "official_trade_level_pnl_column",
]
FORBIDDEN_RUNTIME_TOKENS = [
    "total_pnl / len",
    "exit_rr_virtual_net_pnl_points / len",
    'report.get("exit_rr_virtual_net_pnl_points") / len',
    "time_decay = (1.0 +",
    "pnl = pnl * time_decay",
]
RUNTIME_FILES = [
    "research/exit_rr_pnl_integrity_repair_engine.py",
    "research/exit_rr_pnl_integrity_repair_constants.py",
]


def run_audit() -> dict:
    findings = []
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        status = "PASS" if path.exists() else "FAIL"
        findings.append({"status": status, "check": "REQUIRED_FILE", "detail": rel})
        if path.exists() and path.suffix == ".py":
            try:
                ast.parse(path.read_text(encoding="utf-8"))
                findings.append({"status": "PASS", "check": "AST_PARSE", "detail": rel})
            except SyntaxError as exc:
                findings.append({"status": "FAIL", "check": "AST_PARSE", "detail": f"{rel}: {exc}"})
    combined = "\n".join((ROOT / rel).read_text(encoding="utf-8", errors="ignore") for rel in REQUIRED_FILES if (ROOT / rel).exists())
    for token in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if token in combined else "FAIL", "check": "REQUIRED_TOKEN", "detail": token})
    runtime_text = "\n".join((ROOT / rel).read_text(encoding="utf-8", errors="ignore") for rel in RUNTIME_FILES if (ROOT / rel).exists())
    for token in FORBIDDEN_RUNTIME_TOKENS:
        findings.append({"status": "PASS" if token not in runtime_text else "FAIL", "check": "FORBIDDEN_RUNTIME_PATTERN_ABSENT", "detail": token})
    fail_count = sum(1 for f in findings if f["status"] != "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": len(findings) - fail_count, "fail_count": fail_count, "findings": findings}


if __name__ == "__main__":
    report = run_audit()
    print(f"overall_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    if report["fail_count"]:
        for finding in report["findings"]:
            if finding["status"] != "PASS":
                print(f"FAIL|{finding['check']}|{finding['detail']}")
