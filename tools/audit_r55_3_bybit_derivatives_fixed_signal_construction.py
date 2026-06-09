
"""Static audit for r55.3 Bybit Derivatives Fixed Signal Construction."""
from pathlib import Path
import sys

FILES = [
    Path("research/bybit_derivatives_fixed_signal_construction_r55_3.py"),
    Path("data/bybit_derivatives_fixed_signal_construction_r55_3.py"),
    Path("tests/test_bybit_derivatives_fixed_signal_construction_r55_3.py"),
    Path("docs/BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_R55_3.md"),
]
REQUIRED_SNIPPETS = [
    "VERSION = \"0.45.7.55-r55.3\"",
    "SOURCE_STEP_VERSION = \"0.45.7.55-r55.2\"",
    "BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_COMPLETED",
    "R55_4_BYBIT_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_NO_ACTIVATION",
    "R55_3A_BYBIT_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION",
    "holdout_metrics_calculated=False",
    "holdout_used_for_candidate_selection=False",
    "public_network_requests_executed=False",
    "network_used=False",
    "api_key_required=False",
    "private_endpoint_used=False",
    "signed_request_used=False",
    "order_endpoint_used=False",
    "real_order_created=False",
    "runtime_parameters_published=False",
    "paper_start_allowed=False",
    "coin_glass_used=False",
    "information_bars_used=False",
    "price_extension_signal_used=False",
    "r50_r51_signal_used=False",
    "xgb_retrained=False",
]
FORBIDDEN_SNIPPETS = [
    "requests.get(",
    "urllib.request",
    "http.client",
    "COINGLASS_API_KEY",
    "BYBIT_API_KEY",
    "create_order",
    "place_order",
    "signed_request=True",
    "paper_trading_started=True",
    "runtime_parameters_published=True",
]


def main() -> int:
    failures = []
    for rel in FILES:
        if not rel.exists():
            failures.append(f"missing_file:{rel}")
    if not failures:
        text = "\n".join(p.read_text(encoding="utf-8") for p in FILES if p.exists())
        for snippet in REQUIRED_SNIPPETS:
            if snippet not in text:
                failures.append(f"missing_required_snippet:{snippet}")
        for snippet in FORBIDDEN_SNIPPETS:
            if snippet in text:
                failures.append(f"forbidden_snippet_present:{snippet}")
    status = "PASS" if not failures else "FAIL"
    print(f"r55_3_bybit_derivatives_fixed_signal_construction_audit_status={status}")
    print(f"pass_count={len(REQUIRED_SNIPPETS) + len(FILES) - len(failures) if not failures else 0}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
