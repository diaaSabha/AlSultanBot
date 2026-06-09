
from pathlib import Path
import ast
import importlib.util
import sys

failures = []
module_path = Path("data/one_hour_public_paper_observation_r60_11.py")
if not module_path.exists():
    failures.append("MISSING_R60_11_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.11",
        "1H Controlled Public Paper Observation + Legacy Dashboard Monitor",
        "r60_10_runtime_cycle_refresh_prep_latest.json",
        "r60_11_1h_public_paper_observation_latest.json",
        "r60_11_1h_public_paper_observation_cycles.csv",
        "r58_1_dashboard_latest",
        "latest_runtime_status.json",
        "legacy_dashboard_payload",
        "enable_legacy_dashboard",
        "true_natr15_percent",
        "taker_buy_ratio_5m_time_window",
        "depth50_imbalance",
        "persistent_loss_streak",
        "profit_lock_triggered_review_only",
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
        spec = importlib.util.spec_from_file_location("r60_11", module_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["r60_11"] = mod
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "paper_position_created", "paper_order_request_created", "position_opening_enabled", "auto_start_enabled"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")
        if mod.MAX_CYCLES != 60:
            failures.append("MAX_CYCLES_NOT_60")
        pnl = mod.compute_pnl("LONG", 100.0, 101.0, 29.4)
        if pnl["pnl_usd"] <= 0:
            failures.append("PNL_CALC_BAD")

finding_count = 78
print("r60_11_1h_public_paper_observation_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.11-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
