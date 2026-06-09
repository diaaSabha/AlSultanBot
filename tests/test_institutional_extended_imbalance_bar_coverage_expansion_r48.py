from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from research.institutional_event_time_bars import Trade
from research.institutional_extended_imbalance_bar_coverage_expansion import (
    DEFAULT_OUTPUT_DIR,
    build_r8_r3_config,
    run_extended_imbalance_bar_coverage_expansion,
)
from research.institutional_extended_event_tape_builder import fetch_paginated_agg_trades_for_symbol


def make_trades(symbols=("BTCUSDT", "ETHUSDT"), count=2500):
    rows = []
    base_time = 1_700_000_000_000
    for s_idx, symbol in enumerate(symbols):
        base_price = 65000.0 if symbol == "BTCUSDT" else 3500.0
        for i in range(count):
            wave = (i % 37 - 18) * 0.11
            trend = (i // 50) * 0.03
            price = base_price + wave + trend
            qty = 0.01 + ((i % 17) + 1) * 0.0017
            rows.append(Trade(symbol, i + 1, base_time + s_idx * 1_000_000_000 + i * 25, price, qty, bool(i % 2)))
    return rows


class ExtendedImbalanceCoverageExpansionTests(unittest.TestCase):
    def test_r8_r3_ready_with_deep_local_trade_tape(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = build_r8_r3_config(
                target_agg_trades_per_symbol=2000,
                min_trades_per_symbol=1800,
                min_information_bars_per_symbol_bar_type=5,
                min_total_information_bars=80,
                require_fractional_diff_warmup=False,
            )
            report = run_extended_imbalance_bar_coverage_expansion(
                make_trades(count=2500),
                output_dir=Path(td),
                cfg=cfg,
                overwrite_output=True,
                network_used=False,
                source_header=["symbol", "trade_id", "timestamp_ms", "price", "quantity", "is_buyer_maker"],
            )
            self.assertEqual(report["r48_9_r8_r3_status"], "EXTENDED_IMBALANCE_BAR_COVERAGE_EXPANSION_COMPLETED")
            self.assertTrue(report["r48_9_r8_r3_passed"])
            self.assertTrue(report["r9_r1_atr_geometry_allowed_for_review"])
            self.assertEqual(report["coverage_failure_count"], 0)
            self.assertEqual(report["imbalance_coverage_failure_count"], 0)
            self.assertFalse(report["imbalance_thresholds_changed"])
            self.assertFalse(report["information_bar_parameters_tuned"])
            self.assertTrue(Path(report["report_path"]).exists())
            self.assertTrue(Path(report["coverage_path"]).exists())
            self.assertTrue(Path(report["readiness_contract_path"]).exists())

    def test_r8_r3_blocks_when_imbalance_coverage_is_still_insufficient(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = build_r8_r3_config(
                target_agg_trades_per_symbol=500,
                min_trades_per_symbol=400,
                min_information_bars_per_symbol_bar_type=120,
                min_total_information_bars=500,
                require_fractional_diff_warmup=False,
            )
            report = run_extended_imbalance_bar_coverage_expansion(
                make_trades(symbols=("BTCUSDT",), count=550),
                output_dir=Path(td),
                cfg=cfg,
                overwrite_output=True,
                network_used=False,
                source_header=["symbol", "trade_id", "timestamp_ms", "price", "quantity", "is_buyer_maker"],
            )
            self.assertFalse(report["r48_9_r8_r3_passed"])
            self.assertIn("R9_READINESS_CONTRACT_FAILED", report["blocker_summary"])
            self.assertFalse(report["replay_validation_executed"])
            self.assertFalse(report["paper_order_created"])
            self.assertFalse(report["real_order_created"])
            self.assertFalse(report["live_trading"])

    def test_kline_columns_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = build_r8_r3_config(
                target_agg_trades_per_symbol=100,
                min_trades_per_symbol=50,
                min_information_bars_per_symbol_bar_type=1,
                min_total_information_bars=1,
                require_fractional_diff_warmup=False,
            )
            with self.assertRaises(ValueError) as ctx:
                run_extended_imbalance_bar_coverage_expansion(
                    make_trades(symbols=("BTCUSDT",), count=120),
                    output_dir=Path(td),
                    cfg=cfg,
                    overwrite_output=True,
                    source_header=["symbol", "timestamp_ms", "price", "quantity", "open_time"],
                )
            self.assertIn("KLINE_TIMEFRAME_SOURCE_REJECTED", str(ctx.exception))

    def test_r8_r2_output_dir_is_protected(self):
        cfg = build_r8_r3_config(min_trades_per_symbol=1, min_information_bars_per_symbol_bar_type=1, min_total_information_bars=1)
        with self.assertRaises(ValueError) as ctx:
            run_extended_imbalance_bar_coverage_expansion(
                make_trades(symbols=("BTCUSDT",), count=20),
                output_dir=Path("memory/institutional_event_tape_extended_public"),
                cfg=cfg,
            )
        self.assertIn("OUTPUT_DIR_REJECTED_TO_PREVENT_R8_R2_OVERWRITE", str(ctx.exception))

    def test_pagination_supports_50k_style_page_walk(self):
        pages = {}
        for page in range(6):
            start = 5000 - page * 100
            from_id = None if page == 0 else start
            pages[from_id] = [
                {"a": start + i, "T": 100000 + start + i, "p": "100.0", "q": "1.0", "m": bool(i % 2)}
                for i in range(100)
            ]
        def fake_fetch(symbol, limit, from_id):
            return pages.get(from_id, [])
        cfg = build_r8_r3_config(target_agg_trades_per_symbol=450, page_limit=100, max_pages_per_symbol=10, throttle_seconds=0)
        trades, manifest = fetch_paginated_agg_trades_for_symbol("BTCUSDT", fake_fetch, cfg)
        self.assertEqual(manifest.completion_status, "TARGET_REACHED")
        self.assertGreaterEqual(manifest.pages_succeeded, 5)
        self.assertEqual(len(trades), 450)


if __name__ == "__main__":
    unittest.main()
