from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from research.adaptive_market_intelligence_mega_step import (
    Candle,
    _prepare_features,
    build_adaptive_selector,
    build_market_states,
    build_online_health,
    build_recalibration_loop,
    build_risk_governor,
    generate_strategy_events,
)


class AdaptiveMarketIntelligenceMegaStepTests(unittest.TestCase):
    def _candles(self, symbol: str, drift: float) -> list[Candle]:
        candles = []
        price = 100.0
        for i in range(120):
            price *= 1.0 + drift + (0.002 if i % 20 == 0 else 0.0)
            high = price * 1.01
            low = price * 0.99
            candles.append(
                Candle(
                    symbol=symbol,
                    timeframe="1h",
                    open_time=1_700_000_000_000 + i * 3_600_000,
                    open=price * 0.998,
                    high=high,
                    low=low,
                    close=price,
                    volume=1000.0 + i,
                    quote_asset_volume=100000.0 + i * 1000.0,
                    number_of_trades=100.0 + i,
                    taker_buy_quote_asset_volume=(100000.0 + i * 1000.0) * 0.56,
                )
            )
        return candles

    def test_market_state_engine_creates_states(self) -> None:
        features = {
            "BTCUSDT": _prepare_features(self._candles("BTCUSDT", 0.0002)),
            "ETHUSDT": _prepare_features(self._candles("ETHUSDT", 0.0005)),
            "ADAUSDT": _prepare_features(self._candles("ADAUSDT", 0.0006)),
        }
        config = {
            "market_state_engine": {
                "state_stride_bars": 6,
                "btc_risk_off_24h_return_threshold": -0.025,
                "btc_trend_up_24h_return_threshold": 0.002,
                "chaos_atr_percent_threshold": 0.25,
                "range_abs_btc_24h_return_threshold": 0.001,
                "range_breadth_min": 0.35,
                "range_breadth_max": 0.65,
                "breakout_volume_ratio_threshold": 1.2,
                "rotation_breadth_threshold": 0.50,
            }
        }
        states = build_market_states(features, config)
        self.assertGreater(len(states), 0)
        self.assertIn("market_state", states[0])

    def test_selector_health_risk_and_recalibration_layers(self) -> None:
        perf = [
            {"strategy_family": "MOMENTUM_BREAKOUT_CONTINUATION", "market_state": "TRENDING_UP_ROTATION", "event_count": 40, "expectancy_bps": 8.0, "profit_factor": 1.2, "sl_hit_share_percent": 35.0},
            {"strategy_family": "RANGE_MEAN_REVERSION", "market_state": "RISK_OFF_SELL_PRESSURE", "event_count": 40, "expectancy_bps": 8.0, "profit_factor": 1.2, "sl_hit_share_percent": 35.0},
        ]
        config = {
            "adaptive_selector": {"minimum_events_per_cell": 25, "minimum_profit_factor": 1.05, "minimum_expectancy_bps": 5.0},
            "online_health_monitor": {"rolling_windows": [20], "disable_if_recent_expectancy_bps_below": 0.0, "disable_if_recent_profit_factor_below": 1.0, "warning_if_sl_hit_share_above_percent": 55.0},
            "risk_leverage_governor": {"max_research_leverage_review": 3.0, "chaos_state_risk_multiplier": 0.0, "unstable_health_risk_multiplier": 0.0, "weak_health_risk_multiplier": 0.25, "normal_health_risk_multiplier": 0.50, "strong_health_risk_multiplier": 1.0},
            "recalibration_loop": {"review_cadence_days": 7},
        }
        selector = build_adaptive_selector(perf, config)
        self.assertEqual(selector[0]["selector_decision"], "ALLOW")
        self.assertEqual(selector[1]["selector_decision"], "DISABLE")
        events = [
            {"strategy_family": "MOMENTUM_BREAKOUT_CONTINUATION", "market_state": "TRENDING_UP_ROTATION", "net_bps": 10.0, "exit_reason": "TP_HIT", "open_time": i}
            for i in range(30)
        ]
        health = build_online_health(events, selector, config)
        self.assertGreaterEqual(len(health), 1)
        risk = build_risk_governor(selector, health, config)
        self.assertEqual(risk[0]["runtime_leverage_enabled"], False)
        recalibration = build_recalibration_loop(selector, health, perf, config)
        self.assertEqual(len(recalibration), 2)


if __name__ == "__main__":
    unittest.main()
