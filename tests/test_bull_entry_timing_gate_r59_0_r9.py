import json
import tempfile
import unittest
from pathlib import Path

from data.bull_entry_timing_r59_0_r9 import evaluate_symbol_timing, build_timing
import data.adaptive_edge_router_r59_0 as router


class BullEntryTimingGateR590R9Tests(unittest.TestCase):
    def test_timing_blocks_overextended_without_pullback(self):
        row = evaluate_symbol_timing({"symbol": "BTCUSDT", "last_price": 100.0, "high_price": 100.1, "low_price": 90.0, "price_change_percent": 2.0}, "TREND_BULL_LONG", 11, 25)
        self.assertFalse(row["entry_allowed"])
        self.assertIn("BULL_ENTRY_WAITING_FOR_PULLBACK", row["reason"])

    def test_timing_allows_clear_pullback(self):
        row = evaluate_symbol_timing({"symbol": "BTCUSDT", "last_price": 96.0, "high_price": 100.0, "low_price": 90.0, "price_change_percent": 2.0}, "TREND_BULL_LONG", 11, 25)
        self.assertTrue(row["entry_allowed"])
        self.assertIn("BULL_PULLBACK_ENTRY_ALLOWED", row["reason"])

    def test_router_uses_pullback_gate_in_bull(self):
        with tempfile.TemporaryDirectory() as td:
            router.DASHBOARD_DIR = Path(td)
            router.EVIDENCE_PATH = Path(td) / "r59_0_regime_evidence_latest.json"
            router.BRIDGE_DECISION_PATH = Path(td) / "r59_0_regime_bridge_latest.json"
            router.BULL_TIMING_PATH = Path(td) / "r59_0_bull_entry_timing_latest.json"
            router.EVIDENCE_PATH.write_text(json.dumps({"evidence_available": True, "classifier_calibrated": True, "evidence_regime": "BULL", "version": "0.45.7.59-r59.0-r7b"}), encoding="utf-8")
            router.BULL_TIMING_PATH.write_text(json.dumps({"bull_entry_timing_available": True, "symbol_timing": {
                "BTCUSDT": {"entry_allowed": False, "reason": "BULL_ENTRY_WAITING_FOR_PULLBACK", "risk_multiplier": 0.0},
                "BNBUSDT": {"entry_allowed": True, "reason": "BULL_PULLBACK_ENTRY_ALLOWED", "risk_multiplier": 0.75},
                "SOLUSDT": {"entry_allowed": True, "reason": "BULL_PULLBACK_ENTRY_ALLOWED", "risk_multiplier": 0.75},
            }}), encoding="utf-8")
            edges = router.route_edges("SIDEWAYS", 0.625)
            eth = [e for e in edges if e["edge_type"] == "FUNDING_SHORT"][0]
            btc = [e for e in edges if e["symbol"] == "BTCUSDT"][0]
            bnb = [e for e in edges if e["symbol"] == "BNBUSDT"][0]
            sol = [e for e in edges if e["symbol"] == "SOLUSDT"][0]
            self.assertFalse(eth["allowed"])
            self.assertFalse(btc["allowed"])
            self.assertTrue(bnb["allowed"])
            self.assertTrue(sol["allowed"])
            self.assertTrue(all(e["regime_bridge_used"] for e in edges))

    def test_contract_safety(self):
        c = router.r9_contract()
        self.assertTrue(c["dashboard_compatible"])
        self.assertFalse(c["dashboard_rebuild_required"])
        self.assertFalse(c["runner_logic_changed"])
        self.assertFalse(c["private_endpoint_used"])
        self.assertFalse(c["signed_request_used"])
        self.assertFalse(c["order_endpoint_used"])
        self.assertFalse(c["real_order_submitted"])
        self.assertFalse(c["live_trading"])
        out = build_timing(False)
        self.assertTrue(out["dashboard_compatible"])
        self.assertFalse(out["runner_logic_changed"])


if __name__ == "__main__":
    unittest.main()
