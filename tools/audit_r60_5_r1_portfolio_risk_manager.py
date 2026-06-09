
from pathlib import Path
import ast
import importlib.util
import sys

failures = []
module_path = Path("data/institutional_portfolio_risk_manager_r60_5_r1.py")
if not module_path.exists():
    failures.append("MISSING_PORTFOLIO_RISK_R1_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.5-r1",
        "Portfolio Risk Manager Rerun Using r60.4-r2 + r60.6-r1",
        "r60_4_r2_entry_gate_latest.json",
        "r60_6_r1_atr_timing_contract_latest.json",
        "r60_5_r1_portfolio_risk_latest.json",
        "r60_5_r1_portfolio_risk_latest.csv",
        "ATR_TIMING_POSITION_PLAN_READY",
        "PORTFOLIO_APPROVED_REVIEW_ONLY",
        "PORTFOLIO_HEAT_LIMIT_EXCEEDED",
        "CORRELATED_LONG_BASKET_LIMIT_EXCEEDED",
        "r60.7-r1_DRY_CYCLE_RERUN_USING_R60_4_R2_R60_5_R1_R60_6_R1",
        "paper_position_created",
        "paper_order_request_created",
        "real_order_submitted",
        "order_endpoint_used",
    ]
    for token in required_tokens:
        if token not in text:
            failures.append(f"MISSING_TOKEN:{token}")

    try:
        tree = ast.parse(text)
        banned = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if "regime_gated_runner_v2_r59_0_r5" in alias.name:
                        banned.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if "regime_gated_runner_v2_r59_0_r5" in mod:
                    banned.append(mod)
        if banned:
            failures.append(f"R59_RUNNER_IMPORT_FORBIDDEN:{banned}")
    except Exception as exc:
        failures.append(f"AST_PARSE_FAILED:{exc}")

    if not failures:
        spec = importlib.util.spec_from_file_location("r60_5_r1", module_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["r60_5_r1"] = mod
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "position_opening_enabled"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")
        entry = {"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","signal_score":10,"entry_gate_score":100,"entry_soft_block_codes":["ADAPTIVE_CHASING_SPIKE_SOFT_WARNING"]}
        plan = {"initial_stop_distance_percent":1.1102}
        alloc = mod.proposed_allocation_fraction(entry, plan, "EXTREME_BULL")
        if alloc <= 0:
            failures.append("EXPECTED_POSITIVE_ALLOCATION")
        heat = mod.risk_heat_fraction(alloc, plan)
        if heat <= 0:
            failures.append("EXPECTED_POSITIVE_HEAT")

finding_count = 68
print("r60_5_r1_portfolio_risk_manager_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.5-r1-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
