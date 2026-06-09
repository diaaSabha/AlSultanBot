
from pathlib import Path

TARGETS = [
    Path("research/bybit_derivatives_walk_forward_oos_validation_r55_4.py"),
    Path("data/bybit_derivatives_walk_forward_oos_validation_r55_4.py"),
    Path("tests/test_bybit_derivatives_walk_forward_oos_validation_r55_4.py"),
    Path("docs/BYBIT_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_R55_4.md"),
]

REQUIRED_SNIPPETS = {
    "version": "VERSION = \"0.45.7.55-r55.4\"",
    "source_r55_2": "SOURCE_R55_2_DIR",
    "source_r55_3": "SOURCE_R55_3_DIR",
    "reserved_holdout_only": "reserved_holdout_only",
    "candidate_rules_loaded": "candidate_rules_loaded_from_r55_3",
    "candidate_rules_modified_false": "candidate_rules_modified=False",
    "selection_on_oos_false": "candidate_selection_on_oos=False",
    "parameter_tuning_false": "parameter_tuning_on_oos=False",
    "train_rows_false": "train_rows_used_for_oos_metrics=False",
    "network_false": "public_network_requests_executed=False",
    "api_key_false": "api_key_required=False",
    "no_orders": "real_order_created=False",
    "no_runtime_publish": "runtime_parameters_published=False",
    "no_paper_start": "paper_start_allowed=False",
    "no_live": "live_trading=False",
    "next_acceptance": "R55_5_BYBIT_DERIVATIVES_ACCEPTANCE_GATE_REVIEW_NO_ACTIVATION",
    "next_repair": "R55_3A_BYBIT_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION",
    "six_windows": "MIN_HOLDOUT_WINDOW_COUNT = 6",
    "output_report": "r55_4_bybit_derivatives_walk_forward_oos_validation_report.json",
}


def main() -> None:
    failures = []
    for target in TARGETS:
        if not target.exists():
            failures.append(f"MISSING_FILE:{target}")
    text = "\n".join(p.read_text(encoding="utf-8") for p in TARGETS if p.exists())
    for name, snippet in REQUIRED_SNIPPETS.items():
        if snippet not in text:
            failures.append(f"MISSING_SNIPPET:{name}:{snippet}")
    status = "PASS" if not failures else "FAIL"
    print(f"r55_4_bybit_derivatives_walk_forward_oos_validation_audit_status={status}")
    print(f"pass_count={len(REQUIRED_SNIPPETS) + len(TARGETS) - len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
