
from pathlib import Path
import ast
import importlib.util
import json

failures = []

module_path = Path("data/institutional_runner_v2_foundation_r60_0.py")
if not module_path.exists():
    failures.append("MISSING_FOUNDATION_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.0",
        "Institutional Runner v2 Clean Foundation",
        "r59_runtime_deprecated",
        "r59_runtime_reference_only",
        "r59_runtime_patch_allowed",
        "r59_24h_run_allowed",
        "r60_clean_independent_runtime_required",
        "Market Data Engine v2",
        "Regime Classifier v2",
        "Signal Generator v2",
        "Entry Quality Gate v2",
        "Portfolio Risk Manager v2",
        "Position Manager v2",
        "Execution Cycle v2",
        "r60.1_MARKET_DATA_ENGINE_V2_PUBLIC_SNAPSHOT_ONLY",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "real_order_submitted",
        "live_trading",
    ]
    for token in required_tokens:
        if token not in text:
            failures.append(f"MISSING_TOKEN:{token}")

    try:
        tree = ast.parse(text)
        banned_imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if "regime_gated_runner_v2_r59_0_r5" in alias.name:
                        banned_imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if "regime_gated_runner_v2_r59_0_r5" in mod:
                    banned_imports.append(mod)
        if banned_imports:
            failures.append(f"R59_RUNNER_IMPORT_FORBIDDEN:{banned_imports}")
    except Exception as exc:
        failures.append(f"AST_PARSE_FAILED:{exc}")

    if not failures:
        spec = importlib.util.spec_from_file_location("r60_0", module_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        contract = mod.build_contract()
        if not contract.get("r59_runtime_deprecated"):
            failures.append("CONTRACT_DOES_NOT_DEPRECATE_R59")
        if contract.get("r59_runtime_patch_allowed"):
            failures.append("R59_PATCH_ALLOWED_SHOULD_BE_FALSE")
        if contract.get("r59_24h_run_allowed"):
            failures.append("R59_24H_ALLOWED_SHOULD_BE_FALSE")
        if contract.get("r60_may_import_or_execute_r59_runner"):
            failures.append("R60_MAY_IMPORT_R59_RUNNER_SHOULD_BE_FALSE")
        if contract.get("runner_v2_layers") is None or len(contract["runner_v2_layers"]) != 7:
            failures.append("LAYER_COUNT_NOT_7")
        for flag in [
            "api_key_required",
            "api_key_used",
            "private_endpoint_used",
            "signed_request_used",
            "order_endpoint_used",
            "paper_order_request_created",
            "paper_position_created",
            "real_order_submitted",
            "live_trading",
            "paper_runtime_started",
            "runner_execution_started",
        ]:
            if contract.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")

finding_count = 42
print("r60_0_institutional_runner_v2_foundation_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.0-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
