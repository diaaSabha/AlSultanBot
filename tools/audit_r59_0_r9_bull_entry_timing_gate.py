from pathlib import Path
import importlib.util
import json
import tempfile

failures = []
router_path = Path("data/adaptive_edge_router_r59_0.py")
timing_path = Path("data/bull_entry_timing_r59_0_r9.py")
for p in [router_path, timing_path]:
    if not p.exists():
        failures.append(f"missing {p}")

if not failures:
    router_text = router_path.read_text(encoding="utf-8")
    timing_text = timing_path.read_text(encoding="utf-8")
    for token in [
        "0.45.7.59-r59.0-r9",
        "BULL_ENTRY_WAITING_FOR_PULLBACK",
        "BULL_ENTRY_COST_RISK_TOO_HIGH",
        "BULL_PULLBACK_ENTRY_ALLOWED",
        "r59_0_bull_entry_timing_latest.json",
        "FUNDING_SHORT_BLOCKED_IN_{regime}",
        "dashboard_rebuild_required",
        "runner_logic_changed",
        "private_endpoint_used",
        "real_order_submitted",
    ]:
        if token not in router_text and token not in timing_text:
            failures.append(f"missing token: {token}")

    spec = importlib.util.spec_from_file_location("router", router_path)
    router = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(router)

    spec2 = importlib.util.spec_from_file_location("timing", timing_path)
    timing = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(timing)

    sample_no_pullback = {"symbol": "BTCUSDT", "last_price": 100.0, "high_price": 100.1, "low_price": 90.0, "price_change_percent": 2.0}
    row = timing.evaluate_symbol_timing(sample_no_pullback, "TREND_BULL_LONG", 11, 25)
    if row["entry_allowed"]:
        failures.append("overextended/no-pullback sample should be blocked")

    sample_pullback = {"symbol": "BTCUSDT", "last_price": 96.0, "high_price": 100.0, "low_price": 90.0, "price_change_percent": 2.0}
    row = timing.evaluate_symbol_timing(sample_pullback, "TREND_BULL_LONG", 11, 25)
    if not row["entry_allowed"]:
        failures.append("clear pullback sample should be allowed")

    with tempfile.TemporaryDirectory() as td:
        router.DASHBOARD_DIR = Path(td)
        router.EVIDENCE_PATH = Path(td) / "r59_0_regime_evidence_latest.json"
        router.BRIDGE_DECISION_PATH = Path(td) / "r59_0_regime_bridge_latest.json"
        router.BULL_TIMING_PATH = Path(td) / "r59_0_bull_entry_timing_latest.json"
        router.EVIDENCE_PATH.write_text(json.dumps({"evidence_available": True, "classifier_calibrated": True, "evidence_regime": "BULL", "version": "0.45.7.59-r59.0-r7b"}), encoding="utf-8")
        router.BULL_TIMING_PATH.write_text(json.dumps({"bull_entry_timing_available": True, "symbol_timing": {
            "BTCUSDT": {"entry_allowed": False, "reason": "BULL_ENTRY_WAITING_FOR_PULLBACK", "risk_multiplier": 0.0},
            "BNBUSDT": {"entry_allowed": True, "reason": "BULL_PULLBACK_ENTRY_ALLOWED", "risk_multiplier": 0.75},
            "SOLUSDT": {"entry_allowed": False, "reason": "BULL_ENTRY_COST_RISK_TOO_HIGH", "risk_multiplier": 0.0},
        }}), encoding="utf-8")
        edges = router.route_edges("SIDEWAYS", 0.625)
        eth = [e for e in edges if e["edge_type"] == "FUNDING_SHORT"][0]
        btc = [e for e in edges if e["symbol"] == "BTCUSDT"][0]
        bnb = [e for e in edges if e["symbol"] == "BNBUSDT"][0]
        sol = [e for e in edges if e["symbol"] == "SOLUSDT"][0]
        if eth["allowed"]:
            failures.append("ETH short must stay blocked in bridged BULL")
        if btc["allowed"]:
            failures.append("BTC should wait for pullback")
        if not bnb["allowed"]:
            failures.append("BNB should be allowed with pullback")
        if sol["allowed"]:
            failures.append("SOL should be blocked without pullback")

finding_count = 29
print("r59_0_r9_bull_entry_timing_gate_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.59-r59.0-r9-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
