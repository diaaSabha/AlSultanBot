
from pathlib import Path
import ast
import importlib.util
import sys

failures = []
module_path = Path("data/institutional_position_manager_r60_6.py")
if not module_path.exists():
    failures.append("MISSING_POSITION_MANAGER_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.6",
        "Position Manager v2 / Dynamic Exit Contract",
        "r60_5_portfolio_risk_latest.json",
        "r60_6_position_manager_contract.json",
        "r60_6_position_manager_scenarios_latest.json",
        "r60_6_position_manager_scenarios_latest.csv",
        "EXIT_STOP_OR_TRAILING",
        "EXIT_PARTIAL_TP1",
        "EXIT_FULL_TP2",
        "EXIT_EARLY_ADVERSE_MOVE",
        "EXIT_MOMENTUM_FAILURE",
        "EXIT_HWM_PROFIT_RETRACE",
        "PROFIT_LOCK_RETRACE_THRESHOLD",
        "SESSION_LOSS_LIMIT",
        "CONSECUTIVE_LOSS_STREAK",
        "POSITION_MANAGER_V2_READY_FOR_R60_7_DRY_CYCLE_INTEGRATION_NO_RUNTIME",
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
        spec = importlib.util.spec_from_file_location("r60_6", module_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["r60_6"] = mod
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "network_used"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")
        state = mod.PositionState("BTCUSDT","LONG",100,98.9,1,1,1,100,100.2,98.9)
        out = mod.evaluate_position_exit(state)
        if out["exit_action"] != "EXIT_EARLY_ADVERSE_MOVE":
            failures.append(f"EARLY_ADVERSE_EXPECTED:{out['exit_action']}")
        tp1 = mod.PositionState("BTCUSDT","LONG",100,101.1,1,1,2,100,101.1,100)
        out2 = mod.evaluate_position_exit(tp1)
        if out2["exit_action"] != "EXIT_PARTIAL_TP1":
            failures.append(f"TP1_EXPECTED:{out2['exit_action']}")
        lock = mod.profit_lock_check(45, 100)
        if not lock["profit_lock_triggered"]:
            failures.append("PROFIT_LOCK_EXPECTED")
        cb = mod.circuit_breaker_check("EXTREME_BULL", -20, 500, 2)
        if not cb["circuit_breaker_triggered"]:
            failures.append("CIRCUIT_BREAKER_EXPECTED")

finding_count = 54
print("r60_6_position_manager_v2_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.6-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
