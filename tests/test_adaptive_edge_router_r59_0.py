import unittest
from data.adaptive_edge_router_r59_0 import AdaptiveEdgeRouterR590

class AdaptiveEdgeRouterR590Tests(unittest.TestCase):
    def test_extreme_bull_blocks_funding_short(self):
        router = AdaptiveEdgeRouterR590()
        edge = {"edge_id": "Edge #2", "edge_type": "FUNDING_SHORT", "edge_name": "FUNDING_UNWIND_SHORT_PUBLIC_OBSERVATION", "symbol": "ETHUSDT", "direction": "SHORT"}
        d = router.route(edge, "EXTREME_BULL", "EXTREME_BULL", 8, 1.0)
        self.assertFalse(d.allowed)
        self.assertEqual(d.reason, "EXTREME_BULL_BLOCK_SHORT")

    def test_high_volatility_reduces_trend_edge(self):
        router = AdaptiveEdgeRouterR590()
        edge = {"edge_id": "Edge #1", "edge_type": "TREND_BULL_LONG", "edge_name": "TREND_BULL_LONG_PUBLIC_OBSERVATION", "symbol": "BTCUSDT", "direction": "LONG"}
        d = router.route(edge, "HIGH_VOLATILITY", "HIGH_VOLATILITY", 8, 1.0)
        self.assertTrue(d.allowed)
        self.assertEqual(d.risk_multiplier, 0.5)

if __name__ == "__main__":
    unittest.main()
