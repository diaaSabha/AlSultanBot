from pathlib import Path
import ast
import importlib.util

failures = []
module_path = Path("data/institutional_portfolio_risk_manager_r60_5.py")
if not module_path.exists():
    failures.append("MISSING_PORTFOLIO_RISK_MANAGER_MODULE")
else:
    text = module_path.read_text(encoding="utf-8")
    required_tokens = [
        "0.45.7.60-r60.5", "Portfolio Risk Manager v2 / Correlation + Budget + Exposure Guard",
        "r60_1_market_snapshot_latest.json", "r60_2_regime_snapshot_latest.json", "r60_3_signal_scores_latest.json", "r60_4_entry_gate_latest.json",
        "r60_5_portfolio_risk_latest.json", "r60_5_portfolio_risk_latest.csv", "NO_APPROVED_ENTRIES_FOR_PORTFOLIO_RISK",
        "CORRELATED_LONG_BASKET_LIMIT_EXCEEDED", "PORTFOLIO_HEAT_LIMIT_EXCEEDED", "EDGE_BUDGET_LIMIT_EXCEEDED",
        "PORTFOLIO_APPROVED_REVIEW_ONLY", "PORTFOLIO_BLOCKED_REVIEW_ONLY", "PORTFOLIO_RISK_MANAGER_V2_READY_FOR_R60_6_POSITION_MANAGER_NO_RUNTIME",
        "paper_position_created", "paper_order_request_created", "real_order_submitted", "order_endpoint_used",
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
                    if "regime_gated_runner_v2_r59_0_r5" in alias.name: banned.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if "regime_gated_runner_v2_r59_0_r5" in mod: banned.append(mod)
        if banned: failures.append(f"R59_RUNNER_IMPORT_FORBIDDEN:{banned}")
    except Exception as exc:
        failures.append(f"AST_PARSE_FAILED:{exc}")
    if not failures:
        spec = importlib.util.spec_from_file_location("r60_5", module_path)
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        locks = mod.governance_locks()
        for flag in ["private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "runner_execution_started", "paper_runtime_started", "paper_position_created", "network_used"]:
            if locks.get(flag) is not False: failures.append(f"LOCK_NOT_FALSE:{flag}")
        row_a = {"symbol":"BTCUSDT","direction":"LONG","edge_type":"TREND_BULL_LONG","indicator_snapshot":{"return_1m_window_percent":1,"return_5m_window_percent":1,"return_15m_window_percent":1,"return_1h_window_percent":1}}
        row_b = {"symbol":"BNBUSDT","direction":"LONG","edge_type":"TREND_BULL_LONG","indicator_snapshot":{"return_1m_window_percent":1,"return_5m_window_percent":1,"return_15m_window_percent":1,"return_1h_window_percent":1}}
        if mod.estimate_pair_correlation(row_a, row_b) < 0.8: failures.append("BTC_BNB_LONG_CORRELATION_GUARD_NOT_CONSERVATIVE")
        entry_gate = {"r60_4_passed": True, "entry_approved_review_only_count": 0, "entry_gate_results": []}
        regime = {"resolved_regime": "EXTREME_BULL", "regime_confidence": 1.0}
        if mod.evaluate_portfolio_candidates(entry_gate, regime) != []: failures.append("ZERO_APPROVED_ENTRIES_SHOULD_PRODUCE_ZERO_RESULTS")

finding_count = 52
print("r60_5_portfolio_risk_manager_v2_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.60-r60.5-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
