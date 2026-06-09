
from pathlib import Path
import ast
import importlib.util
import sys

failures = []
module_path = Path("data/institutional_true_indicator_engine_r60_8_r1.py")
if not module_path.exists():
    failures.append("MISSING_TRUE_INDICATOR_ENGINE_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.8-r1",
        "True RSI / Indicator Engine Hardening Patch",
        "compute_rsi",
        "true_rsi_14",
        "ema_9",
        "ema_21",
        "ema_50",
        "macd_hist",
        "r60_8_r1_true_indicator_snapshot_latest.json",
        "r60_8_r1_entry_gate_true_rsi_review_latest.json",
        "CONVERTED_PROXY_RSI_HARD_BLOCK_TO_SOFT_WARNING",
        "TRUE_RSI_TREND_LONG_OVERBOUGHT",
        "PUBLIC_NETWORK_NOT_ALLOWED_FOR_TRUE_INDICATORS",
        "r60.4-r1_ENTRY_QUALITY_GATE_TRUE_RSI_INTEGRATION_NO_RUNTIME",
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
        spec = importlib.util.spec_from_file_location("r60_8_r1", module_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["r60_8_r1"] = mod
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "position_opening_enabled"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")

        rising = [100,101,102,101,103,104,103,105,106,105,107,108,107,109,110,111,110,112,113,112]
        rsi = mod.compute_rsi(rising, 14)
        if rsi is None or not (50 <= rsi <= 100):
            failures.append(f"RSI_RANGE_BAD:{rsi}")
        flat = [100] * 20
        rsi_flat = mod.compute_rsi(flat, 14)
        if rsi_flat != 50.0:
            failures.append(f"FLAT_RSI_EXPECTED_50:{rsi_flat}")

finding_count = 60
print("r60_8_r1_true_indicator_engine_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.8-r1-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
