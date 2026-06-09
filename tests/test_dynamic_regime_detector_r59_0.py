import unittest
from data.dynamic_regime_detector_r59_0 import DynamicRegimeDetectorR590, BREADTH_SYMBOLS

class DynamicRegimeDetectorR590Tests(unittest.TestCase):
    def test_uses_six_symbol_breadth(self):
        self.assertEqual(BREADTH_SYMBOLS, ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT"])

    def test_extreme_bull_scoring(self):
        hist = {
            "BTCUSDT": [100, 101, 102, 103],
            "ETHUSDT": [100, 101, 102, 103],
            "BNBUSDT": [100, 101, 102, 103],
            "SOLUSDT": [100, 101, 102, 103],
            "XRPUSDT": [100, 101, 102, 103],
            "ADAUSDT": [100, 101, 102, 103],
        }
        d = DynamicRegimeDetectorR590(short_lookback=2).classify(hist)
        self.assertEqual(d.detected_regime, "EXTREME_BULL")
        self.assertGreaterEqual(d.confidence_points, 7)

if __name__ == "__main__":
    unittest.main()
