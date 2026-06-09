from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES_REQUIRED = [
    "research/edge_evidence_reconstruction_r51.py",
    "data/edge_evidence_reconstruction_r51.py",
    "data/extended_public_aggtrade_collection_r51.py",
    "tests/test_edge_evidence_reconstruction_r51.py",
    "docs/R51_EDGE_EVIDENCE_RECONSTRUCTION.md",
]
FORBIDDEN_TEXT = [
    "create_order", "new_order", "order/test", "/api/v3/order", "/sapi/", "X-MBX-APIKEY",
    "private_endpoint_used = True", "signed_request_used = True", "live_trading = True",
    "paper_trading_started = True", "runtime_parameters_published = True", "real_order_created = True",
    "grid_search_allowed = True", "threshold_tuning_allowed = True",
]
REQUIRED_TEXT_BY_FILE = {
    "research/edge_evidence_reconstruction_r51.py": [
        "VERSION = \"0.45.7.51-r51.0\"", "TARGET_AGG_TRADES_PER_SYMBOL = 1_000_000",
        "MIN_INFORMATION_BARS_PER_CANDIDATE = 2_600", "MIN_REPLAY_TRADES_PER_EXECUTION_MODE = 200",
        "TARGET_REWARD_R = 1.35", "simulate_atr_sltp_trade", "fixed_three_bar_exit_used",
        "CALIBRATED_CANCEL_FILL_PROBABILITY_FLOOR = 0.45", "CALIBRATED_OFI_CANCEL_CEILING = 0.95",
        "r48_brain_integration_deferred_to_r51_3", "runtime_parameters_published", "real_order_created",
    ],
    "data/extended_public_aggtrade_collection_r51.py": [
        "/api/v3/aggTrades", "TARGET_AGG_TRADES_PER_SYMBOL = 1_000_000", "--smoke",
        "public_network_requests_executed", "paper_order_created", "real_order_created", "live_trading",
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

    text_files = [rel for rel in FILES_REQUIRED if not rel.startswith("tests/")]
    all_text = "\n".join((ROOT / rel).read_text(encoding="utf-8", errors="ignore") for rel in text_files if (ROOT / rel).exists())
    for token in FORBIDDEN_TEXT:
        add(f"forbidden_text_absent::{token}", token not in all_text)

    for rel, tokens in REQUIRED_TEXT_BY_FILE.items():
        text = (ROOT / rel).read_text(encoding="utf-8", errors="ignore") if (ROOT / rel).exists() else ""
        for token in tokens:
            add(f"required_text::{rel}::{token}", token in text)

    add("only_public_aggtrades_endpoint_declared_for_collection", "/api/v3/aggTrades" in all_text and "/api/v3/klines" not in all_text)
    add("atr_exit_replaces_fixed_three_bar", "simulate_atr_sltp_trade" in all_text and "fixed_three_bar_exit_used\": False" in all_text)
    add("no_runtime_publish_literal_true", "runtime_parameters_published\": True" not in all_text)
    add("no_order_literal_true", "real_order_created\": True" not in all_text and "paper_order_created\": True" not in all_text)
    add("r48_brain_deferred_not_faked", "r48_brain_integration_used\": False" in all_text and "r48_brain_integration_deferred_to_r51_3\": True" in all_text)

    fail = [(n, d) for n, ok, d in checks if not ok]
    print("r51_edge_evidence_reconstruction_audit_status=" + ("PASS" if not fail else "FAIL"))
    print(f"pass_count={len(checks) - len(fail)}")
    print(f"fail_count={len(fail)}")
    print(f"failures={fail}")
    if fail:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
