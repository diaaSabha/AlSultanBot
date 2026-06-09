import ast
from pathlib import Path

VERSION = "0.45.7.56-r56.4-r2-audit"
REQUIRED_FILES = [
    Path("research/train_candidate_builder_r56_4.py"),
    Path("data/train_candidate_builder_r56_4.py"),
    Path("tests/test_train_candidate_builder_r56_4.py"),
    Path("docs/TRAIN_CANDIDATE_BUILDER_R56_4.md"),
    Path("README_R56_4.txt"),
]

REQUIRED_SNIPPETS = {
    "research/train_candidate_builder_r56_4.py": [
        "COLUMN_ALIAS_MAP",
        "bybit_long_short_account_ratio",
        "bybit_funding_zscore_30",
        "bybit_oi_price_divergence",
        "BEST_NET_R_COL = \"best_net_r\"",
        "LONG_NET_R_COL = \"long_net_r\"",
        "SHORT_NET_R_COL = \"short_net_r\"",
        "LABEL_COL = \"directional_long_short_label_SIGN_WIN_LOSS\"",
        "NET_R_COL = \"directional_long_short_net_r\"",
        "TIMESTAMP_COL = \"open_time_ms\"",
        "def parse_label",
        "def directional_label_source",
        "def _get_directional_label",
        "def directional_net_r_source",
        "def _get_directional_net_r",
        "label = _get_directional_label(row, direction)",
        "net_r = _get_directional_net_r(row, direction)",
        "best_net_r_used_for_metrics",
        "best_net_r_used_for_train_metrics",
        "def _row_matches_buckets",
        "actual_col = COLUMN_ALIAS_MAP.get(feature, feature)",
        "BUCKET_EVAL",
        "TRAIN_SAMPLE_COUNT_BELOW_FLOOR",
        "TRAIN_WIN_RATE_BELOW_FLOOR",
        "TRAIN_NET_R_NOT_POSITIVE",
        "TRAIN_PF_BELOW_FLOOR",
        "TRAIN_SYMBOL_COVERAGE_INSUFFICIENT",
        "TRAIN_TOP_SYMBOL_DOMINATES",
        "def lock_candidate",
        "holdout_seen_at_lock",
        "parameter_tuning_on_oos",
        "sha256:",
        "holdout_used_for_selection",
        "r56_4_oos_eligible_candidates.csv",
    ],
    "data/train_candidate_builder_r56_4.py": [
        "argparse",
        "--overwrite-output",
        "--progress",
        "run_train_candidate_builder",
    ],
    "tests/test_train_candidate_builder_r56_4.py": [
        "test_chronological_split_preserved",
        "test_holdout_rows_never_evaluated",
        "test_passing_candidate_has_all_required_fields",
        "test_rule_hash_generated_before_oos",
        "test_directional_label_replaces_best_net_r_bias",
        "test_short_direction_uses_short_net_r",
        "test_long_label_controls_win_rate_while_net_r_controls_economics",
        "test_win_rate_gate_rejects_below_50pct",
        "test_net_r_gate_rejects_negative",
        "test_symbol_coverage_gate_rejects_fewer_than_4",
        "test_top_symbol_dominance_gate",
        "test_candidate_locked_json_written",
        "test_column_alias_map_is_used_for_bucket_matching",
    ],
}

FORBIDDEN_RUNTIME_SNIPPETS = [
    "requests.", "urllib.request", "http.client", "ccxt", "binance", "bybit_private",
    "create_order", "place_order", "send_order", "secret_key",
    "row.get(NET_R_COL)",
]


def _check(condition, message, failures, passes):
    if condition:
        passes.append(message)
    else:
        failures.append(message)


def main() -> int:
    failures = []
    passes = []

    for path in REQUIRED_FILES:
        _check(path.exists(), f"required_file_exists:{path}", failures, passes)

    for path_text, snippets in REQUIRED_SNIPPETS.items():
        path = Path(path_text)
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        for snippet in snippets:
            _check(snippet in text, f"snippet_present:{path_text}:{snippet}", failures, passes)

    runtime_files = [Path("research/train_candidate_builder_r56_4.py"), Path("data/train_candidate_builder_r56_4.py")]
    for path in runtime_files:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        try:
            ast.parse(text)
            passes.append(f"ast_parse_ok:{path}")
        except SyntaxError as exc:
            failures.append(f"ast_parse_failed:{path}:{exc}")
        lowered = text.lower()
        for forbidden in FORBIDDEN_RUNTIME_SNIPPETS:
            _check(forbidden.lower() not in lowered, f"forbidden_absent:{path}:{forbidden}", failures, passes)

    overall = "PASS" if not failures else "FAIL"
    print(f"r56_4_train_candidate_builder_audit_status={overall}")
    print(f"overall_status={overall}")
    print(f"version={VERSION}")
    print(f"finding_count={len(passes) + len(failures)}")
    print(f"pass_count={len(passes)}")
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
