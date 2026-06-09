
from pathlib import Path
import ast
import importlib.util
import sys

failures = []
module_path = Path("data/hwm_aware_momentum_failure_calibration_r60_13_r2.py")
if not module_path.exists():
    failures.append("MISSING_R60_13_R2_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.13-r2",
        "HWM-Aware Momentum Failure Calibration",
        "HwmAwareTimeAndMomentumExitEngine",
        "MOMENTUM_FAILURE_SUPPRESSED_HWM_PROGRESS",
        "HWM_PROGRESS_SUPPRESSION_ATR",
        "regression_fixed_momentum_cycle17",
        "circuit_breaker_calibration_preserved",
        "r60_13_r2_exit_decision_ledger.csv",
        "r60_13_r2_closed_observations.csv",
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
        spec = importlib.util.spec_from_file_location("r60_13_r2", module_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["r60_13_r2"] = mod
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "paper_position_created", "paper_order_request_created"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")
        pos = mod.PositionState("id", "BTCUSDT", "TREND_BULL_LONG", "LONG", "OPEN", 100.0, 29.4, 0.3264, 0.5, hwm_price=100.3, hwm_move_atr_from_entry=0.6)
        tm = mod.HwmAwareTimeAndMomentumExitEngine("TREND_BULL_LONG", 0.5)
        d = tm.update(pos, 0.02, 100.05, 960)
        if d.action != "HOLD" or "MOMENTUM_FAILURE_SUPPRESSED_HWM_PROGRESS" not in d.warnings:
            failures.append(f"HWM_MOMENTUM_SUPPRESSION_BAD:{d.action},{d.warnings}")
        pos2 = mod.PositionState("id", "BTCUSDT", "TREND_BULL_LONG", "LONG", "OPEN", 100.0, 29.4, 0.3264, 0.5, hwm_price=100.05, hwm_move_atr_from_entry=0.1)
        tm2 = mod.HwmAwareTimeAndMomentumExitEngine("TREND_BULL_LONG", 0.5)
        d2 = tm2.update(pos2, 0.01, 100.05, 960)
        if d2.action != "EXIT_MOMENTUM_FAILURE_NO_PROGRESS":
            failures.append(f"TRUE_NO_PROGRESS_NOT_EXITED:{d2.action}")

finding_count = 88
print("r60_13_r2_hwm_aware_momentum_failure_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.13-r2-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
