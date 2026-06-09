"""
Audit for AlSultanBot r56.0 AutoEdge Discovery Engine Design Contract.
"""

import ast
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research.auto_edge_discovery_engine_r56 import (
    VERSION,
    anti_overfit_controls,
    design_contract,
    run_auto_edge_design_contract,
    search_space_freeze,
    validate_design_contract_payload,
)


def _scan_for_forbidden_runtime_calls(path: Path) -> list[str]:
    forbidden_fragments = [
        "requests.get(",
        "requests.post(",
        "urllib.request",
        "http.client",
        "aiohttp",
        "websocket",
        "create_order(",
        "submit_order(",
        "signed_request(",
        "api_key =",
        "API_SECRET",
    ]
    failures: list[str] = []
    text = path.read_text(encoding="utf-8")
    for fragment in forbidden_fragments:
        if fragment in text:
            failures.append(f"FORBIDDEN_RUNTIME_FRAGMENT:{path}:{fragment}")
    ast.parse(text)
    return failures


def run_audit() -> dict:
    failures: list[str] = []
    pass_count = 0

    expected_files = [
        ROOT / "research" / "auto_edge_discovery_engine_r56.py",
        ROOT / "data" / "auto_edge_discovery_engine_r56.py",
        ROOT / "tests" / "test_auto_edge_discovery_engine_r56.py",
        ROOT / "tools" / "audit_r56_auto_edge_discovery_engine.py",
        ROOT / "docs" / "AUTO_EDGE_DISCOVERY_ENGINE_R56_DESIGN_CONTRACT.md",
    ]

    for file_path in expected_files:
        if file_path.exists():
            pass_count += 1
        else:
            failures.append(f"MISSING_FILE:{file_path}")

    if VERSION == "0.45.7.56-r56.0":
        pass_count += 1
    else:
        failures.append(f"VERSION_MISMATCH:{VERSION}")

    contract = design_contract()
    freeze = search_space_freeze()
    controls = anti_overfit_controls()
    validation = validate_design_contract_payload(contract, freeze, controls)
    if validation["validation_passed"]:
        pass_count += 1
    else:
        failures.extend(validation["failures"])

    source_dependency = contract.get("source_dependency", {})
    if (
        source_dependency.get("required_source") == "r55_1_report.json"
        and source_dependency.get("required_key") == "dataset_contract_passed"
        and source_dependency.get("required_value") is True
    ):
        pass_count += 1
    else:
        failures.append("SOURCE_R55_1_DEPENDENCY_CONTRACT_FAILED")

    tca_dependency = contract.get("tca_model_dependency", {})
    if (
        tca_dependency.get("stage_4_train_candidate_builder_must_use_tca") is True
        and tca_dependency.get("stage_5_oos_validator_must_use_tca") is True
        and tca_dependency.get("gross_r_allowed_for_gate") is False
    ):
        pass_count += 1
    else:
        failures.append("TCA_MODEL_DEPENDENCY_CONTRACT_FAILED")

    ttl = contract.get("edge_ttl_requirement", {})
    if (
        ttl.get("ttl_days") == 30
        and ttl.get("rolling_review_required") is True
        and ttl.get("portfolio_assembly_allowed_without_ttl_enrollment") is False
    ):
        pass_count += 1
    else:
        failures.append("EDGE_TTL_REQUIREMENT_CONTRACT_FAILED")

    if freeze["generation_policy"]["max_condition_feature_count"] == 3:
        pass_count += 1
    else:
        failures.append("MAX_CONDITION_FEATURE_COUNT_NOT_3")

    if freeze["generation_policy"]["economic_rationale_required"] is True:
        pass_count += 1
    else:
        failures.append("ECONOMIC_RATIONALE_NOT_REQUIRED")

    if freeze["chronological_split_policy"]["non_chronological_split_allowed"] is False:
        pass_count += 1
    else:
        failures.append("RANDOM_SPLIT_ALLOWED")

    if freeze["chronological_split_policy"]["holdout_may_be_read_before_candidate_lock"] is False:
        pass_count += 1
    else:
        failures.append("HOLDOUT_READ_ALLOWED_BEFORE_LOCK")

    if controls["selection_firewalls"]["holdout_used_for_selection"] is False:
        pass_count += 1
    else:
        failures.append("HOLDOUT_USED_FOR_SELECTION")

    if controls["selection_firewalls"]["holdout_used_for_threshold_edit"] is False:
        pass_count += 1
    else:
        failures.append("HOLDOUT_USED_FOR_THRESHOLD_EDIT")

    safety = {item["key"]: item["required_value"] for item in contract["safety_boundaries"]}
    expected_false_keys = [
        "network_used",
        "public_network_requests_executed",
        "api_key_required",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "paper_order_created",
        "real_order_created",
        "paper_start_allowed",
        "live_trading",
        "activation_created",
        "xgb_retrained",
        "sizing_modified",
        "parameter_tuning_on_oos",
        "holdout_used_for_selection",
    ]
    for key in expected_false_keys:
        if safety.get(key) is False:
            pass_count += 1
        else:
            failures.append(f"SAFETY_FALSE_KEY_FAILED:{key}")

    if safety.get("economic_rationale_required") is True:
        pass_count += 1
    else:
        failures.append("SAFETY_TRUE_KEY_FAILED:economic_rationale_required")

    if safety.get("train_test_split") == "CHRONOLOGICAL_70_30":
        pass_count += 1
    else:
        failures.append("TRAIN_TEST_SPLIT_NOT_CHRONOLOGICAL_70_30")

    if safety.get("max_condition_feature_count") == 3:
        pass_count += 1
    else:
        failures.append("SAFETY_MAX_CONDITION_FEATURE_COUNT_NOT_3")

    for file_path in expected_files[:3]:
        if file_path.exists():
            scan_failures = _scan_for_forbidden_runtime_calls(file_path)
            if scan_failures:
                failures.extend(scan_failures)
            else:
                pass_count += 1

    data_module_text = (ROOT / "data" / "auto_edge_discovery_engine_r56.py").read_text(encoding="utf-8")
    if "argparse.ArgumentParser" in data_module_text and "--module-level" in data_module_text:
        pass_count += 1
    else:
        failures.append("DATA_MODULE_ARGPARSE_OR_MODULE_LEVEL_HELP_MISSING")

    if "sys.path.insert" in data_module_text:
        pass_count += 1
    else:
        failures.append("DATA_MODULE_DIRECT_EXEC_IMPORT_GUARD_MISSING")

    with tempfile.TemporaryDirectory() as tmp:
        report = run_auto_edge_design_contract(Path(tmp), overwrite=True)
        if report.get("r56_0_passed"):
            pass_count += 1
        else:
            failures.append("TEMP_RUN_DID_NOT_PASS")
        if report.get("network_used") is False and report.get("real_order_created") is False:
            pass_count += 1
        else:
            failures.append("TEMP_RUN_RUNTIME_BOUNDARIES_FAILED")
        if (Path(tmp) / "r56_0_report.json").exists():
            pass_count += 1
        else:
            failures.append("TEMP_RUN_REPORT_NOT_CREATED")

    return {
        "r56_auto_edge_discovery_engine_audit_status": "PASS" if not failures else "FAIL",
        "pass_count": pass_count,
        "fail_count": len(failures),
        "failures": failures,
    }


def main() -> int:
    result = run_audit()
    print(f"r56_auto_edge_discovery_engine_audit_status={result['r56_auto_edge_discovery_engine_audit_status']}")
    print(f"pass_count={result['pass_count']}")
    print(f"fail_count={result['fail_count']}")
    print(f"failures={result['failures']}")
    return 0 if result["r56_auto_edge_discovery_engine_audit_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
