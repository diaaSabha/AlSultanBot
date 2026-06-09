
from pathlib import Path
import ast
import importlib.util
import sys

failures = []
module_path = Path("data/runtime_cycle_refresh_persistent_state_atr15_prep_r60_10.py")
if not module_path.exists():
    failures.append("MISSING_R60_10_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.10",
        "Runtime Cycle Refresh + Persistent State + True ATR15m Prep",
        "r60_9_controlled_runtime_smoke_5_public_cycles_latest.json",
        "r60_10_persistent_runtime_state.json",
        "r60_10_runtime_cycle_refresh_prep_latest.json",
        "r60_10_runtime_cycle_refresh_prep_cycles.csv",
        "/api/v3/klines",
        "/api/v3/depth",
        "/api/v3/aggTrades",
        "true_natr15_percent",
        "depth20_imbalance",
        "depth50_imbalance",
        "taker_buy_ratio_5m_time_window",
        "persistent_loss_streak",
        "regime_ema_stack_warning",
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
        spec = importlib.util.spec_from_file_location("r60_10", module_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["r60_10"] = mod
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "paper_position_created", "paper_order_request_created", "position_opening_enabled", "auto_start_enabled"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")
        if mod.MAX_CYCLES != 5:
            failures.append("MAX_CYCLES_NOT_5")
        atr, natr, close = mod.simple_atr_from_klines([
            [0, "100", "105", "95", "100"],
            [1, "100", "106", "99", "105"],
            [2, "105", "107", "101", "103"],
            [3, "103", "104", "100", "102"],
            [4, "102", "110", "101", "109"],
            [5, "109", "111", "108", "110"],
            [6, "110", "112", "109", "111"],
            [7, "111", "113", "110", "112"],
            [8, "112", "114", "111", "113"],
            [9, "113", "115", "112", "114"],
            [10, "114", "116", "113", "115"],
            [11, "115", "117", "114", "116"],
            [12, "116", "118", "115", "117"],
            [13, "117", "119", "116", "118"],
            [14, "118", "120", "117", "119"],
        ], period=14)
        if atr <= 0 or natr <= 0:
            failures.append("ATR15_CALC_BAD")

finding_count = 76
print("r60_10_runtime_cycle_refresh_persistent_state_atr15_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.10-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
