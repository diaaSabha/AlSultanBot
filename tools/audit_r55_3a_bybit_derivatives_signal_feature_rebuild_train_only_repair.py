
from pathlib import Path

REQUIRED_FILES = [
    Path("research/bybit_derivatives_signal_feature_rebuild_train_only_repair_r55_3a.py"),
    Path("data/bybit_derivatives_signal_feature_rebuild_train_only_repair_r55_3a.py"),
    Path("tests/test_bybit_derivatives_signal_feature_rebuild_train_only_repair_r55_3a.py"),
    Path("docs/BYBIT_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_R55_3A.md"),
]
REQUIRED_STRINGS = [
    "VERSION = \"0.45.7.55-r55.3A\"",
    "train_only_repair_used",
    "oos_diagnostics_read_only",
    "holdout_used_for_candidate_selection",
    "candidate_rules_modified_by_oos",
    "parameter_tuning_on_oos",
    "public_network_requests_executed",
    "paper_start_allowed",
    "real_order_created",
    "runtime_parameters_published",
    "R55_4A_BYBIT_DERIVATIVES_REPAIRED_WALK_FORWARD_OOS_VALIDATION_NO_ACTIVATION",
]
FORBIDDEN_STRINGS = [
    "create_order(",
    "order_endpoint_used=True",
    "signed_request_used=True",
    "private_endpoint_used=True",
    "paper_start_allowed=True",
    "runtime_parameters_published=True",
    "real_order_created=True",
    "live_trading=True",
    "COINGLASS_API_KEY",
]

def main() -> int:
    failures = []
    for path in REQUIRED_FILES:
        if not path.exists():
            failures.append(f"MISSING_FILE:{path}")
    code_path = REQUIRED_FILES[0]
    code = code_path.read_text(encoding="utf-8") if code_path.exists() else ""
    for s in REQUIRED_STRINGS:
        if s not in code:
            failures.append(f"MISSING_REQUIRED_STRING:{s}")
    for s in FORBIDDEN_STRINGS:
        if s in code:
            failures.append(f"FORBIDDEN_STRING_PRESENT:{s}")
    status = "PASS" if not failures else "FAIL"
    print(f"r55_3a_bybit_derivatives_signal_feature_rebuild_train_only_repair_audit_status={status}")
    print(f"pass_count={len(REQUIRED_FILES) + len(REQUIRED_STRINGS) + len(FORBIDDEN_STRINGS) - len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1

if __name__ == "__main__":
    raise SystemExit(main())
