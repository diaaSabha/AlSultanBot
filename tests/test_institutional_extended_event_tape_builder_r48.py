from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from research.institutional_event_time_bars import Trade, load_trades_from_csv, write_trades_to_csv
from research.institutional_extended_event_tape_builder import (
    ExtendedTapeConfig,
    DEFAULT_OUTPUT_DIR,
    fetch_paginated_agg_trades_for_symbol,
    run_extended_event_tape_builder,
)


def make_trades(symbols=("BTCUSDT", "ETHUSDT"), count=700):
    rows = []
    base_time = 1_700_000_000_000
    for s_idx, symbol in enumerate(symbols):
        base_price = 65000.0 if symbol == "BTCUSDT" else 3500.0
        for i in range(count):
            price = base_price + (i % 11 - 5) * 0.7 + (i * 0.01)
            qty = 0.01 + ((i % 9) + 1) * 0.002
            rows.append(Trade(symbol, i + 1, base_time + s_idx * 100_000_000 + i * 50, price, qty, bool(i % 2)))
    return rows


class ExtendedEventTapeBuilderTests(unittest.TestCase):
    def test_extended_builder_ready_with_sufficient_local_trade_tape(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = ExtendedTapeConfig(
                target_agg_trades_per_symbol=500,
                min_trades_per_symbol=500,
                min_information_bars_per_symbol_bar_type=2,
                min_total_information_bars=20,
                target_tick_count=25,
                target_trade_count_for_calibration=25,
                adaptive_dollar_target_window=25,
                imbalance_initial_expected_ticks=25,
                imbalance_min_ticks=5,
                imbalance_max_ticks=100,
                require_fractional_diff_warmup=False,
            )
            report = run_extended_event_tape_builder(
                make_trades(count=700),
                output_dir=Path(td),
                cfg=cfg,
                overwrite_output=True,
                network_used=False,
                source_header=["symbol", "trade_id", "timestamp_ms", "price", "quantity", "is_buyer_maker"],
            )
            self.assertEqual(report["r48_9_r8_r2_status"], "EXTENDED_INSTITUTIONAL_EVENT_TAPE_BUILDER_COMPLETED")
            self.assertTrue(report["r48_9_r8_r2_passed"])
            self.assertTrue(report["r9_r1_atr_geometry_allowed_for_review"])
            self.assertTrue(report["strict_kline_rejection_enforced"])
            self.assertFalse(report["fixed_timeframe_klines_used"])
            self.assertGreater(report["information_bar_count"], 0)
            self.assertEqual(report["coverage_failure_count"], 0)
            self.assertEqual(report["r9_readiness_failure_count"], 0)
            self.assertTrue(Path(report["bars_path"]).exists())
            self.assertTrue(Path(report["coverage_path"]).exists())
            self.assertTrue(Path(report["readiness_contract_path"]).exists())

    def test_kline_columns_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = ExtendedTapeConfig(min_trades_per_symbol=1, min_information_bars_per_symbol_bar_type=1, min_total_information_bars=1)
            with self.assertRaises(ValueError) as ctx:
                run_extended_event_tape_builder(
                    make_trades(symbols=("BTCUSDT",), count=20),
                    output_dir=Path(td),
                    cfg=cfg,
                    overwrite_output=True,
                    source_header=["symbol", "timestamp_ms", "price", "quantity", "interval"],
                )
            self.assertIn("KLINE_TIMEFRAME_SOURCE_REJECTED", str(ctx.exception))

    def test_r8_r1_output_dir_is_protected_from_overwrite(self):
        with self.assertRaises(ValueError) as ctx:
            run_extended_event_tape_builder(
                make_trades(symbols=("BTCUSDT",), count=20),
                output_dir=DEFAULT_OUTPUT_DIR.parent / "institutional_event_time_information_bars_strict",
                cfg=ExtendedTapeConfig(min_trades_per_symbol=1, min_information_bars_per_symbol_bar_type=1, min_total_information_bars=1),
            )
        self.assertIn("OUTPUT_DIR_REJECTED", str(ctx.exception))

    def test_pagination_fetches_multiple_pages_and_deduplicates(self):
        pages = {
            None: [
                {"a": 1010 + i, "T": 100000 + i, "p": "100.0", "q": "1.0", "m": False}
                for i in range(10)
            ],
            1000: [
                {"a": 1000 + i, "T": 99000 + i, "p": "99.0", "q": "1.0", "m": True}
                for i in range(10)
            ],
            990: [
                {"a": 990 + i, "T": 98000 + i, "p": "98.0", "q": "1.0", "m": False}
                for i in range(10)
            ],
        }
        def fake_fetch(symbol, limit, from_id):
            return pages.get(from_id, [])
        cfg = ExtendedTapeConfig(target_agg_trades_per_symbol=25, page_limit=10, max_pages_per_symbol=5, throttle_seconds=0)
        trades, manifest = fetch_paginated_agg_trades_for_symbol("BTCUSDT", fake_fetch, cfg)
        self.assertEqual(manifest.pages_succeeded, 3)
        self.assertEqual(len(trades), 25)
        self.assertEqual(manifest.completion_status, "TARGET_REACHED")
        self.assertEqual(trades[0].symbol, "BTCUSDT")

    def test_insufficient_coverage_blocks_r9_readiness_without_orders(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = ExtendedTapeConfig(
                min_trades_per_symbol=10_000,
                min_information_bars_per_symbol_bar_type=120,
                min_total_information_bars=6_000,
            )
            report = run_extended_event_tape_builder(
                make_trades(symbols=("BTCUSDT",), count=200),
                output_dir=Path(td),
                cfg=cfg,
                overwrite_output=True,
                source_header=["symbol", "trade_id", "timestamp_ms", "price", "quantity", "is_buyer_maker"],
            )
            self.assertFalse(report["r48_9_r8_r2_passed"])
            self.assertIn("R9_READINESS_CONTRACT_FAILED", report["blocker_summary"])
            self.assertFalse(report["replay_validation_executed"])
            self.assertFalse(report["paper_order_created"])
            self.assertFalse(report["real_order_created"])
            self.assertFalse(report["live_trading"])


if __name__ == "__main__":
    unittest.main()
