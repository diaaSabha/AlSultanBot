import ast
from pathlib import Path

VERSION = "0.45.7.56-r56.5-r1-audit"

REQUIRED_FILES = [
    Path("research/oos_edge_validator_r56_5.py"),
    Path("data/oos_edge_validator_r56_5.py"),
    Path("tests/test_oos_edge_validator_r56_5.py"),
    Path("docs/OOS_EDGE_VALIDATOR_R56_5.md"),
    Path("README_R56_5.txt"),
]

SNIPPETS = {
    "research/oos_edge_validator_r56_5.py": [
        "OOS_WINDOWS_TOTAL",
        "OOS_WINDOWS_PASS_MIN",
        "OOS_SAMPLE_COUNT_MIN",
        "RULE_HASH_TAMPERED_CANDIDATE_INVALID",
        "confidence_interval_95",
        "build_oos_windows",
        "parameter_tuning_on_oos",
        "holdout_used_for_selection",
        "signal_policy_",
        "COLUMN_ALIAS_MAP",
        "BEST_NET_R_COL = \"best_net_r\"",
        "LONG_NET_R_COL = \"long_net_r\"",
        "SHORT_NET_R_COL = \"short_net_r\"",
        "LABEL_COL = \"directional_net_r_SIGN_WIN_LOSS\"",
        "NET_R_COL = \"directional_long_short_net_r\"",
        "def directional_net_r_source",
        "def _get_directional_net_r",
        "net_r = _get_directional_net_r(row, direction)",
        "best_net_r_used_for_oos_metrics",
    ],
    "data/oos_edge_validator_r56_5.py": [
        "argparse",
        "--overwrite-output",
        "--progress",
        "run_oos_edge_validator",
    ],
    "tests/test_oos_edge_validator_r56_5.py": [
        "test_rule_hash_verified_before_oos_evaluation",
        "test_tampered_hash_raises_blocker",
        "test_expanding_windows_are_strictly_chronological",
        "test_parameter_tuning_on_oos_is_false",
        "test_holdout_used_for_selection_is_false",
        "test_oos_gates_all_applied",
        "test_directional_oos_ignores_best_net_r_bias",
        "test_confidence_interval_computed",
        "test_validated_edge_writes_signal_policy_json",
    ],
}

FORBIDDEN = [
    "requests.", "urllib.request", "http.client", "ccxt", "binance", "create_order", "place_order",
    "secret_key", "live_trading=True", "paper_start_allowed=True",
    "row.get(NET_R_COL)",
]


def main() -> None:
    failures = []
    pass_count = 0

    for path in REQUIRED_FILES:
        if path.exists():
            pass_count += 1
        else:
            failures.append("MISSING_FILE:" + str(path))

    for path_text, snippets in SNIPPETS.items():
        path = Path(path_text)
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for snippet in snippets:
            if snippet in text:
                pass_count += 1
            else:
                failures.append("MISSING_SNIPPET:" + path_text + ":" + snippet)

    for path in [Path("research/oos_edge_validator_r56_5.py"), Path("data/oos_edge_validator_r56_5.py"), Path("tests/test_oos_edge_validator_r56_5.py")]:
        if path.exists():
            try:
                ast.parse(path.read_text(encoding="utf-8"))
                pass_count += 1
            except SyntaxError as exc:
                failures.append("AST_PARSE_FAILED:" + str(path) + ":" + str(exc))

    for path in [Path("research/oos_edge_validator_r56_5.py"), Path("data/oos_edge_validator_r56_5.py")]:
        if path.exists():
            text = path.read_text(encoding="utf-8")
            for forbidden in FORBIDDEN:
                if forbidden in text:
                    failures.append("FORBIDDEN_TOKEN:" + str(path) + ":" + forbidden)
                else:
                    pass_count += 1

    print("r56_5_oos_edge_validator_audit_status=" + ("PASS" if not failures else "FAIL"))
    print("overall_status=" + ("PASS" if not failures else "FAIL"))
    print("version=" + VERSION)
    print("finding_count=" + str(pass_count + len(failures)))
    print("pass_count=" + str(pass_count))
    print("fail_count=" + str(len(failures)))
    print("failures=" + repr(failures))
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


if __name__ == "__main__":
    main()
