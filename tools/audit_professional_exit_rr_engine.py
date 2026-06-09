from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "research/professional_exit_rr_constants.py",
    "research/professional_exit_rr_engine.py",
    "tests/test_professional_exit_rr_static.py",
    "docs/PROFESSIONAL_EXIT_RR_REVIEW.md",
    "requirements-professional-exit-rr-review.txt",
    "RUN_CLEANFULL_v0.45.6.7-r5-r4.ps1",
]

REQUIRED_TOKENS = [
    "TRUE_DYNAMIC_ZONE_ENTRY_ENGINE_OBJECTIVE_ALIGNMENT_HARD_REPAIR_SCOPED_DIAGNOSTICS_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "class DynamicZoneExit",
    "def update_zone",
    "Lower_Bound",
    "sigma*ATR*alpha_time*ai_factor",
    "nearest_HVN_from_volume_profile",
    "Search_for_Exhaustion",
    "UPPER_ZONE_EXHAUSTION_MARKET_EXIT",
    "DYNAMIC_LOWER_ZONE_HARD_EXIT",
    "TP1_FREE_RIDE_SCALE_OUT",
    "TP2_STRUCTURAL_LIQUIDITY_SCALE_OUT",
    "TP3_RUNNER_CHANDELIER_EXIT",
    "vacuum_effect_active",
    "VirtualOrderMemoryState",
    "MFE_MAE_OPPORTUNITY_INPUT_DIR_DEFAULT",
    "mfe_mae_opportunity_score",
    "execution_matrix_decision",
    "MFE_MAE_OPPORTUNITY_GATE_VETO",
    "BYPASS_DYNAMIC_ZONE_GEOMETRY_GATE_AFTER_MFE_MAE_PASS",
    "PREVENT_SAME_CANDLE_FLOOR_LOOKAHEAD_EXIT",
    "OBJECTIVE_ALIGNMENT_FILENAME",
    "LOWER_BOUND_DIAGNOSTICS_FILENAME",
    "GATE_REJECTION_DIAGNOSTICS_FILENAME",
    "ALIGNMENT_VARIANT_DIAGNOSTICS_FILENAME",
    "objective_alignment_coverage_percent",
    "hard_exit_before_tp1_count",
    "hard_exit_before_first_favorable_move_count",
    "OBJECTIVE_ALIGNMENT_HARD_REPAIR_ENABLED",
    "SCOPED_DIAGNOSTICS_FIX_ENABLED",
    "COUNTER_SCOPE_INCONSISTENCY",
    "TP1_DSL_ALIGNMENT_FAILED",
    "locked_tp1_price",
    "locked_tp1_price_used",
    "pending_exchange_orders_used",
    "virtual_orders_memory_state_used",
]

FORBIDDEN_RUNTIME_TOKENS = [
    "send_order(",
    "create_order(",
    "place_order(",
    "LIVE_TRADING_ENABLED = True",
    "REAL_ORDER_REQUEST_CREATED = True",
    "api_key_required = True",
]


def run_audit() -> dict:
    findings = []
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        exists = path.exists()
        findings.append({"status": "PASS" if exists else "FAIL", "check": "REQUIRED_FILE", "detail": rel})
        if exists and path.suffix == ".py":
            try:
                ast.parse(path.read_text(encoding="utf-8"))
                findings.append({"status": "PASS", "check": "AST_PARSE", "detail": rel})
            except SyntaxError as exc:
                findings.append({"status": "FAIL", "check": "AST_PARSE", "detail": f"{rel}: {exc}"})
    runtime_text = ""
    for rel in ["research/professional_exit_rr_constants.py", "research/professional_exit_rr_engine.py", "RUN_CLEANFULL_v0.45.6.7-r5-r4.ps1"]:
        path = ROOT / rel
        if path.exists():
            runtime_text += "\n" + path.read_text(encoding="utf-8", errors="ignore")
    all_text = ""
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        if path.exists():
            all_text += "\n" + path.read_text(encoding="utf-8", errors="ignore")
    for token in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if token in all_text else "FAIL", "check": "REQUIRED_TOKEN", "detail": token})
    for token in FORBIDDEN_RUNTIME_TOKENS:
        findings.append({"status": "PASS" if token not in runtime_text else "FAIL", "check": "FORBIDDEN_RUNTIME_TOKEN_ABSENT", "detail": token})
    pass_count = sum(1 for f in findings if f["status"] == "PASS")
    fail_count = sum(1 for f in findings if f["status"] == "FAIL")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": pass_count, "fail_count": fail_count, "findings": findings}


if __name__ == "__main__":
    report = run_audit()
    print(f"overall_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    for f in report["findings"]:
        print(f"{f['status']}|{f['check']}|{f['detail']}")
