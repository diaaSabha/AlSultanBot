
from pathlib import Path

FILES = [
    Path("research/public_derivatives_walk_forward_oos_validation_r54_3.py"),
    Path("data/public_derivatives_walk_forward_oos_validation_r54_3.py"),
    Path("tests/test_public_derivatives_walk_forward_oos_validation_r54_3.py"),
    Path("docs/PUBLIC_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_R54_3.md"),
]
REQUIRED = [
    "VERSION = \"0.45.7.54-r54.3\"",
    "reserved_holdout_only",
    "candidate_rules_modified=False",
    "candidate_selection_on_oos=False",
    "parameter_tuning_on_oos=False",
    "train_rows_used_for_oos_metrics=False",
    "public_network_requests_executed=False",
    "paper_start_allowed=False",
    "real_order_created=False",
    "runtime_parameters_published=False",
    "information_bars_used=False",
    "price_extension_signal_used=False",
    "r50_r51_signal_used=False",
    "R54_4_PUBLIC_DERIVATIVES_ACCEPTANCE_GATE_REVIEW_NO_ACTIVATION",
]
FORBIDDEN = [
    "send_order",
    "create_order",
    "signed_request=True",
    "api_key_used=True",
    "paper_start_allowed=True",
    "real_order_created=True",
    "runtime_parameters_published=True",
]

def main():
    failures = []
    pass_count = 0
    for p in FILES:
        if p.exists():
            pass_count += 1
        else:
            failures.append(f"MISSING_FILE:{p}")
    text = "\n".join(p.read_text(encoding="utf-8") for p in FILES if p.exists())
    for token in REQUIRED:
        if token in text:
            pass_count += 1
        else:
            failures.append(f"MISSING_REQUIRED_TOKEN:{token}")
    for token in FORBIDDEN:
        if token in text:
            failures.append(f"FORBIDDEN_TOKEN_PRESENT:{token}")
        else:
            pass_count += 1
    status = "PASS" if not failures else "FAIL"
    print(f"r54_3_public_derivatives_walk_forward_oos_validation_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
