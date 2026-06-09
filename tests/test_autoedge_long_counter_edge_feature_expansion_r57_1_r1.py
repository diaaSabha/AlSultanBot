import unittest

from data.autoedge_long_counter_edge_feature_expansion_r57_1 import (
    VERSION,
    expand_long_counter_features,
)


class R57LongCounterEdgeFeatureExpansionR1NullSafeTests(unittest.TestCase):
    def test_version_marks_nullsafe_repair(self):
        self.assertEqual(VERSION, "0.45.7.57-r57.1-r1")

    def test_missing_liquidation_column_or_value_does_not_crash(self):
        rows = [
            {"symbol": "BTCUSDT", "timestamp": "1", "funding_rate": "-0.01", "momentum": "0.02", "price": "100", "volume": "10", "long_net_r": "0.1"},
            {"symbol": "BTCUSDT", "timestamp": "2", "funding_rate": "-0.02", "momentum": "0.04", "price": "102", "volume": "20", "long_net_r": "0.2"},
            {"symbol": "ETHUSDT", "timestamp": "1", "funding_rate": "", "momentum": "0.01", "price": "50", "volume": "5", "long_net_r": "0.0"},
        ]
        expanded, features, coverage = expand_long_counter_features(rows, 2, list(rows[0].keys()), "long_net_r")
        self.assertEqual(len(expanded), 3)
        self.assertIn("r57_1_short_squeeze_rebound_pressure", features)
        for row in expanded:
            self.assertIn("r57_1_short_squeeze_rebound_pressure", row)
            self.assertIsInstance(row["r57_1_short_squeeze_rebound_pressure"], float)
        self.assertTrue(coverage)


if __name__ == "__main__":
    unittest.main()
