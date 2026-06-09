
from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_FILES = [
    "research/live_public_pre_paper_profitability_replay_gate.py",
    "data/pre_paper_profitability_replay_gate_r48_smoke.py",
    "data/live_public_pre_paper_profitability_replay_gate_r48_smoke.py",
    "tests/test_live_public_pre_paper_profitability_replay_gate.py",
    "tools/audit_r48_9_r1_live_public_pre_paper_profitability_replay_gate.py",
    "docs/R48_9_R1_LIVE_PUBLIC_PRE_PAPER_PROFITABILITY_REPLAY_GATE.md",
]
REQUIRED_TEXT = [
    "VERSION = \"0.45.7.48-r48.9-r1\"",
    "BINANCE_PUBLIC_BASE_URLS",
    "PUBLIC_KLINES_PATH = \"/api/v3/klines\"",
    "fetch_binance_public_klines",
    "run_live_public_pre_paper_profitability_replay_gate",
    "live_public_network_required",
    "public_network_requests_limited_to_market_data",
    "binance_public_market_data_only",
    "fees_and_slippage_included=True",
    "no_parameter_tuning_during_replay=True",
    "paper_trading_started",
    "paper_order_created",
    "real_order_created",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "next_controlled_paper_pilot_start_package_allowed",
]
FORBIDDEN_TEXT = [
    "send_order(",
    "create_order(",
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "signed_request=True",
    "api_key_used=True",
    "private_endpoint_used=True",
    "order_endpoint_used=True",
    "paper_order_created=True",
    "real_order_created=True",
    "live_trading=True",
    "paper_trading_started=True",
    "\"parameter_tuning_during_replay\": True",
]
PARSE_FILES = [
    "research/live_public_pre_paper_profitability_replay_gate.py",
    "data/pre_paper_profitability_replay_gate_r48_smoke.py",
    "data/live_public_pre_paper_profitability_replay_gate_r48_smoke.py",
    "tests/test_live_public_pre_paper_profitability_replay_gate.py",
    "tools/audit_r48_9_r1_live_public_pre_paper_profitability_replay_gate.py",
]


def main() -> None:
    pass_count = 0
    fail_count = 0
    rows = []
    for rel in REQUIRED_FILES:
        ok = Path(rel).exists()
        rows.append((ok, f"REQUIRED_FILE::{rel}"))
    source_text = ""
    if Path("research/live_public_pre_paper_profitability_replay_gate.py").exists():
        source_text += Path("research/live_public_pre_paper_profitability_replay_gate.py").read_text(encoding="utf-8")
    if Path("data/live_public_pre_paper_profitability_replay_gate_r48_smoke.py").exists():
        source_text += "\n" + Path("data/live_public_pre_paper_profitability_replay_gate_r48_smoke.py").read_text(encoding="utf-8")
    for token in REQUIRED_TEXT:
        rows.append((token in source_text, f"REQUIRED_TEXT::{token}"))
    for token in FORBIDDEN_TEXT:
        rows.append((token not in source_text, f"NO_FORBIDDEN_TEXT::{token}"))
    for rel in PARSE_FILES:
        try:
            ast.parse(Path(rel).read_text(encoding="utf-8"))
            rows.append((True, f"AST_PARSE::{rel}"))
        except Exception as exc:
            rows.append((False, f"AST_PARSE::{rel}::{type(exc).__name__}"))
    for ok, label in rows:
        if ok:
            pass_count += 1
        else:
            fail_count += 1
    print(f"r48_9_r1_audit_status={'PASS' if fail_count == 0 else 'FAIL'}")
    print(f"r48_9_r1_audit_pass_count={pass_count}")
    print(f"r48_9_r1_audit_fail_count={fail_count}")
    for ok, label in rows:
        print(f"[{'PASS' if ok else 'FAIL'}] {label}")
    if fail_count:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
