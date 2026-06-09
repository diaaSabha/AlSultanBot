
from pathlib import Path
import ast
import importlib.util

failures = []
module_path = Path("data/institutional_regime_classifier_r60_2.py")
if not module_path.exists():
    failures.append("MISSING_REGIME_CLASSIFIER_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.2",
        "Multi-Timeframe Regime Classifier v2",
        "r60_1_market_snapshot_latest.json",
        "r60_2_regime_snapshot_latest.json",
        "r60_2_regime_history.csv",
        "r60_2_symbol_regime_metrics_latest.csv",
        "EXTREME_BULL",
        "BULL",
        "SIDEWAYS",
        "HIGH_VOLATILITY",
        "BEAR",
        "EXTREME_BEAR",
        "BTC_MTF_BULL_ALIGNMENT",
        "BTC_MTF_BEAR_ALIGNMENT",
        "book_imbalance",
        "taker_buy_ratio",
        "natr_1h_percent",
        "dashboard_compatible",
        "runner_execution_started",
        "paper_position_created",
        "real_order_submitted",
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
        spec = importlib.util.spec_from_file_location("r60_2", module_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "network_used"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")

        sample = {
            "r60_1_passed": True,
            "symbol_snapshots": {
                "BTCUSDT": {"feature_summary": {"price_change_percent_24h": 2.0, "return_1m_window_percent": 0.1, "return_5m_window_percent": 0.2, "return_15m_window_percent": 1.0, "return_1h_window_percent": 2.0, "natr_1h_percent": 1.1, "book_imbalance": 0.7, "taker_buy_ratio": 0.7, "spread_bps": 0.1, "valid_timeframe_count": 6}},
                "BNBUSDT": {"feature_summary": {"price_change_percent_24h": 1.5}},
                "ETHUSDT": {"feature_summary": {"price_change_percent_24h": 2.2}},
                "SOLUSDT": {"feature_summary": {"price_change_percent_24h": 1.8}},
            },
        }
        out = mod.classify_regime_from_snapshot(sample)
        if out["resolved_regime"] not in {"BULL", "EXTREME_BULL"}:
            failures.append(f"BULL_SAMPLE_CLASSIFIED_AS:{out['resolved_regime']}")
        if out["regime_confidence"] <= 0:
            failures.append("CONFIDENCE_NOT_POSITIVE")

        bear = {
            "r60_1_passed": True,
            "symbol_snapshots": {
                "BTCUSDT": {"feature_summary": {"price_change_percent_24h": -3.0, "return_1m_window_percent": -0.1, "return_5m_window_percent": -0.2, "return_15m_window_percent": -1.0, "return_1h_window_percent": -2.0, "natr_1h_percent": 1.1, "book_imbalance": 0.3, "taker_buy_ratio": 0.3, "spread_bps": 0.1, "valid_timeframe_count": 6}},
                "BNBUSDT": {"feature_summary": {"price_change_percent_24h": -1.5}},
                "ETHUSDT": {"feature_summary": {"price_change_percent_24h": -2.2}},
                "SOLUSDT": {"feature_summary": {"price_change_percent_24h": -1.8}},
            },
        }
        bout = mod.classify_regime_from_snapshot(bear)
        if bout["resolved_regime"] not in {"BEAR", "EXTREME_BEAR"}:
            failures.append(f"BEAR_SAMPLE_CLASSIFIED_AS:{bout['resolved_regime']}")

finding_count = 46
print("r60_2_multi_timeframe_regime_classifier_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.2-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
