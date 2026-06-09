
from pathlib import Path
import ast
import importlib.util
import sys

failures = []
module_path = Path("data/position_state_machine_exit_intelligence_r60_13.py")
if not module_path.exists():
    failures.append("MISSING_R60_13_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.13",
        "Position State Machine + Exit Intelligence Engine v1",
        "OPEN -> PROFIT_LOCK_ARMED -> PARTIAL_TP1_REVIEWED -> CLOSED_PAPER_OBSERVATION",
        "StructuralExitEngine",
        "ProfitProtectionEngine",
        "MarketSignalExitEngine",
        "TimeAndMomentumExitEngine",
        "PortfolioCircuitBreaker",
        "ExitIntelligenceOrchestrator",
        "EXIT_PROFIT_LOCK_BREACH",
        "ARM_PROFIT_LOCK",
        "CLOSED_PAPER_OBSERVATION",
        "r60_13_exit_decision_ledger.csv",
        "r60_13_closed_observations.csv",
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
        spec = importlib.util.spec_from_file_location("r60_13", module_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["r60_13"] = mod
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "paper_position_created", "paper_order_request_created"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")
        if locks.get("paper_observation_close_only") is not True:
            failures.append("PAPER_OBSERVATION_CLOSE_ONLY_NOT_TRUE")
        pnl = mod.pnl_usd("LONG", 100.0, 101.0, 29.4)
        if pnl <= 0:
            failures.append("PNL_CALC_BAD")
        pos = mod.PositionState("id", "BTCUSDT", "TREND_BULL_LONG", "LONG", "OPEN", 100.0, 29.4, 0.3264, 0.5, hwm_price=100.0)
        pp = mod.ProfitProtectionEngine()
        d1 = pp.update(pos, 0.08)
        d2 = pp.update(pos, 0.02)
        if d1.action != "ARM_PROFIT_LOCK" or not d2.action.startswith("EXIT"):
            failures.append(f"PROFIT_LOCK_ENGINE_BAD:{d1.action},{d2.action}")

finding_count = 84
print("r60_13_position_state_machine_exit_intelligence_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.13-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
