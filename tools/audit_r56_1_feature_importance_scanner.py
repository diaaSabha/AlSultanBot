import ast
from pathlib import Path

VERSION = "0.45.7.56-r56.1-r11-audit"
REQUIRED_SNIPPETS = {
    "research/feature_importance_scanner_r56_1.py": [
        "LABEL_COL = \"best_net_r\"",
        "NET_R_COL = \"best_net_r\"",
        "COLUMN_ALIAS_MAP",
        "bybit_funding_zscore_30",
        "bybit_long_short_account_ratio",
        "bybit_oi_price_divergence",
        "best_net_r_SIGN_WIN_LOSS",
        "compute_nmi",
        "compute_ttest_cohens_d",
        "999999.0",
        "holdout_used_for_feature_ranking",
        "r55_1_bybit_expanded_derivatives_feature_dataset.csv",
    ],
    "data/feature_importance_scanner_r56_1.py": [
        "from research.feature_importance_scanner_r56_1 import main",
    ],
    "tests/test_feature_importance_scanner_r56_1.py": [
        "test_parse_label_derives_win_loss_from_best_net_r",
        "test_parse_directional_outcome_uses_long_short_net_r",
        "test_actual_r55_1_schema_passes_column_validation",
        "test_scan_uses_directional_net_r_not_best_net_r",
    ],
}

SAFETY_FORBIDDEN = [
    "create_order",
    "signed_request_used=True",
    "private_endpoint_used=True",
    "api_key =",
    "live_trading = True",
    "paper_start_allowed = True",
]


def ast_parse_file(path: Path):
    try:
        ast.parse(path.read_text(encoding="utf-8"))
        return True, ""
    except SyntaxError as exc:
        return False, f"{exc.__class__.__name__}:{exc}"


def main():
    failures = []
    pass_count = 0
    finding_count = 0
    for file_name, snippets in REQUIRED_SNIPPETS.items():
        path = Path(file_name)
        finding_count += 1
        if not path.exists():
            failures.append(f"MISSING_FILE:{file_name}")
            continue
        ok, err = ast_parse_file(path)
        if not ok:
            failures.append(f"AST_PARSE:{file_name}:{err}")
            continue
        pass_count += 1
        text = path.read_text(encoding="utf-8")
        for snippet in snippets:
            finding_count += 1
            if snippet not in text:
                failures.append(f"MISSING_SNIPPET:{file_name}:{snippet}")
            else:
                pass_count += 1
        for forbidden in SAFETY_FORBIDDEN:
            finding_count += 1
            if forbidden in text:
                failures.append(f"FORBIDDEN_SNIPPET:{file_name}:{forbidden}")
            else:
                pass_count += 1

    overall = "PASS" if not failures else "FAIL"
    print(f"r56_1_feature_importance_scanner_audit_status={overall}")
    print(f"overall_status={overall}")
    print(f"version={VERSION}")
    print(f"finding_count={finding_count}")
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
    raise SystemExit(0 if overall == "PASS" else 1)


if __name__ == "__main__":
    main()
