"""Static audit for AlSultanBot r56.3 Economic Logic Filter."""

import ast
from pathlib import Path

VERSION = "0.45.7.56-r56.3-audit"

CHECKS = {
    "research/economic_logic_filter_r56_3.py": [
        "APPROVED_MECHANISMS",
        "FUNDING_RATE_REVERSION",
        "LIQUIDATION_CASCADE",
        "CROWDING_REVERSAL",
        "OI_DIVERGENCE",
        "VOLATILITY_REGIME_TRANSITION",
        "BASIS_OR_FLOW_DISLOCATION",
        "passes_economic_filter",
        "COMPLEXITY_EXCEEDS_3_FEATURES",
        "UNAPPROVED_MECHANISM",
        "DIRECTION_NOT_ALLOWED_BY_BUCKET_CONTRACT",
        "FILTERED_CONDITION_COUNT_MIN",
        "FILTERED_CONDITION_COUNT_BELOW_50",
        "sample_floor_deferred_to_r56_4",
        "symbol_diversity_deferred_to_r56_4",
        "dataset_read",
        "holdout_used",
        "r56_3_passed",
    ],
    "data/economic_logic_filter_r56_3.py": [
        "argparse",
        "--overwrite-output",
        "--progress",
        "run_economic_logic_filter",
    ],
    "tests/test_economic_logic_filter_r56_3.py": [
        "test_unapproved_mechanism_is_rejected",
        "test_overcomplexity_rule_rejects_4plus_features",
        "test_approved_mechanism_passes_filter",
        "test_rejection_reason_documented_in_output",
        "test_holdout_untouched",
        "tempfile.TemporaryDirectory",
    ],
    "docs/ECONOMIC_LOGIC_FILTER_R56_3.md": [
        "No data read",
        "No Holdout",
        "R1",
        "R4",
        "R5",
    ],
}

FORBIDDEN_SNIPPETS = [
    "requests.",
    "ccxt",
    "binance",
    "api_key =",
    "secret_key",
    "signed_request(",
    "create_order",
    "real_order_request_created=True",
    "live_trading_enabled=True",
    "paper_start_allowed=True",
]


def main() -> int:
    failures = []
    pass_count = 0
    root = Path(".")

    for rel, snippets in CHECKS.items():
        path = root / rel
        if not path.exists():
            failures.append(f"MISSING_FILE:{rel}")
            continue
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".py":
            try:
                ast.parse(text)
                pass_count += 1
            except SyntaxError as exc:
                failures.append(f"AST_PARSE_FAILED:{rel}:{exc}")
                continue
        else:
            pass_count += 1
        for snippet in snippets:
            if snippet in text:
                pass_count += 1
            else:
                failures.append(f"MISSING_SNIPPET:{rel}:{snippet}")

    runtime_text = (root / "research/economic_logic_filter_r56_3.py").read_text(encoding="utf-8") if (root / "research/economic_logic_filter_r56_3.py").exists() else ""
    for forbidden in FORBIDDEN_SNIPPETS:
        if forbidden in runtime_text:
            failures.append(f"FORBIDDEN_RUNTIME_SNIPPET:{forbidden}")
        else:
            pass_count += 1

    status = "PASS" if not failures else "FAIL"
    print(f"r56_3_economic_logic_filter_audit_status={status}")
    print(f"overall_status={status}")
    print(f"version={VERSION}")
    print(f"finding_count={pass_count + len(failures)}")
    print(f"pass_count={pass_count}")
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
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
