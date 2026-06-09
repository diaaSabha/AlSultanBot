import unittest

from core.canonical_contracts import ConditionTag
from data.candle import Candle
from data.condition_labeler import _label_window, _nearest_btc_tag


def candle(index, close, high=None, low=None, volume=100.0):
    high = high if high is not None else close * 1.002
    low = low if low is not None else close * 0.998
    return Candle(
        symbol="LINKUSDT",
        timeframe="1h",
        open_time_ms=index * 3_600_000,
        open=close,
        high=high,
        low=low,
        close=close,
        volume=volume,
    )


BASE_CONFIG = {
    "breakout": {"min_boundary_pressure": 0.85, "min_volume_ratio": 1.2, "max_range_width_percent": 8.0},
    "range": {"max_directional_efficiency": 0.35, "min_boundary_touch_count": 2, "max_range_width_percent": 8.0, "max_trend_slope_abs_percent": 3.5},
    "trend": {"min_directional_efficiency": 0.45, "min_trend_slope_abs_percent": 2.0},
    "chaos": {"min_atr_ratio": 99.0, "min_wick_noise_ratio": 99.0, "min_flip_count": 999},
}


class TestConditionLabeler(unittest.TestCase):
    def test_breakout_priority_before_range(self):
        values = []
        for i in range(60):
            close = 100 + (i % 6) * 0.1
            volume = 200.0 if i >= 40 else 100.0
            values.append(candle(i, close, high=101.0, low=98.0, volume=volume))
        values[-1] = candle(60, 100.9, high=101.0, low=98.0, volume=250.0)
        feature = _label_window(values, BASE_CONFIG)
        self.assertEqual(feature.condition_tag, ConditionTag.BREAKOUT_BUILDUP.value)

    def test_nearest_btc_tag_alignment(self):
        tags = {1_700_000_000_000: "TREND_CONTINUATION"}
        self.assertEqual(_nearest_btc_tag(1_700_000_300_000, tags, tolerance_ms=3_600_000), "TREND_CONTINUATION")

    def test_chaos_reasons_can_be_combined(self):
        cfg = {
            "breakout": BASE_CONFIG["breakout"],
            "range": BASE_CONFIG["range"],
            "trend": BASE_CONFIG["trend"],
            "chaos": {"min_atr_ratio": 0.1, "min_wick_noise_ratio": 0.1, "min_flip_count": 2},
        }
        values = [candle(i, 100 + ((-1) ** i) * 2, high=104, low=96, volume=100) for i in range(60)]
        feature = _label_window(values, cfg)
        self.assertEqual(feature.condition_tag, ConditionTag.CHAOS_OR_UNCLEAR.value)
        self.assertIn("+", feature.reason)
