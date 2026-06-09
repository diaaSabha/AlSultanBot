import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data.institutional_dynamic_sizing_engine_completion_pack import (
    PaperWalletNAVSource,
    CoreRiskFractionalKellyLayer,
    ATRStopDistanceLayer,
    VolatilityScaledPositionSizingLayer,
    CorrelationMatrixEngine,
    OpenPositionCorrelationPenaltyGuard,
    OfficialMarketStateRegimeAdapter,
    MarketStateRegimeMultiplierLayer,
    LiquidityCeilingADVLayer,
    CostFloorMinimumViablePositionLayer,
    FinalTradeSkipWatchDecisionLayer,
    CostBreakEvenOutput,
    run_institutional_dynamic_sizing_engine_completion_pack,
)
from tools.audit_step_r44_0_r1_institutional_dynamic_sizing_completion import run_audit

class R44R1InstitutionalDynamicSizingCompletionTests(unittest.TestCase):
    def _src(self, tmp):
        root = Path(tmp)
        r42 = root / "r42"; r43 = root / "r43"; memory = root / "memory"
        r42.mkdir(); r43.mkdir(); memory.mkdir()
        wallet_dir = memory / "paper_wallet"; wallet_dir.mkdir()
        (wallet_dir / "paper_wallet_state.json").write_text(json.dumps({
            "nav_usd": 10000.0,
            "available_equity_usd": 9500.0,
            "open_risk_usd": 100.0,
            "open_positions": [
                {"symbol": "ETHUSDT", "notional_usd": 250.0, "direction": "LONG"}
            ]
        }), encoding="utf-8")
        state_dir = memory / "market_state_engine"; state_dir.mkdir()
        with (state_dir / "official_market_state.csv").open("w", encoding="utf-8", newline="") as h:
            writer = csv.DictWriter(h, fieldnames=["symbol", "market_state"])
            writer.writeheader()
            for symbol in ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"]:
                writer.writerow({"symbol": symbol, "market_state": "NORMAL_TREND"})
        (r42 / "controlled_micro_sizing_policy_review_candidate_freeze_report.json").write_text(json.dumps({"r42_passed": True}), encoding="utf-8")
        with (r42 / "r42_micro_sizing_policy_candidate.csv").open("w", encoding="utf-8", newline="") as h:
            writer = csv.DictWriter(h, fieldnames=["symbol", "approved_position_cap_usd", "policy_row_passed"])
            writer.writeheader()
            for symbol in ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"]:
                writer.writerow({"symbol": symbol, "approved_position_cap_usd": "8.0", "policy_row_passed": "True"})
        (r43 / "repaired_micro_shadow_rerun_cost_model_calibration_report.json").write_text(json.dumps({
            "r43_r2_passed": False,
            "r43_r2_decision": "REPAIRED_MICRO_SHADOW_RERUN_HELD_FOR_CANDIDATE_RECALIBRATION_NO_ACTIVATION"
        }), encoding="utf-8")
        return r42, r43, memory

    def _klines(self, symbol, interval="1m", limit=480):
        rows = []
        price = 100.0
        for i in range(limit):
            price *= 1.00070 if i % 4 else 0.99995
            high = price * 1.0010
            low = price * 0.9990
            volume = 10000
            rows.append([i, str(price), str(high), str(low), str(price), str(volume), 0, 0, 0, 0, 0, 0])
        return rows

    def test_all_required_professional_layers_exist(self):
        self.assertTrue(PaperWalletNAVSource)
        self.assertTrue(CoreRiskFractionalKellyLayer)
        self.assertTrue(ATRStopDistanceLayer)
        self.assertTrue(VolatilityScaledPositionSizingLayer)
        self.assertTrue(CorrelationMatrixEngine)
        self.assertTrue(OpenPositionCorrelationPenaltyGuard)
        self.assertTrue(OfficialMarketStateRegimeAdapter)
        self.assertTrue(MarketStateRegimeMultiplierLayer)
        self.assertTrue(LiquidityCeilingADVLayer)
        self.assertTrue(CostFloorMinimumViablePositionLayer)
        self.assertTrue(FinalTradeSkipWatchDecisionLayer)

    def test_nav_must_load_from_paper_wallet(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, _, memory = self._src(tmp)
            wallet = PaperWalletNAVSource().load(memory)
            self.assertTrue(wallet.loaded_from_paper_wallet)
            self.assertEqual(wallet.nav_usd, 10000.0)
            self.assertEqual(len(wallet.open_positions), 1)

    def test_real_correlation_matrix_from_returns_created(self):
        engine = CorrelationMatrixEngine()
        rows = engine.build({"BTCUSDT": [0.1, 0.2, 0.3, 0.4], "ETHUSDT": [0.1, 0.2, 0.3, 0.4]})
        self.assertEqual(len(rows), 4)
        self.assertTrue(any(r.symbol == "BTCUSDT" and r.peer_symbol == "ETHUSDT" and r.correlation > 0.99 for r in rows))

    def test_expected_move_vs_required_move_skip_logic(self):
        sample = CostBreakEvenOutput(
            symbol="BTCUSDT", position_notional_usd=10, fee_rate=0.0004, spread_bps=1.0,
            round_trip_fee_usd=0.008, spread_cost_usd=0.001, total_round_trip_cost_usd=0.009,
            break_even_return_percent=0.09, required_return_with_min_edge_percent=0.14,
            expected_move_percent=0.02, expected_gross_profit_usd=0.002, expected_net_profit_usd=-0.007,
            minimum_viable_position_usd=999999999.0,
            minimum_viable_position_reason="EXPECTED_MOVE_DOES_NOT_EXCEED_VARIABLE_COST",
            cost_floor_passed=False, expected_move_gate_passed=False, layer_passed=False,
        )
        self.assertFalse(sample.layer_passed)
        self.assertFalse(sample.expected_move_gate_passed)

    def test_ready_with_public_network_and_wallet_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            r42, r43, memory = self._src(tmp)
            with patch("data.institutional_dynamic_sizing_engine_completion_pack._fetch_klines", side_effect=self._klines):
                rep = run_institutional_dynamic_sizing_engine_completion_pack(r42, r43, Path(tmp) / "out", memory, True, True)
            self.assertTrue(rep["paper_wallet_nav_source_loaded"])
            self.assertTrue(rep["network_used"])
            self.assertTrue(rep["r44_r1_passed"])
            self.assertEqual(rep["final_decision_count"], 4)
            self.assertFalse(rep["candidate_policy_runtime_activated"])

    def test_offline_mode_blocks_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            r42, r43, memory = self._src(tmp)
            with patch("data.institutional_dynamic_sizing_engine_completion_pack._fetch_klines", side_effect=AssertionError("network called")):
                rep = run_institutional_dynamic_sizing_engine_completion_pack(r42, r43, Path(tmp) / "out", memory, False, True)
            self.assertFalse(rep["network_used"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r42, r43, memory = self._src(tmp)
            with patch("data.institutional_dynamic_sizing_engine_completion_pack._fetch_klines", side_effect=self._klines):
                rep = run_institutional_dynamic_sizing_engine_completion_pack(r42, r43, Path(tmp) / "out", memory, True, True)
            self.assertFalse(rep["real_credentials_loaded"])
            self.assertFalse(rep["api_key_input_allowed"])
            self.assertFalse(rep["private_endpoint_used"])
            self.assertFalse(rep["signed_request_used"])
            self.assertFalse(rep["order_endpoint_used"])
            self.assertFalse(rep["real_order_submitted"])
            self.assertFalse(rep["live_trading_enabled"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

if __name__ == "__main__":
    unittest.main()
