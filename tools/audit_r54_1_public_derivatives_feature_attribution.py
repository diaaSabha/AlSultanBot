"""Static audit for r54.1 Public Derivatives Feature Attribution patch."""
from __future__ import annotations

from pathlib import Path
import ast
import sys

REQUIRED_FILES = [
    "research/public_derivatives_feature_attribution_r54_1.py",
    "data/public_derivatives_feature_attribution_r54_1.py",
    "tests/test_public_derivatives_feature_attribution_r54_1.py",
    "docs/PUBLIC_DERIVATIVES_FEATURE_ATTRIBUTION_R54_1.md",
]
REQUIRED_SNIPPETS = [
    "VERSION = \"0.45.7.54-r54.1\"",
    "\"public_network_requests_executed\": False",
    "\"strategy_selected\": False",
    "\"signal_candidate_selected\": False",
    "\"walk_forward_validation_used\": False",
    "\"oos_acceptance_gate_used\": False",
    "\"runtime_parameters_published\": False",
    "\"real_order_created\": False",
    "PUBLIC_DERIVATIVES_FEATURE_ATTRIBUTION_READY_FOR_CANDIDATE_CONSTRUCTION_NO_ACTIVATION",
    "R54_2_PUBLIC_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION",
]
FORBIDDEN_SNIPPETS = [
    "send_order",
    "create_order",
    "order_endpoint_used=True",
    "live_trading=True",
    "paper_trading_started=True",
    "api_key_used=True",
    "private_endpoint_used=True",
]


def main() -> int:
    root = Path.cwd()
    failures = []
    pass_count = 0
    for rel in REQUIRED_FILES:
        path = root / rel
        if path.exists():
            pass_count += 1
        else:
            failures.append(f"missing_file:{rel}")
    module_path = root / "research/public_derivatives_feature_attribution_r54_1.py"
    text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""
    if text:
        try:
            ast.parse(text)
            pass_count += 1
        except SyntaxError as exc:
            failures.append(f"syntax_error:{exc}")
    for snippet in REQUIRED_SNIPPETS:
        if snippet in text:
            pass_count += 1
        else:
            failures.append(f"missing_required_snippet:{snippet}")
    for snippet in FORBIDDEN_SNIPPETS:
        if snippet in text:
            failures.append(f"forbidden_snippet_present:{snippet}")
        else:
            pass_count += 1
    status = "PASS" if not failures else "FAIL"
    print(f"r54_1_public_derivatives_feature_attribution_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
