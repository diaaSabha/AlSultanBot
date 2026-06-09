"""Static audit for r56.2 Condition Generator."""

import ast
from pathlib import Path

VERSION = "0.45.7.56-r56.2-r1-audit"

REQUIRED_FILES = [
    "research/condition_generator_r56_2.py",
    "data/condition_generator_r56_2.py",
    "tools/audit_r56_2_condition_generator.py",
    "tests/test_condition_generator_r56_2.py",
    "docs/CONDITION_GENERATOR_R56_2.md",
]

REQUIRED_SNIPPETS = {
    "research/condition_generator_r56_2.py": [
        "generate_conditions",
        "load_all_frozen_allowed_features",
        "allowed_feature_names",
        "uses_r56_1_eligible_filter",
        "load_frozen_buckets",
        "direction_allowed_for_condition",
        "L3_TOP_ELIGIBLE_FEATURE_LIMIT = 5",
        "MAX_CONDITION_FEATURES = 3",
        "RAW_CONDITION_COUNT_MIN = 100",
        "condition_hash",
        "\"dataset_read\": False",
        "\"holdout_used\": False",
    ],
    "data/condition_generator_r56_2.py": [
        "argparse",
        "--overwrite-output",
        "--progress",
        "run_condition_generation",
    ],
    "tests/test_condition_generator_r56_2.py": [
        "test_no_data_read_during_generation",
        "test_uses_all_r56_0_allowed_features_not_r56_1_eligible_filter",
        "test_all_condition_hashes_are_unique",
        "test_direction_pruning_respects_bucket_allowed_directions",
        "test_max_feature_count_never_exceeds_3",
        "test_output_count_in_expected_range",
        "test_every_condition_has_mechanism_hint",
    ],
}

FORBIDDEN_RUNTIME_SNIPPETS = [
    "requests.",
    "urllib.request",
    "ccxt",
    "binance",
    "create_order(",
    "submit_order(",
    "place_order(",
    "live_trading_enabled = True",
]

FORBIDDEN_DATASET_SNIPPETS = [
    "r55_1_bybit_expanded_derivatives_feature_dataset.csv",
    "DATASET_PATH",
    "holdout_rows",
    "train_rows",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def audit(root: Path = Path(".")):
    failures = []
    passes = []

    for rel in REQUIRED_FILES:
        path = root / rel
        if path.exists():
            passes.append(f"FILE_EXISTS:{rel}")
        else:
            failures.append(f"MISSING_FILE:{rel}")

    for rel in REQUIRED_FILES[:3] + ["tests/test_condition_generator_r56_2.py"]:
        path = root / rel
        if path.exists():
            try:
                ast.parse(_read(path), filename=rel)
                passes.append(f"AST_PARSE:{rel}")
            except SyntaxError as exc:
                failures.append(f"AST_PARSE_FAILED:{rel}:{exc}")

    for rel, snippets in REQUIRED_SNIPPETS.items():
        path = root / rel
        if not path.exists():
            continue
        text = _read(path)
        for snippet in snippets:
            if snippet in text:
                passes.append(f"SNIPPET_PRESENT:{rel}:{snippet}")
            else:
                failures.append(f"SNIPPET_MISSING:{rel}:{snippet}")

    prod_text = "\n".join(_read(root / rel) for rel in ["research/condition_generator_r56_2.py", "data/condition_generator_r56_2.py"] if (root / rel).exists())
    for snippet in FORBIDDEN_RUNTIME_SNIPPETS:
        if snippet in prod_text:
            failures.append(f"FORBIDDEN_RUNTIME_SNIPPET:{snippet}")
        else:
            passes.append(f"FORBIDDEN_RUNTIME_SNIPPET_ABSENT:{snippet}")

    for snippet in FORBIDDEN_DATASET_SNIPPETS:
        if snippet in prod_text:
            failures.append(f"FORBIDDEN_DATASET_READ_REFERENCE:{snippet}")
        else:
            passes.append(f"FORBIDDEN_DATASET_READ_REFERENCE_ABSENT:{snippet}")

    status = "PASS" if not failures else "FAIL"
    return status, passes, failures


def main() -> int:
    status, passes, failures = audit(Path("."))
    print(f"r56_2_condition_generator_audit_status={status}")
    print(f"overall_status={status}")
    print(f"version={VERSION}")
    print(f"finding_count={len(passes)+len(failures)}")
    print(f"pass_count={len(passes)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    print("network_used=False")
    print("api_key_required=False")
    print("private_endpoint_used=False")
    print("signed_request_used=False")
    print("order_endpoint_used=False")
    print("real_order_request_created=False")
    print("real_order_submitted=False")
    print("paper_start_allowed=False")
    print("live_trading_enabled=False")
    print("runtime_publish_allowed=False")
    print("config_write_allowed=False")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
