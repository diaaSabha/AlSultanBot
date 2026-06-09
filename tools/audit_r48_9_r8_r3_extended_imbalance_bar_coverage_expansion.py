from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES_REQUIRED = [
    "research/institutional_event_time_bars.py",
    "research/institutional_extended_event_tape_builder.py",
    "research/institutional_extended_imbalance_bar_coverage_expansion.py",
    "data/institutional_extended_imbalance_bar_coverage_expansion_r48.py",
    "tests/test_institutional_extended_imbalance_bar_coverage_expansion_r48.py",
    "docs/R48_9_R8_R3_EXTENDED_IMBALANCE_BAR_COVERAGE_EXPANSION.md",
]
FORBIDDEN_TEXT = [
    "create_order", "new_order", "order/test", "/api/v3/order", "/sapi/", "apiKey", "X-MBX-APIKEY",
    "private_endpoint_used = True", "signed_request_used = True", "live_trading = True",
    "paper_trading_started = True", "runtime_parameters_published = True",
    "imbalance_thresholds_changed\": True", "information_bar_parameters_tuned\": True",
]
REQUIRED_TEXT_BY_FILE = {
    "research/institutional_extended_imbalance_bar_coverage_expansion.py": [
        "Extended Imbalance Bar Coverage Expansion", "build_r8_r3_config",
        "target_agg_trades_per_symbol: int = 50_000", "imbalance_thresholds_changed",
        "information_bar_parameters_tuned", "coverage_expansion_only", "run_extended_imbalance_bar_coverage_expansion",
        "r48_9_r8_r3_status", "r9_r1_atr_geometry_allowed_for_review",
        "replay_validation_executed", "runtime_parameters_published", "paper_order_created", "real_order_created",
    ],
    "data/institutional_extended_imbalance_bar_coverage_expansion_r48.py": [
        "/api/v3/aggTrades", "--target-trades-per-symbol", "--smoke", "fetch_binance_agg_trade_page",
        "coverage_expansion_only=True", "imbalance_thresholds_changed=False", "paper_start_disabled=True", "orders_disabled=True",
    ],
}


def main() -> None:
    checks = []
    def add(name: str, passed: bool, detail: str = "") -> None:
        checks.append((name, passed, detail))

    for rel in FILES_REQUIRED:
        add(f"required_file::{rel}", (ROOT / rel).exists())

    for rel in FILES_REQUIRED:
        path = ROOT / rel
        if not path.exists() or path.suffix != ".py":
            continue
        try:
            ast.parse(path.read_text(encoding="utf-8"))
            add(f"python_ast_parse::{rel}", True)
        except SyntaxError as exc:
            add(f"python_ast_parse::{rel}", False, str(exc))

    text_files = [rel for rel in FILES_REQUIRED if not rel.startswith("tools/")]
    all_text = "\n".join((ROOT / rel).read_text(encoding="utf-8", errors="ignore") for rel in text_files if (ROOT / rel).exists())
    for token in FORBIDDEN_TEXT:
        add(f"forbidden_text_absent::{token}", token not in all_text)

    for rel, tokens in REQUIRED_TEXT_BY_FILE.items():
        text = (ROOT / rel).read_text(encoding="utf-8", errors="ignore") if (ROOT / rel).exists() else ""
        for token in tokens:
            add(f"required_text::{rel}::{token}", token in text)

    add("only_public_aggtrades_endpoint_declared", "/api/v3/aggTrades" in all_text and "/api/v3/klines" not in all_text)
    add("no_runtime_publish_literal_true", "runtime_parameters_published\": True" not in all_text)
    add("no_paper_start_literal_true", "paper_trading_started\": True" not in all_text)
    add("no_order_literal_true", "real_order_created\": True" not in all_text and "paper_order_created\": True" not in all_text)
    add("no_imbalance_tuning_in_r8_r3", "imbalance_thresholds_changed" in all_text and "information_bar_parameters_tuned" in all_text)

    fail = [(n, d) for n, ok, d in checks if not ok]
    print("r48_9_r8_r3_audit_status=" + ("PASS" if not fail else "FAIL"))
    print(f"pass_count={len(checks) - len(fail)}")
    print(f"fail_count={len(fail)}")
    print(f"failures={fail}")
    if fail:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
