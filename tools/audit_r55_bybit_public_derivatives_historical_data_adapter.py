from pathlib import Path
import ast

REQUIRED_FILES = [
    Path("research/bybit_public_derivatives_historical_data_adapter_r55_0.py"),
    Path("data/bybit_public_derivatives_historical_data_adapter_r55_0.py"),
    Path("tests/test_bybit_public_derivatives_historical_data_adapter_r55_0.py"),
    Path("docs/BYBIT_PUBLIC_DERIVATIVES_HISTORICAL_DATA_ADAPTER_R55_0.md"),
]
REQUIRED_SNIPPETS = [
    'VERSION = "0.45.7.55-r55.0"',
    'GET /v5/market/open-interest',
    'GET /v5/market/account-ratio',
    'GET /v5/market/funding/history',
    'OPEN_INTEREST_ENDPOINT = "/v5/market/open-interest"',
    'ACCOUNT_RATIO_ENDPOINT = "/v5/market/account-ratio"',
    'FUNDING_ENDPOINT = "/v5/market/funding/history"',
    'api_key_required": False',
    'api_key_loaded": False',
    'signed_request_used": False',
    'order_endpoint_used": False',
    'paper_start_allowed": False',
    'runtime_parameters_published": False',
    'R55_1_BYBIT_EXPANDED_DERIVATIVES_DATASET_BUILDER_NO_ACTIVATION',
]
FORBIDDEN_SNIPPETS = [
    "api_secret",
    "X-BAPI-SIGN",
    "X-BAPI-API-KEY",
    "send_order",
    "create_order",
    "/v5/order",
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
    combined = ""
    for path in REQUIRED_FILES:
        if path.exists():
            combined += "\n" + path.read_text(encoding="utf-8")
            if path.suffix == ".py":
                try:
                    ast.parse(path.read_text(encoding="utf-8"))
                    pass_count += 1
                except SyntaxError as exc:
                    failures.append(f"syntax_error:{path}:{exc}")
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
    print(f"r55_bybit_public_derivatives_historical_data_adapter_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
