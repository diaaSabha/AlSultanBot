from pathlib import Path
import ast
import sys

REQUIRED_FILES = [
    Path("research/public_derivatives_fixed_signal_construction_r54_2.py"),
    Path("data/public_derivatives_fixed_signal_construction_r54_2.py"),
    Path("tests/test_public_derivatives_fixed_signal_construction_r54_2.py"),
    Path("docs/PUBLIC_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_R54_2.md"),
]
REQUIRED_SNIPPETS = [
    "VERSION = \"0.45.7.54-r54.2\"",
    "train_only_candidate_construction_used",
    "holdout_metrics_calculated=False",
    "holdout_used_for_candidate_selection=False",
    "public_network_requests_executed=False",
    "runtime_parameters_published=False",
    "real_order_created=False",
    "R54_3_PUBLIC_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_NO_ACTIVATION",
]
FORBIDDEN_SNIPPETS = [
    "send_order",
    "create_order",
    "signed_request=True",
    "api_key_used=True",
    "paper_trading_started=True",
    "live_trading=True",
]


def main() -> None:
    failures = []
    pass_count = 0
    for path in REQUIRED_FILES:
        if path.exists():
            pass_count += 1
        else:
            failures.append(f"missing_file:{path}")
    module = REQUIRED_FILES[0]
    if module.exists():
        text = module.read_text(encoding="utf-8")
        try:
            ast.parse(text)
            pass_count += 1
        except SyntaxError as exc:
            failures.append(f"syntax_error:{exc}")
        for snippet in REQUIRED_SNIPPETS:
            if snippet in text:
                pass_count += 1
            else:
                failures.append(f"missing_snippet:{snippet}")
        for snippet in FORBIDDEN_SNIPPETS:
            if snippet in text:
                failures.append(f"forbidden_snippet:{snippet}")
            else:
                pass_count += 1
    status = "PASS" if not failures else "FAIL"
    print(f"r54_2_public_derivatives_fixed_signal_construction_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
