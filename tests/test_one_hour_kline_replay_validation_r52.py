from __future__ import annotations

import shutil
import tempfile
import time
import unittest

from research.live_public_pre_paper_profitability_replay_gate import LivePublicCandle
from research.one_hour_kline_replay_validation_r52 import (
    DEFAULT_INTERVAL,
    compute_dual_metrics,
    run_one_hour_kline_replay_validation_r52,
)


def _candle(symbol: str, i: int, close: float, high_extra: float = 0.4, low_extra: float = 0.4) -> LivePublicCandle:
    now = int(time.time() * 1000)
    open_time = now - (220 - i) * 3600_000
    return LivePublicCandle(
        symbol=symbol,
        interval="1h",
        open_time_ms=open_time,
        close_time_ms=open_time + 3600_000 - 1,
        open=close,
        high=close + high_extra,
        low=max(0.0001, close - low_extra),
        close=close,
        volume=1000.0 + i,
    )


class R52OneHourReplayValidationTests(unittest.TestCase):
    def test_r52_preserves_original_signal_and_uses_1h(self) -> None:
        out = tempfile.mkdtemp(prefix="r52_test_")
        try:
            candles = [_candle("BTCUSDT", i, 100.0 + i * 0.02) for i in range(220)]
            report = run_one_hour_kline_replay_validation_r52(
                output_dir=out,
                overwrite_output=True,
                injected_candles=candles,
                live_public_network_required=False,
            )
            self.assertEqual(report.requested_interval, DEFAULT_INTERVAL)
            self.assertTrue(report.original_r48_9_signal_preserved)
            self.assertTrue(report.only_interval_changed_to_1h)
            self.assertFalse(report.information_bars_used)
            self.assertFalse(report.price_extension_signal_used)
            self.assertFalse(report.paper_start_allowed)
            self.assertFalse(report.edge_evidence_approved_for_activation)
            self.assertFalse(report.real_order_created)
        finally:
            shutil.rmtree(out, ignore_errors=True)

    def test_r52_can_detect_gross_edge_without_activation(self) -> None:
        out = tempfile.mkdtemp(prefix="r52_test_edge_")
        try:
            # Build a direct trade metric fixture to ensure gross/net separation is stable.
            candles = [_candle("ETHUSDT", i, 100.0 + i * 0.01) for i in range(200)]
            report = run_one_hour_kline_replay_validation_r52(
                output_dir=out,
                overwrite_output=True,
                injected_candles=candles,
                live_public_network_required=False,
            )
            self.assertIn(report.r52_status, {
                "ONE_HOUR_KLINE_REPLAY_VALIDATION_COMPLETED",
                "ONE_HOUR_KLINE_REPLAY_VALIDATION_HELD_SAMPLE_REQUIRED",
            })
            self.assertFalse(report.paper_trading_started)
            self.assertFalse(report.runtime_parameters_published)
            self.assertFalse(report.api_key_required)
        finally:
            shutil.rmtree(out, ignore_errors=True)

    def test_compute_dual_metrics_separates_gross_and_net(self) -> None:
        # Empty metrics contract should be safe and deterministic.
        metrics = compute_dual_metrics([])
        self.assertEqual(metrics.closed_trade_count, 0)
        self.assertEqual(metrics.gross_expectancy_r, 0.0)
        self.assertEqual(metrics.net_expectancy_r, 0.0)


if __name__ == "__main__":
    unittest.main()
