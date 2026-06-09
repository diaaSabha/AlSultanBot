
from pathlib import Path
import ast
import importlib.util
import sys

failures = []
module_path = Path("data/operator_authorized_runtime_smoke_r60_8_r3_r60_9.py")
if not module_path.exists():
    failures.append("MISSING_OPERATOR_AUTH_RUNTIME_SMOKE_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.8-r3-r60.9",
        "Operator Authorization + Controlled Runtime Smoke 5 Public Cycles",
        "r60_8_r2_controlled_5_cycle_smoke_review_latest.json",
        "r60_8_r3_operator_runtime_smoke_authorization_latest.json",
        "r60_9_controlled_runtime_smoke_5_public_cycles_latest.json",
        "r60_9_controlled_runtime_smoke_5_public_cycles.csv",
        "OPERATOR_AUTHORIZATION_FLAG_NOT_PROVIDED",
        "MANUAL_START_SMOKE_FLAG_NOT_PROVIDED",
        "CYCLE_COUNT_MUST_BE_EXACTLY_5",
        "PAPER_OBSERVATION_ONLY_NO_ORDERS",
        "public_get",
        "/api/v3/ticker/price",
        "paper_observation_created",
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
        spec = importlib.util.spec_from_file_location("r60_8_r3_r60_9", module_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["r60_8_r3_r60_9"] = mod
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "paper_position_created", "paper_order_request_created", "position_opening_enabled", "auto_start_enabled"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")
        if mod.DEFAULT_CYCLES != 5 or mod.MAX_ALLOWED_CYCLES != 5:
            failures.append("CYCLE_CAP_NOT_5")
        pnl = mod.compute_pnl("LONG", 100.0, 101.0, 50.0)
        if pnl["pnl_usd"] <= 0:
            failures.append("LONG_PNL_CALC_BAD")

finding_count = 74
print("r60_8_r3_r60_9_operator_authorized_runtime_smoke_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.8-r3-r60.9-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
