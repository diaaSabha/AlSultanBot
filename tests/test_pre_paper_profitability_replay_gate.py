
from __future__ import annotations

import csv
import json
import math
import tempfile
import unittest
from pathlib import Path

from research.pre_paper_profitability_replay_gate import (
    VERSION,
    ReplayTrade,
    compute_replay_metrics,
    discover_public_ohlcv_datasets,
    load_source_r48_8,
    run_r48_9_pre_paper_profitability_gate,
)


def _write_source_approval(root: Path, approved: bool = True) -> None:
    out = root / "memory" / "operator_signoff_controlled_paper_pilot"
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "version": "0.45.7.48-r48.8-r3",
        "r48_8_passed": approved,
        "operator_signed_off": approved,
        "operator_decision": "APPROVED" if approved else "PENDING",
        "operator_acknowledgements_complete": approved,
        "paper_pilot_approved_now": approved,
        "next_controlled_paper_pilot_start_allowed": approved,
        "paper_trading_gate_open": False,
        "paper_pilot_start_allowed": False,
        "max_paper_capital_usd": 10000.0,
        "max_paper_positions": 4,
        "real_order_created": False,
        "paper_order_created": False,
        "live_trading": False,
    }
    (out / "r48_8_operator_approval_report.json").write_text(json.dumps(report), encoding="utf-8")


def _write_ohlcv(root: Path, rows: int = 420, trend: float = 0.35) -> None:
    out = root / "memory" / "public_data" / "BTCUSDT_1h.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    price = 100.0
    with out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["timestamp", "symbol", "timeframe", "open", "high", "low", "close", "volume"])
        writer.writeheader()
        for i in range(rows):
            wave = math.sin(i / 8.0) * 0.4
            open_ = price
            close = price + trend + wave
            high = max(open_, close) + 0.6
            low = min(open_, close) - 0.6
            volume = 1000 + (i % 20) * 15
            writer.writerow({
                "timestamp": i,
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "open": round(open_, 6),
                "high": round(high, 6),
                "low": round(low, 6),
                "close": round(close, 6),
                "volume": round(volume, 6),
            })
            price = close


class R489PrePaperProfitabilityReplayGateTests(unittest.TestCase):
    def test_version_is_r48_9(self) -> None:
        self.assertEqual(VERSION, "0.45.7.48-r48.9")

    def test_source_approval_requires_operator_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = load_source_r48_8(root)
            self.assertFalse(missing.report_loaded)
            self.assertFalse(missing.approved_for_separate_start_package)
            _write_source_approval(root, approved=True)
            ok = load_source_r48_8(root)
            self.assertTrue(ok.report_loaded)
            self.assertTrue(ok.approved_for_separate_start_package)
            self.assertEqual(ok.max_paper_positions, 4)

    def test_public_ohlcv_discovery_requires_ohlcv_columns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_ohlcv(root, rows=160)
            datasets, manifest = discover_public_ohlcv_datasets(root)
            self.assertGreaterEqual(len(manifest), 1)
            self.assertEqual(len(datasets), 1)

    def test_replay_holds_without_source_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_ohlcv(root, rows=260)
            report = run_r48_9_pre_paper_profitability_gate(root, output_dir=root / "out")
            self.assertFalse(report.source_r48_8_approved)
            self.assertFalse(report.replay_gate_passed)
            self.assertIn("SOURCE_R48_8_REPORT_MISSING", report.blocker_summary)
            self.assertFalse(report.paper_trading_started)
            self.assertFalse(report.real_order_created)

    def test_replay_creates_outputs_with_source_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_source_approval(root, approved=True)
            _write_ohlcv(root, rows=420)
            report = run_r48_9_pre_paper_profitability_gate(root, output_dir=root / "out")
            self.assertTrue(report.source_r48_8_approved)
            self.assertGreaterEqual(report.public_data_file_count, 1)
            self.assertTrue((root / "out" / "r48_9_pre_paper_profitability_replay_report.json").exists())
            self.assertTrue((root / "out" / "r48_9_replay_trades.csv").exists())
            self.assertTrue(report.fees_and_slippage_included)
            self.assertTrue(report.no_parameter_tuning_during_replay)
            self.assertFalse(report.paper_order_created)
            self.assertFalse(report.live_trading)

    def test_metric_calculation(self) -> None:
        trades = [
            ReplayTrade("1", "BTCUSDT", "1h", 1, 2, "1", "2", "LONG", "TREND_BULL", 100, 102, 99, 102, 1, 2.0, 0.1, 0.02, 1.88, "TP", 0.7, 0.65, True),
            ReplayTrade("2", "ETHUSDT", "1h", 2, 3, "2", "3", "LONG", "RANGE", 100, 99, 99, 102, 1, -1.0, 0.1, 0.02, -1.12, "SL", 0.6, 0.58, True),
        ]
        metrics = compute_replay_metrics(trades)
        self.assertEqual(metrics.closed_trade_count, 2)
        self.assertAlmostEqual(metrics.win_rate, 0.5)
        self.assertGreater(metrics.profit_factor, 1.0)
        self.assertGreater(metrics.fee_r_total, 0.0)

    def test_frozen_boundaries_in_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_source_approval(root, approved=True)
            report = run_r48_9_pre_paper_profitability_gate(root, output_dir=root / "out")
            self.assertTrue(report.public_data_only)
            self.assertFalse(report.api_key_required)
            self.assertFalse(report.private_endpoint_used)
            self.assertFalse(report.signed_request_used)
            self.assertFalse(report.order_endpoint_used)
            self.assertFalse(report.paper_trading_started)
            self.assertFalse(report.xgb_retrained)
            self.assertFalse(report.next_controlled_paper_pilot_start_package_allowed)


if __name__ == "__main__":
    unittest.main()
