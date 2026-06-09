
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.institutional_market_data_engine_r60_1 import (
    average_true_range,
    book_features,
    build_market_snapshot,
    kline_features,
    parse_klines,
    percent_return,
    realized_volatility_percent,
    run_market_data_engine,
    ticker_features,
    trade_features,
)

class MarketDataEngineV2R601Tests(unittest.TestCase):
    def test_kline_features(self):
        raw = [
            [1, "10", "11", "9", "10", "1", 1000, "10", 1, "0.5", "5"],
            [2, "10", "12", "10", "11", "1", 2000, "11", 1, "0.5", "5.5"],
            [3, "11", "13", "11", "12", "1", 3000, "12", 1, "0.5", "6"],
        ]
        feat = kline_features(raw)
        self.assertTrue(feat["valid"])
        self.assertEqual(feat["candle_count"], 3)
        self.assertGreater(feat["atr"], 0)
        self.assertGreater(feat["natr_percent"], 0)
        self.assertGreater(feat["return_percent"], 0)

    def test_book_features(self):
        feat = book_features(
            {"bidPrice": "99", "askPrice": "101", "bidQty": "2", "askQty": "3"},
            {"bids": [["99", "2"], ["98", "2"]], "asks": [["101", "3"], ["102", "3"]]},
        )
        self.assertGreater(feat["spread_bps"], 0)
        self.assertGreaterEqual(feat["book_imbalance"], 0)
        self.assertLessEqual(feat["book_imbalance"], 1)
        self.assertGreater(feat["bid_depth_usd_top5"], 0)
        self.assertGreater(feat["ask_depth_usd_top5"], 0)

    def test_trade_features(self):
        feat = trade_features([
            {"qty": "2", "price": "100", "isBuyerMaker": False},
            {"qty": "1", "price": "100", "isBuyerMaker": True},
        ])
        self.assertAlmostEqual(feat["taker_buy_ratio"], 2 / 3)
        self.assertGreater(feat["taker_buy_quote_volume"], feat["taker_sell_quote_volume"])

    def test_ticker_features(self):
        feat = ticker_features({"lastPrice": "100", "priceChangePercent": "1.2", "highPrice": "105", "lowPrice": "95", "quoteVolume": "123456", "count": "77"})
        self.assertEqual(feat["last_price"], 100)
        self.assertEqual(feat["price_change_percent_24h"], 1.2)
        self.assertEqual(feat["trade_count_24h"], 77)

    def test_no_network_mode_blocks_pass(self):
        snap = build_market_snapshot(symbols=["BTCUSDT"], allow_public_network=False)
        self.assertFalse(snap["r60_1_passed"])
        self.assertIn("PUBLIC_NETWORK_NOT_ALLOWED_FOR_MARKET_SNAPSHOT", snap["blocker_summary"])
        self.assertFalse(snap["runner_execution_started"])
        self.assertFalse(snap["paper_position_created"])
        self.assertFalse(snap["real_order_submitted"])

    def test_run_market_engine_writes_artifacts_with_mocked_snapshot(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            fake_snapshot = {
                "step_name": "x",
                "version": "test",
                "timestamp_utc": "now",
                "symbol_snapshots": {
                    "BTCUSDT": {
                        "snapshot_status": "OK",
                        "timeframes": {"1m": {"valid": True, "candle_count": 1}},
                        "feature_summary": {
                            "last_price": 100,
                            "route_success_count": 1,
                            "route_failure_count": 0,
                        },
                    }
                },
                "r60_1_passed": True,
                "blocker_summary": [],
            }
            with mock.patch("data.institutional_market_data_engine_r60_1.R60_ROOT", tmp), \
                 mock.patch("data.institutional_market_data_engine_r60_1.SNAPSHOT_LATEST_PATH", tmp / "r60_1_market_snapshot_latest.json"), \
                 mock.patch("data.institutional_market_data_engine_r60_1.SYMBOL_FEATURES_CSV_PATH", tmp / "r60_1_symbol_features_latest.csv"), \
                 mock.patch("data.institutional_market_data_engine_r60_1.FETCH_AUDIT_CSV_PATH", tmp / "r60_1_market_snapshot_audit.csv"), \
                 mock.patch("data.institutional_market_data_engine_r60_1.SOURCE_OF_TRUTH_PATH", tmp / "r60_1_source_of_truth.json"), \
                 mock.patch("data.institutional_market_data_engine_r60_1.build_market_snapshot", return_value=fake_snapshot):
                out = run_market_data_engine(allow_public_network=True, overwrite=True, progress=False, symbols=["BTCUSDT"])
                self.assertTrue(out["r60_1_passed"])
                self.assertTrue((tmp / "r60_1_market_snapshot_latest.json").exists())
                self.assertTrue((tmp / "r60_1_symbol_features_latest.csv").exists())
                self.assertTrue((tmp / "r60_1_market_snapshot_audit.csv").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
