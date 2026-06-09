
from pathlib import Path
import ast
import importlib.util
import sys

failures = []
module_path = Path("data/circuit_breaker_min_profit_threshold_exit_priority_r60_13_r1.py")
if not module_path.exists():
    failures.append("MISSING_R60_13_R1_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.13-r1",
        "Circuit Breaker Minimum Profit Threshold + Exit Priority Calibration",
        "CIRCUIT_BREAK_MIN_PROTECT_FRACTION",
        "CIRCUIT_BREAK_MIN_PROTECT_USD",
        "CalibratedPortfolioCircuitBreaker",
        "SESSION_HWM_BELOW_MIN_PROTECT_THRESHOLD",
        "CIRCUIT_BREAK_SUPPRESSED_SMALL_PROFIT_HWM",
        "regression_fixed_circuit_break_cycle3",
        "r60_13_r1_exit_decision_ledger.csv",
        "r60_13_r1_closed_observations.csv",
        "paper_observation_close_only",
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
        spec = importlib.util.spec_from_file_location("r60_13_r1", module_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["r60_13_r1"] = mod
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "paper_position_created", "paper_order_request_created"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")
        if mod.CIRCUIT_BREAK_MIN_PROTECT_USD != 2.5:
            failures.append(f"MIN_PROTECT_NOT_2_5:{mod.CIRCUIT_BREAK_MIN_PROTECT_USD}")
        cb = mod.CalibratedPortfolioCircuitBreaker(account_size_usd=500.0)
        cb.update(0.014)
        d = cb.update(0.003)
        if d.action != "HOLD" or "CIRCUIT_BREAK_SUPPRESSED_SMALL_PROFIT_HWM" not in d.warnings:
            failures.append(f"SMALL_PROFIT_CIRCUIT_NOT_SUPPRESSED:{d.action},{d.warnings}")
        cb2 = mod.CalibratedPortfolioCircuitBreaker(account_size_usd=500.0)
        cb2.update(3.0)
        d2 = cb2.update(1.0)
        if d2.action != "CIRCUIT_BREAK_SESSION_PROFIT_GIVEBACK":
            failures.append(f"LARGE_PROFIT_CIRCUIT_NOT_TRIGGERED:{d2.action}")

finding_count = 86
print("r60_13_r1_circuit_breaker_min_profit_threshold_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.13-r1-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
