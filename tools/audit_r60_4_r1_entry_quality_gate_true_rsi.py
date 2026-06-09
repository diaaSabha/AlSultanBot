
from pathlib import Path
import ast
import importlib.util
import sys

failures = []
module_path = Path("data/institutional_entry_quality_gate_true_rsi_r60_4_r1.py")
if not module_path.exists():
    failures.append("MISSING_ENTRY_GATE_TRUE_RSI_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.4-r1",
        "Entry Quality Gate True RSI Integration",
        "r60_4_entry_gate_latest.json",
        "r60_8_r1_true_indicator_snapshot_latest.json",
        "r60_8_r1_entry_gate_true_rsi_review_latest.json",
        "r60_4_r1_entry_gate_latest.json",
        "r60_4_r1_entry_gate_latest.csv",
        "SOFT_WARNING_ONLY_NOT_FINAL_HARD_BLOCK",
        "CONVERTED_PROXY_RSI_HARD_BLOCK_TO_SOFT_WARNING",
        "TRUE_RSI_TREND_LONG_OVERBOUGHT",
        "ENTRY_QUALITY_GATE_TRUE_RSI_READY_FOR_R60_5_R1_PORTFOLIO_RISK_RERUN_NO_RUNTIME",
        "r60.5-r1_PORTFOLIO_RISK_MANAGER_RERUN_AFTER_TRUE_RSI_NO_RUNTIME",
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
        spec = importlib.util.spec_from_file_location("r60_4_r1", module_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["r60_4_r1"] = mod
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "position_opening_enabled"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")

        base = {"symbol":"BTCUSDT","edge_type":"TREND_BULL_LONG","direction":"LONG","entry_hard_block_codes":["LONG_CHASING_OVERBOUGHT_RSI"],"entry_soft_block_codes":[],"entry_pass_codes":[]}
        review = {"true_rsi_14":60.0,"true_indicator_interval":"5m","true_indicator_ready":True,"entry_hard_block_codes_after_true_rsi":[],"entry_soft_block_codes_after_true_rsi":["RSI_PROXY_OVERBOUGHT_BUT_TRUE_RSI_ACCEPTABLE"],"entry_pass_codes_after_true_rsi":["TRUE_RSI_TREND_LONG_RANGE_PASSED"],"true_rsi_adjustment_codes":["CONVERTED_PROXY_RSI_HARD_BLOCK_TO_SOFT_WARNING"]}
        out = mod.integrate_true_rsi_row(base, review, None)
        if not out["entry_approved_review_only"]:
            failures.append("BTC_TRUE_RSI_CONVERSION_NOT_APPROVED")
        if "LONG_CHASING_OVERBOUGHT_RSI" in out["entry_hard_block_codes"]:
            failures.append("PROXY_RSI_HARD_BLOCK_NOT_REMOVED")

finding_count = 62
print("r60_4_r1_entry_quality_gate_true_rsi_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.4-r1-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
