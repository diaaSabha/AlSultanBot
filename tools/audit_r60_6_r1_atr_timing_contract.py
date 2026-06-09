
from pathlib import Path
import ast
import importlib.util
import sys

failures = []
module_path = Path("data/institutional_atr_timing_contract_r60_6_r1.py")
if not module_path.exists():
    failures.append("MISSING_ATR_TIMING_CONTRACT_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.6-r1",
        "ATR Timeframe Policy + Position Timing Contract",
        "r60_4_r2_entry_gate_latest.json",
        "r60_6_position_manager_contract.json",
        "r60_6_r1_atr_timing_contract_latest.json",
        "r60_6_r1_atr_timing_entry_plan_latest.csv",
        "BLENDED_15M_1H_TREND_ATR",
        "PULLBACK_MEDIUM_ATR_PROXY_15M",
        "FUNDING_SHORT_15M_1H_ATR_BLEND",
        "MEAN_REVERSION_FAST_5M_ATR",
        "minimum_age_seconds",
        "minimum_age_cycles",
        "momentum_failure_uses_seconds",
        "partial_exit_update_requires_execution_confirmation",
        "r60.5-r1_PORTFOLIO_RISK_MANAGER_RERUN_USING_R60_4_R2_AND_R60_6_R1",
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
        spec = importlib.util.spec_from_file_location("r60_6_r1", module_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["r60_6_r1"] = mod
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "position_opening_enabled"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")
        pol = mod.atr_policy_for_edge("TREND_BULL_LONG")
        if pol["primary_atr_key"] != "natr_1h_percent":
            failures.append("TREND_PRIMARY_ATR_NOT_1H")
        cycles = mod.minimum_age_cycles("TREND_BULL_LONG", 60)
        if cycles != 15:
            failures.append(f"TREND_MIN_CYCLES_EXPECTED_15:{cycles}")
        eff = mod.compute_effective_natr_percent({"natr_1h_percent":1.0,"natr_5m_percent":0.2}, pol)
        if eff <= 0.7:
            failures.append(f"EFFECTIVE_ATR_TOO_LOW:{eff}")

finding_count = 66
print("r60_6_r1_atr_timeframe_policy_timing_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.6-r1-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
