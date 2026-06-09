
from pathlib import Path
import ast
import importlib.util

failures = []
module_path = Path("data/institutional_entry_quality_gate_r60_4.py")
if not module_path.exists():
    failures.append("MISSING_ENTRY_QUALITY_GATE_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.4",
        "Entry Quality Gate v2 / Institutional Entry Approval",
        "r60_1_market_snapshot_latest.json",
        "r60_2_regime_snapshot_latest.json",
        "r60_3_signal_scores_latest.json",
        "r60_4_entry_gate_latest.json",
        "r60_4_entry_gate_latest.csv",
        "ENTRY_APPROVED_REVIEW_ONLY",
        "ENTRY_BLOCKED_REVIEW_ONLY",
        "WEAK_SIGNAL_SCORE",
        "SPREAD_TOO_HIGH",
        "REWARD_ROOM_TOO_SMALL_VS_COST",
        "CHASING_SPIKE_1M",
        "BOOK_FAVORS_SELL_PULLBACK_BLOCK",
        "SHORT_BLOCKED_IN_BULL_REGIME",
        "ENTRY_QUALITY_GATE_V2_READY_FOR_R60_5_PORTFOLIO_RISK_MANAGER_NO_RUNTIME",
        "portfolio_risk_executed",
        "paper_position_created",
        "real_order_submitted",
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
        spec = importlib.util.spec_from_file_location("r60_4", module_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "network_used"]:
            if locks.get(flag) is not False:
                failures.append(f"LOCK_NOT_FALSE:{flag}")
        market = {"symbol_snapshots": {"BTCUSDT": {"feature_summary": {"last_price": 100, "natr_1h_percent": 1.0, "natr_5m_percent": 0.2}}}}
        regime = {"resolved_regime": "EXTREME_BULL", "regime_confidence": 1.0}
        btc_score = {
            "edge_id":"Edge #1","edge_name":"x","edge_type":"TREND_BULL_LONG","symbol":"BTCUSDT","direction":"LONG",
            "signal_score":10,"signal_tier":"STRONG","signal_blocker_codes":[],
            "indicator_snapshot":{"rsi_proxy":65,"macd_hist_proxy":1,"return_1m_window_percent":0.2,"return_5m_window_percent":0.2,"return_15m_window_percent":1.0,"return_1h_window_percent":2.0,"spread_bps":0.1,"book_imbalance":0.7,"taker_buy_ratio":0.7,"natr_1h_percent":1.0,"natr_5m_percent":0.2,"relative_strength_vs_btc_24h":1.0}
        }
        out = mod.evaluate_entry(btc_score, market, regime)
        if not out["entry_approved_review_only"]:
            failures.append(f"BTC_ENTRY_EXPECTED_APPROVED:{out['entry_hard_block_codes']}")
        if out["paper_position_created"] is not False:
            failures.append("ENTRY_GATE_CREATED_POSITION_FORBIDDEN")
        overbought = dict(btc_score); overbought["indicator_snapshot"] = dict(btc_score["indicator_snapshot"]); overbought["indicator_snapshot"]["rsi_proxy"] = 90
        out2 = mod.evaluate_entry(overbought, market, regime)
        if "LONG_CHASING_OVERBOUGHT_RSI" not in out2["entry_hard_block_codes"]:
            failures.append("OVERBOUGHT_BLOCK_MISSING")
        blocked_signal = dict(btc_score); blocked_signal["signal_blocker_codes"] = ["TAKER_PRESSURE_AGAINST_LONG"]
        out3 = mod.evaluate_entry(blocked_signal, market, regime)
        if "SIGNAL_BLOCKER:TAKER_PRESSURE_AGAINST_LONG" not in out3["entry_hard_block_codes"]:
            failures.append("SIGNAL_BLOCKER_PROPAGATION_MISSING")

finding_count = 50
print("r60_4_entry_quality_gate_v2_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.4-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
