
from pathlib import Path
import ast

REQUIRED_FILES = [
    Path("research/bybit_expanded_derivatives_dataset_builder_r55_1.py"),
    Path("data/bybit_expanded_derivatives_dataset_builder_r55_1.py"),
    Path("tests/test_bybit_expanded_derivatives_dataset_builder_r55_1.py"),
    Path("docs/BYBIT_EXPANDED_DERIVATIVES_DATASET_BUILDER_R55_1.md"),
]
REQUIRED_SNIPPETS = [
    'VERSION = "0.45.7.55-r55.1"',
    'BYBIT_EXPANDED_DERIVATIVES_DATASET_READY_FOR_ATTRIBUTION_NO_ACTIVATION',
    'R55_2_BYBIT_DERIVATIVES_FEATURE_ATTRIBUTION_NO_ACTIVATION',
    'r55_1_bybit_expanded_derivatives_feature_dataset.csv',
    'bybit_oi_change_pct_1h',
    'bybit_long_short_account_ratio',
    'bybit_funding_rate_8h',
    'bybit_oi_price_divergence',
    'public_network_requests_executed": False',
    'api_key_required": False',
    'signed_request_used": False',
    'order_endpoint_used": False',
    'paper_start_allowed": False',
    'runtime_parameters_published": False',
]
FORBIDDEN_SNIPPETS = [
    "urllib.request.urlopen",
    "api_secret",
    "X-BAPI-SIGN",
    "X-BAPI-API-KEY",
    "create_order",
    "send_order",
    "/v5/order",
    "paper_trading_started=True",
    "live_trading=True",
]


def main() -> None:
    failures = []
    pass_count = 0
    combined = ""
    for path in REQUIRED_FILES:
        if path.exists():
            pass_count += 1
            text = path.read_text(encoding="utf-8")
            combined += "\n" + text
            if path.suffix == ".py":
                try:
                    ast.parse(text)
                    pass_count += 1
                except SyntaxError as exc:
                    failures.append(f"syntax_error:{path}:{exc}")
        else:
            failures.append(f"missing_file:{path}")
    for snippet in REQUIRED_SNIPPETS:
        if snippet in combined:
            pass_count += 1
        else:
            failures.append(f"missing_snippet:{snippet}")
    for snippet in FORBIDDEN_SNIPPETS:
        if snippet in combined:
            failures.append(f"forbidden_snippet:{snippet}")
        else:
            pass_count += 1
    status = "PASS" if not failures else "FAIL"
    print(f"r55_1_bybit_expanded_derivatives_dataset_builder_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
