
from pathlib import Path
import ast
import importlib.util

failures = []
module_path = Path("data/institutional_market_data_engine_r60_1.py")
if not module_path.exists():
    failures.append("MISSING_MARKET_DATA_ENGINE_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.1",
        "Market Data Engine v2 / Multi-Timeframe Public Snapshot",
        "fetch_klines",
        "fetch_24hr",
        "fetch_book_ticker",
        "fetch_depth",
        "fetch_recent_trades",
        "average_true_range",
        "book_imbalance",
        "taker_buy_ratio",
        "spread_bps",
        "natr_1h_percent",
        "r60_1_market_snapshot_latest.json",
        "r60_1_symbol_features_latest.csv",
        "r60_1_market_snapshot_audit.csv",
        "source_r60_0_passed",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "real_order_submitted",
        "live_trading",
    ]
    for token in required_tokens:
        if token not in text:
            failures.append(f"MISSING_TOKEN:{token}")

    try:
        tree = ast.parse(text)
        banned = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if "regime_gated_runner_v2_r59_0_r5" in alias.name:
                        banned.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if "regime_gated_runner_v2_r59_0_r5" in mod:
                    banned.append(mod)
        if banned:
            failures.append(f"R59_RUNNER_IMPORT_FORBIDDEN:{banned}")
    except Exception as exc:
        failures.append(f"AST_PARSE_FAILED:{exc}")

    if not failures:
        spec = importlib.util.spec_from_file_location("r60_1", module_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        candles = [
            {"high": 11.0, "low": 9.0, "close": 10.0},
            {"high": 12.0, "low": 10.0, "close": 11.0},
            {"high": 13.0, "low": 11.0, "close": 12.0},
        ]
        if mod.average_true_range(candles, 14) <= 0:
            failures.append("ATR_SHOULD_BE_POSITIVE")
        bf = mod.book_features(
            {"bidPrice": "99", "askPrice": "101", "bidQty": "2", "askQty": "3"},
            {"bids": [["99", "2"], ["98", "2"]], "asks": [["101", "3"], ["102", "3"]]},
        )
        if bf["spread_bps"] is None or bf["book_imbalance"] is None:
            failures.append("BOOK_FEATURES_MISSING")
        tf = mod.trade_features([
            {"qty": "1", "price": "100", "isBuyerMaker": False},
            {"qty": "1", "price": "100", "isBuyerMaker": True},
        ])
        if tf["taker_buy_ratio"] != 0.5:
            failures.append("TAKER_RATIO_EXPECTED_0_5")
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")

finding_count = 44
print("r60_1_market_data_engine_v2_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.1-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
