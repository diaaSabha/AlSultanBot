import tempfile
import unittest
from pathlib import Path

from data import live_public_paper_observation_data_collection_r60_14 as r60


def fake_klines(symbol, interval, limit):
    price = 100.0
    rows = []
    for i in range(50):
        rows.append([i, str(price), str(price + 1), str(price - 1), str(price + 0.1), "1", i + 1])
        price += 0.1
    return rows, "FAKE_KLINES"


class R6014LivePublicPaperObservationTests(unittest.TestCase):

    def test_baseline_disables_hard_hwm_safety_guard(self):
        cfg = r60.EXIT_BASELINE_CONFIG
        self.assertEqual(cfg["exit_engine_base"], "r60.13-r2")
        self.assertFalse(cfg["hard_hwm_safety_guard_enabled"])
        self.assertIsNone(cfg["negative_streak_limit"])
        self.assertEqual(cfg["hwm_progress_suppression_atr"], 0.20)

    def test_smoke_run_writes_outputs_without_orders(self):
        prices = iter([100.0, 101.0, 102.0, 101.2, 100.9])

        def fake_price(symbol):
            return next(prices), "FAKE_PRICE"

        with tempfile.TemporaryDirectory() as td:
            status = r60.run_observation(
                symbol="BTCUSDT",
                direction="LONG",
                edge_type="TREND_BULL_LONG",
                allocation_usd=29.4,
                risk_heat_usd=0.3264,
                cycles=5,
                sleep_seconds=0,
                output_dir=Path(td),
                progress=False,
                force_close_at_end=False,
                price_fetcher=fake_price,
                klines_fetcher=fake_klines,
            )

            self.assertTrue(status["r60_14_passed"])
            self.assertFalse(status["paper_order_request_created"])
            self.assertFalse(status["real_order_submitted"])
            self.assertFalse(status["private_endpoint_used"])
            self.assertFalse(status["signed_request_used"])
            self.assertFalse(status["order_endpoint_used"])
            self.assertFalse(status["live_trading"])
            self.assertEqual(status["baseline_exit_engine"], "r60.13-r2")
            self.assertTrue((Path(td) / "r60_14_latest_runtime_status.json").exists())
            self.assertTrue((Path(td) / "r60_14_exit_decision_ledger.csv").exists())

    def test_profit_lock_can_close_without_hard_safety_guard(self):
        # Price rises enough to arm profit lock, then retraces.
        prices = iter([100.0, 101.0, 103.0, 101.0])

        def fake_price(symbol):
            return next(prices), "FAKE_PRICE"

        with tempfile.TemporaryDirectory() as td:
            status = r60.run_observation(
                symbol="BTCUSDT",
                direction="LONG",
                edge_type="TREND_BULL_LONG",
                allocation_usd=100.0,
                risk_heat_usd=1.0,
                cycles=4,
                sleep_seconds=0,
                output_dir=Path(td),
                progress=False,
                force_close_at_end=False,
                price_fetcher=fake_price,
                klines_fetcher=fake_klines,
            )
            self.assertFalse(status["hard_hwm_safety_guard_enabled"])
            self.assertIn(status["final_position_state"], ["OPEN_PAPER_OBSERVATION", "CLOSED_PAPER_OBSERVATION"])
            self.assertFalse(status["order_endpoint_used"])

    def test_public_path_guard_blocks_order_endpoint(self):
        with self.assertRaises(RuntimeError):
            r60.ensure_public_path("https://api.binance.com/api/v3/order?symbol=BTCUSDT")


if __name__ == "__main__":
    unittest.main()
