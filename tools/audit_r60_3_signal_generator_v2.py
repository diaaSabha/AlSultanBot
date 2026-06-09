
from pathlib import Path
import ast
import importlib.util

failures = []
module_path = Path("data/institutional_signal_generator_r60_3.py")
if not module_path.exists():
    failures.append("MISSING_SIGNAL_GENERATOR_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.3",
        "Signal Generator v2 + Edge Signal Scoring",
        "r60_1_market_snapshot_latest.json",
        "r60_2_regime_snapshot_latest.json",
        "r60_3_signal_scores_latest.json",
        "r60_3_signal_scores_latest.csv",
        "TREND_BULL_LONG",
        "FUNDING_SHORT",
        "VOLATILITY_PULLBACK",
        "rsi_proxy",
        "macd_hist_proxy",
        "bollinger_position_proxy",
        "signal_score",
        "signal_tier",
        "signal_reason_codes",
        "signal_blocker_codes",
        "SIGNAL_GENERATOR_V2_READY_FOR_R60_4_ENTRY_QUALITY_GATE_NO_RUNTIME",
        "entry_gate_executed",
        "paper_position_created",
        "real_order_submitted",
        "private_endpoint_used",
        "order_endpoint_used",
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
        spec = importlib.util.spec_from_file_location("r60_3", module_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "network_used"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")

        market = {
            "r60_1_passed": True,
            "symbol_snapshots": {
                "BTCUSDT": {"feature_summary": {"return_1m_window_percent": 0.4, "return_5m_window_percent": 0.2, "return_15m_window_percent": 3.0, "return_1h_window_percent": 3.2, "natr_5m_percent": 0.2, "natr_1h_percent": 1.1, "book_imbalance": 0.8, "taker_buy_ratio": 0.8, "spread_bps": 0.1}},
                "BNBUSDT": {"feature_summary": {"return_1m_window_percent": 0.1, "return_5m_window_percent": -1.0, "return_15m_window_percent": 1.2, "return_1h_window_percent": 2.6, "natr_5m_percent": 0.2, "natr_1h_percent": 1.0, "book_imbalance": 0.5, "taker_buy_ratio": 0.04, "spread_bps": 0.2}},
                "ETHUSDT": {"feature_summary": {"return_1m_window_percent": 0.6, "return_5m_window_percent": -0.5, "return_15m_window_percent": 3.8, "return_1h_window_percent": 5.8, "natr_5m_percent": 0.25, "natr_1h_percent": 1.4, "book_imbalance": 0.6, "taker_buy_ratio": 0.59, "spread_bps": 0.1}},
                "SOLUSDT": {"feature_summary": {"return_1m_window_percent": 0.5, "return_5m_window_percent": -0.6, "return_15m_window_percent": 3.2, "return_1h_window_percent": 4.4, "natr_5m_percent": 0.3, "natr_1h_percent": 1.6, "book_imbalance": 0.5, "taker_buy_ratio": 0.62, "spread_bps": 1.5}},
            },
        }
        regime = {
            "r60_2_passed": True,
            "resolved_regime": "EXTREME_BULL",
            "regime_confidence": 1.0,
            "symbol_metrics": {
                "BTCUSDT": {"relative_strength_vs_btc_24h": 1.0},
                "BNBUSDT": {"relative_strength_vs_btc_24h": 0.75},
                "ETHUSDT": {"relative_strength_vs_btc_24h": 2.4},
                "SOLUSDT": {"relative_strength_vs_btc_24h": 1.1},
            }
        }
        out = mod.score_edge({"edge_id":"Edge #1","edge_name":"x","edge_type":"TREND_BULL_LONG","symbol":"BTCUSDT","direction":"LONG"}, market, regime)
        if out["signal_score"] <= 0:
            failures.append("BTC_SIGNAL_SCORE_NOT_POSITIVE")
        if out["paper_position_created"] is not False:
            failures.append("SIGNAL_CREATED_POSITION_FORBIDDEN")
        sol = mod.score_edge({"edge_id":"Edge #3","edge_name":"x","edge_type":"VOLATILITY_PULLBACK","symbol":"SOLUSDT","direction":"LONG"}, market, regime)
        if "PULLBACK_RECOVERY_STRUCTURE_PRESENT" not in sol["signal_reason_codes"]:
            failures.append("SOL_PULLBACK_STRUCTURE_REASON_MISSING")
        eth = mod.score_edge({"edge_id":"Edge #2","edge_name":"x","edge_type":"FUNDING_SHORT","symbol":"ETHUSDT","direction":"SHORT"}, market, regime)
        if "FUNDING_SHORT_BLOCKED_IN_BULL_REGIME" not in eth["signal_blocker_codes"]:
            failures.append("ETH_SHORT_BULL_BLOCKER_MISSING")

finding_count = 48
print("r60_3_signal_generator_v2_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.3-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
