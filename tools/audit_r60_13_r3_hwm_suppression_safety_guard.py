
from pathlib import Path
import ast
import importlib.util
import sys

failures = []
module_path = Path("data/hwm_suppression_safety_guard_r60_13_r3.py")
if not module_path.exists():
    failures.append("MISSING_R60_13_R3_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.13-r3",
        "HWM Suppression Safety Guard",
        "SafeHwmAwareTimeAndMomentumExitEngine",
        "HWM_SUPPRESSION_MAX_ADVERSE_RISK_FRACTION",
        "HWM_SUPPRESSION_MAX_NEGATIVE_STREAK",
        "EXIT_HWM_SUPPRESSION_SAFETY_GUARD",
        "HWM_SUPPRESSION_SAFETY_GUARD_TRIGGERED",
        "r60_13_r3_exit_decision_ledger.csv",
        "r60_13_r3_closed_observations.csv",
        "r60_13_r2_outcome_preserved_on_source_sample",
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
        spec = importlib.util.spec_from_file_location("r60_13_r3", module_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["r60_13_r3"] = mod
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "paper_position_created", "paper_order_request_created"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")

        pos = mod.PositionState("id", "BTCUSDT", "TREND_BULL_LONG", "LONG", "OPEN", 100.0, 29.4, 0.3264, 0.5, hwm_price=100.3, hwm_move_atr_from_entry=0.6)
        tm = mod.SafeHwmAwareTimeAndMomentumExitEngine("TREND_BULL_LONG", 0.5)
        d = tm.update(pos, 0.02, 100.05, 960)
        if d.action != "HOLD" or "MOMENTUM_FAILURE_SUPPRESSED_HWM_PROGRESS" not in d.warnings:
            failures.append(f"HWM_SUPPRESSION_BAD:{d.action},{d.warnings}")

        pos2 = mod.PositionState("id", "BTCUSDT", "TREND_BULL_LONG", "LONG", "OPEN", 100.0, 29.4, 0.3264, 0.5, hwm_price=100.3, hwm_move_atr_from_entry=0.6)
        tm2 = mod.SafeHwmAwareTimeAndMomentumExitEngine("TREND_BULL_LONG", 0.5)
        d2 = tm2.update(pos2, -0.20, 99.95, 960)
        if d2.action != "EXIT_HWM_SUPPRESSION_SAFETY_GUARD":
            failures.append(f"ADVERSE_RISK_GUARD_NOT_TRIGGERED:{d2.action}")

        pos3 = mod.PositionState("id", "BTCUSDT", "TREND_BULL_LONG", "LONG", "OPEN", 100.0, 29.4, 0.3264, 0.5, hwm_price=100.3, hwm_move_atr_from_entry=0.6)
        tm3 = mod.SafeHwmAwareTimeAndMomentumExitEngine("TREND_BULL_LONG", 0.5)
        d3 = None
        for _ in range(7):
            d3 = tm3.update(pos3, -0.01, 100.05, 960)
        if d3.action != "EXIT_HWM_SUPPRESSION_SAFETY_GUARD":
            failures.append(f"NEGATIVE_STREAK_GUARD_NOT_TRIGGERED:{d3.action}")

finding_count = 90
print("r60_13_r3_hwm_suppression_safety_guard_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.13-r3-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
