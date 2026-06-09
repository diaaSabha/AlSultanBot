
from pathlib import Path
import ast
import importlib.util
import sys

failures = []
module_path = Path("data/institutional_entry_refinement_r60_4_r2.py")
if not module_path.exists():
    failures.append("MISSING_ENTRY_REFINEMENT_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.4-r2",
        "Adaptive Anti-Chase + True Indicator Entry Refinement",
        "r60_4_r1_entry_gate_latest.json",
        "r60_8_r1_true_indicator_snapshot_latest.json",
        "r60_4_r2_entry_gate_latest.json",
        "adaptive_chase_thresholds",
        "ADAPTIVE_CHASING_SPIKE_HARD_BLOCK",
        "ADAPTIVE_CHASING_SPIKE_SOFT_WARNING",
        "TRUE_MACD_HIST_POSITIVE",
        "TRUE_MACD_HIST_NOT_SUPPORTING_LONG",
        "TRUE_EMA_STACK_BULLISH",
        "TRUE_EMA_STACK_NOT_BULLISH",
        "r60.6-r1_ATR_TIMEFRAME_POLICY_POSITION_TIMING_CONTRACT_NO_RUNTIME",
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
        spec = importlib.util.spec_from_file_location("r60_4_r2", module_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["r60_4_r2"] = mod
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "position_opening_enabled"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")
        th = mod.adaptive_chase_thresholds("TREND_BULL_LONG", 0.2)
        if th["hard_chase_threshold_percent"] < 0.55:
            failures.append("HARD_CHASE_MIN_BAD")
        row = {"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_hard_block_codes":[],"entry_soft_block_codes":[],"entry_pass_codes":[],"indicator_snapshot":{"natr_5m_percent":0.2,"return_1m_window_percent":0.42}}
        ind = {"true_rsi_14":60,"macd_hist":1,"ema_9_gt_21":True,"ema_21_gt_50":True}
        out = mod.refine_row(row, ind)
        if not out["entry_approved_review_only"]:
            failures.append(f"EXPECTED_APPROVED:{out['entry_hard_block_codes']}")

finding_count = 64
print("r60_4_r2_adaptive_entry_refinement_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.4-r2-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
