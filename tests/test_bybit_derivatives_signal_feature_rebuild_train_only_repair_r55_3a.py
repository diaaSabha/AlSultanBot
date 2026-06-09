
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from research import bybit_derivatives_signal_feature_rebuild_train_only_repair_r55_3a as m

FIELDS = [
    "symbol", "interval", "sample_time", "open_time_ms", "row_index", "chronological_rank", "chronological_count",
    "split", "direction", "label", "gross_r", "net_r", "exit_reason", "close", "regime_label", "trend_side",
    "range_position", "atr_pct", "adx_14", "rsi_14", "volume_ratio_20", "four_hour_alignment", "cost_r_estimate",
    "bybit_oi", "bybit_oi_change_pct_1h", "bybit_oi_zscore_30", "bybit_oi_change_zscore_30",
    "bybit_oi_price_divergence", "bybit_long_short_account_ratio", "bybit_account_ratio_zscore_30",
    "bybit_crowded_long_flag", "bybit_crowded_short_flag", "bybit_funding_rate_8h", "bybit_funding_zscore_30",
    "bybit_funding_extreme_positive_flag", "bybit_funding_extreme_negative_flag", "bybit_all_derivatives_available", "source_derivatives_exchange",
]

class R553ATests(unittest.TestCase):
    def _fixture(self, root: Path):
        source = root / "src"
        r553 = root / "r553"
        r554 = root / "r554"
        out = root / "out"
        source.mkdir(); r553.mkdir(); r554.mkdir()
        (source / m.SOURCE_REPORT).write_text(json.dumps({
            "r55_2_decision": "BYBIT_DERIVATIVES_FEATURE_ATTRIBUTION_READY_FOR_CANDIDATE_CONSTRUCTION_NO_ACTIVATION",
            "bybit_derivative_attribution_contract_passed": True,
            "next_step_allowed": "R55_3_BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION",
            "directional_sample_count": 1200,
        }), encoding="utf-8")
        (r553 / m.R55_3_REPORT).write_text(json.dumps({
            "candidate_construction_contract_passed": True,
            "oos_review_eligible_candidate_count": 1,
        }), encoding="utf-8")
        (r554 / m.R55_4_REPORT).write_text(json.dumps({
            "r55_4_decision": "BYBIT_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_HELD_CANDIDATE_FAILED_OOS_NO_ACTIVATION",
            "blocker_summary": ["OOS_SAMPLE_COUNT_BELOW_GATE", "HOLDOUT_WINDOWS_PASSED_BELOW_GATE"],
        }), encoding="utf-8")
        symbols = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT"]
        rows = []
        for i in range(900):
            win = (i % 100) < 54
            rows.append({
                "symbol": symbols[i % len(symbols)], "interval": "1h", "sample_time": str(i), "open_time_ms": i * 3600000,
                "row_index": i, "chronological_rank": i, "chronological_count": 1300, "split": "TRAIN", "direction": "SHORT",
                "label": 1 if win else -1, "gross_r": 0.72 if win else -0.58, "net_r": 0.62 if win else -0.60,
                "exit_reason": "TRIPLE_BARRIER", "close": 100.0, "regime_label": "VOLATILE_TRANSITION" if i % 2 else "TRENDING_UP_ROTATION",
                "trend_side": "UP", "range_position": 0.8, "atr_pct": 0.01, "adx_14": 24, "rsi_14": 60,
                "volume_ratio_20": 1.1, "four_hour_alignment": "UNKNOWN", "cost_r_estimate": 0.22,
                "bybit_oi": 1000000, "bybit_oi_change_pct_1h": 0.01, "bybit_oi_zscore_30": 0.3, "bybit_oi_change_zscore_30": 0.5,
                "bybit_oi_price_divergence": "PRICE_UP_OI_UP", "bybit_long_short_account_ratio": 1.2, "bybit_account_ratio_zscore_30": 0.9,
                "bybit_crowded_long_flag": "true", "bybit_crowded_short_flag": "false", "bybit_funding_rate_8h": 0.0008,
                "bybit_funding_zscore_30": 1.2, "bybit_funding_extreme_positive_flag": "true", "bybit_funding_extreme_negative_flag": "false",
                "bybit_all_derivatives_available": "true", "source_derivatives_exchange": "BYBIT_PUBLIC_LINEAR",
            })
        for i in range(400):
            rows.append({**rows[i], "split": "HOLDOUT", "open_time_ms": (1000+i)*3600000, "row_index": 1000+i, "chronological_rank": 1000+i})
        with (source / m.SOURCE_SAMPLES).open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=FIELDS)
            writer.writeheader(); writer.writerows(rows)
        return source, r553, r554, out

    def test_boundaries_constant(self):
        self.assertFalse(m.FORBIDDEN_BOUNDARIES["holdout_used_for_candidate_selection"])
        self.assertFalse(m.FORBIDDEN_BOUNDARIES["candidate_rules_modified_by_oos"])
        self.assertFalse(m.FORBIDDEN_BOUNDARIES["paper_start_allowed"])
        self.assertTrue(m.FORBIDDEN_BOUNDARIES["train_only_repair_used"])

    def test_repair_passes_fixture_without_holdout_selection(self):
        with tempfile.TemporaryDirectory() as td:
            source, r553, r554, out = self._fixture(Path(td))
            with patch.object(m, "MIN_SOURCE_DIRECTIONAL_SAMPLES", 100), \
                 patch.object(m, "MIN_TRAIN_SAMPLES", 100), \
                 patch.object(m, "MIN_HOLDOUT_SAMPLES_RESERVED", 50), \
                 patch.object(m, "MIN_REPAIR_TRAIN_SAMPLES", 200), \
                 patch.object(m, "MIN_REPAIR_EXPECTED_HOLDOUT_PROXY", 50):
                report = m.run_bybit_derivatives_signal_feature_rebuild_train_only_repair(source, r553, r554, out, True, False)
            self.assertTrue(report.repaired_candidate_construction_contract_passed)
            self.assertGreaterEqual(report.oos_review_eligible_repair_candidate_count, 1)
            self.assertFalse(report.holdout_used_for_candidate_selection)
            self.assertFalse(report.candidate_rules_modified_by_oos)
            self.assertEqual(report.next_step_allowed, "R55_4A_BYBIT_DERIVATIVES_REPAIRED_WALK_FORWARD_OOS_VALIDATION_NO_ACTIVATION")

    def test_source_missing_blocks(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            report = m.run_bybit_derivatives_signal_feature_rebuild_train_only_repair(Path(td)/"missing", Path(td)/"r553", Path(td)/"r554", out, True, False)
            self.assertFalse(report.repaired_candidate_construction_contract_passed)
            self.assertIn("SOURCE_R55_2_REPORT_NOT_LOADED", report.blocker_summary)

if __name__ == "__main__":
    unittest.main()
