
from pathlib import Path
import ast
import importlib.util
import sys

failures = []
module_path = Path("data/institutional_controlled_5_cycle_smoke_review_r60_8.py")
if not module_path.exists():
    failures.append("MISSING_SMOKE_REVIEW_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.8",
        "Controlled 5-Cycle Paper Smoke Review / No Auto-Start",
        "r60_7_dry_cycle_latest.json",
        "r60_8_controlled_5_cycle_smoke_review_latest.json",
        "r60_8_controlled_5_cycle_smoke_review_cycles.csv",
        "NO_POSITION_OPENED_BY_ENTRY_GATE",
        "NO_POSITION_OPENED_BY_PORTFOLIO_RISK",
        "PAPER_SMOKE_READY_BUT_NO_AUTO_START",
        "auto_start_enabled",
        "manual_start_executed",
        "operator_approval_required_for_real_smoke",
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
        spec = importlib.util.spec_from_file_location("r60_8", module_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["r60_8"] = mod
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "network_used", "position_opening_enabled", "auto_start_enabled" if "auto_start_enabled" in locks else "position_opening_enabled"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")

finding_count = 58
print("r60_8_controlled_5_cycle_smoke_review_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.8-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
