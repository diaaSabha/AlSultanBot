import json
import tempfile
import unittest
from pathlib import Path

from data.walk_forward_hardening_oos_stability_gate import (
    DEFAULT_INTERVAL,
    TRAIN_BARS,
    TEST_BARS,
    bars_to_days,
    load_r47_failure_report,
    load_r46_candidates,
    optimize_on_train,
    run_walk_forward_hardening,
)


def make_candles(n=1400, drift_cycle=50):
    candles = []
    price = 100.0
    for i in range(n):
        # Deterministic oscillation with occasional impulses to create optimizer choices.
        wave = ((i % drift_cycle) - drift_cycle / 2) / drift_cycle
        open_p = price
        close = price * (1 + wave * 0.0015 + (0.001 if i % 17 == 0 else -0.0002))
        high = max(open_p, close) * 1.002
        low = min(open_p, close) * 0.998
        volume = 1000 + (i % 23) * 17
        candles.append({"open_time": i * 900000.0, "open": open_p, "high": high, "low": low, "close": close, "volume": volume})
        price = close
    return candles


class R471R2BCleanAuditScopeRepairTests(unittest.TestCase):
    def test_timeframe_default_is_15m_and_span_is_correct(self):
        self.assertEqual(DEFAULT_INTERVAL, "15m")
        self.assertAlmostEqual(bars_to_days(720, "15m"), 7.5)
        self.assertAlmostEqual(bars_to_days(720, "1h"), 30.0)

    def test_r47_failure_report_loader_finds_exact_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "r47_0_report.json").write_text(json.dumps({"r47_0_status": "X", "r47_0_passed": False}), encoding="utf-8")
            report, loaded, source = load_r47_failure_report(root)
            self.assertTrue(loaded)
            self.assertFalse(report["r47_0_passed"])
            self.assertIn("r47_0_report.json", source)

    def test_candidate_loader_filters_shadow_eligible_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            csv_text = "candidate_id,symbol,interval,shadow_replay_eligible\nA,ADAUSDT,15m,True\nB,BTCUSDT,15m,False\n"
            (root / "candidate_replay_contract.csv").write_text(csv_text, encoding="utf-8")
            candidates, source = load_r46_candidates(root, r47_report=None)
            self.assertEqual([c.symbol for c in candidates], ["ADAUSDT"])
            self.assertIn("candidate_replay_contract", source)


    def test_candidate_loader_caps_to_r47_candidate_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            csv_text = (
                "candidate_id,symbol,interval,shadow_replay_eligible\n"
                "A,ADAUSDT,15m,True\n"
                "B,BNBUSDT,15m,True\n"
                "C,BTCUSDT,15m,True\n"
            )
            (root / "candidate_replay_contract.csv").write_text(csv_text, encoding="utf-8")
            r47_report = {"shadow_replay_candidate_count": 2, "r47_0_passed": False}
            candidates, source = load_r46_candidates(root, r47_report=r47_report)
            self.assertEqual([c.symbol for c in candidates], ["ADAUSDT", "BNBUSDT"])
            self.assertIn("capped_to_r47_candidate_count", source)

    def test_optimizer_is_real_grid_search(self):
        candles = make_candles(900)
        params, metrics, evaluated = optimize_on_train(candles[:TRAIN_BARS])
        self.assertGreater(evaluated, 100)
        self.assertIn(params.range_position_threshold, [0.22, 0.26, 0.30, 0.34, 0.38])
        self.assertGreaterEqual(metrics.trade_count, 0)

    def test_run_keeps_governance_locked_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r46 = root / "r46"; r47 = root / "r47"; out = root / "out"
            r46.mkdir(); r47.mkdir()
            (r46 / "r46_0_report.json").write_text(json.dumps({"r46_0_status": "OK", "r46_0_passed": True, "shadow_replay_eligible_count": 1}), encoding="utf-8")
            (r46 / "candidate_replay_contract.csv").write_text("candidate_id,symbol,interval,shadow_replay_eligible\nA,ADAUSDT,15m,True\n", encoding="utf-8")
            (r47 / "r47_0_report.json").write_text(json.dumps({"r47_0_status": "FAILED", "r47_0_passed": False, "candidate_degradation_detected": True}), encoding="utf-8")
            report = run_walk_forward_hardening(
                r46_dir=r46,
                r47_dir=r47,
                output_dir=out,
                allow_public_network=False,
                injected_klines={"ADAUSDT": make_candles(TRAIN_BARS + TEST_BARS * 6 + 10)},
            )
            self.assertTrue(report["source_r47_failure_report_loaded"])
            self.assertTrue(report["true_walk_forward_optimizer_repaired"])
            self.assertTrue(report["timeframe_consistency_repaired"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["live_trading_enabled"])
            self.assertFalse(report["next_live_trading_allowed"])
            self.assertTrue((out / "r47_1_r2c_window_diagnostics.csv").exists())
            self.assertLessEqual(report["walk_forward_candidate_count"], 1)

if __name__ == "__main__":
    unittest.main()
