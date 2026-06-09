
from pathlib import Path
import ast

REQUIRED_FILES = [
    Path("research/bybit_derivatives_feature_attribution_r55_2.py"),
    Path("data/bybit_derivatives_feature_attribution_r55_2.py"),
    Path("tests/test_bybit_derivatives_feature_attribution_r55_2.py"),
    Path("docs/BYBIT_DERIVATIVES_FEATURE_ATTRIBUTION_R55_2.md"),
]
REQUIRED_SNIPPETS = [
    'VERSION = "0.45.7.55-r55.2"',
    'BYBIT_DERIVATIVES_FEATURE_ATTRIBUTION_READY_FOR_CANDIDATE_CONSTRUCTION_NO_ACTIVATION',
    'R55_3_BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION',
    'r55_2_bybit_derivatives_directional_samples.csv',
    'r55_2_bybit_derivative_feature_attribution.csv',
    'r55_2_top_bybit_derivative_conditions.csv',
    'bybit_oi_change_zscore_30',
    'bybit_funding_x_account',
    'bybit_oi_divergence_x_account',
    'bybit_derivative_contrarian_setup',
    'candidate_construction_used=False',
    'strategy_selected=False',
    'signal_candidate_selected=False',
    'walk_forward_validation_used=False',
    'oos_acceptance_gate_used=False',
    'parameter_tuning_on_oos=False',
    'public_network_requests_executed=False',
    'network_used=False',
    'coin_glass_used=False',
    'api_key_required=False',
    'api_key_loaded=False',
    'api_key_persisted=False',
    'private_endpoint_used=False',
    'signed_request_used=False',
    'order_endpoint_used=False',
    'paper_start_allowed=False',
    'runtime_parameters_published=False',
]
FORBIDDEN_SNIPPETS = [
    "urllib.request.urlopen",
    "requests.get",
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
            failures.append(f"missing_required_snippet:{snippet}")
    for snippet in FORBIDDEN_SNIPPETS:
        if snippet in combined:
            failures.append(f"forbidden_snippet_present:{snippet}")
        else:
            pass_count += 1
    status = "PASS" if not failures else "FAIL"
    print(f"r55_2_bybit_derivatives_feature_attribution_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
