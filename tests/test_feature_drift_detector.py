from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.dynamic_regime_classifier import snapshot_from_timeline_row
from research.feature_drift_detector import (
    CURRENT_WINDOW_BARS,
    DriftSeverity,
    MarketState,
    REFERENCE_WINDOW_BARS,
    _make_synthetic_candles,
    build_reference_distribution,
    can_update_reference,
    determine_severity,
    drift_snapshot_from_result,
    extract_monitored_features,
    jensen_shannon_divergence,
    kl_divergence,
    population_stability_index,
    run_feature_drift_detector,
)
from research.market_brain_contracts import DriftSnapshot, RegimeSnapshot


class FeatureDriftDetectorTests(unittest.TestCase):
    def test_feature_extraction_excludes_absolute_price(self):
        candles = _make_synthetic_candles(MarketState.TREND_BULL.value, "1h", 620)
        features = extract_monitored_features(candles)
        self.assertEqual(set(features), {"log_returns", "atr_normalized", "volume_zscore", "range_position", "hurst_rolling"})
        self.assertNotIn("close", features)
        self.assertNotIn("timestamp", features)

    def test_reference_distribution_requires_enough_bars_and_is_frozen(self):
        candles = _make_synthetic_candles(MarketState.RANGE.value, "1h", REFERENCE_WINDOW_BARS["1h"] + 20)
        ref = build_reference_distribution("BTCUSDT", "1h", MarketState.RANGE.value, candles)
        ref.validate()
        self.assertTrue(ref.is_frozen)
        with self.assertRaises(ValueError):
            build_reference_distribution("BTCUSDT", "1h", MarketState.RANGE.value, candles[:120])

    def test_kl_psi_jsd_are_zero_or_low_for_identical_distribution(self):
        p = (0.2, 0.3, 0.5)
        self.assertAlmostEqual(kl_divergence(p, p), 0.0, places=8)
        self.assertAlmostEqual(population_stability_index(p, p), 0.0, places=8)
        self.assertAlmostEqual(jensen_shannon_divergence(p, p), 0.0, places=8)

    def test_determine_severity_uses_worst_metric(self):
        self.assertEqual(determine_severity(0.05, 0.05, 0.02), DriftSeverity.NONE)
        self.assertEqual(determine_severity(0.31, 0.05, 0.02), DriftSeverity.MILD)
        self.assertEqual(determine_severity(0.10, 0.26, 0.02), DriftSeverity.SEVERE)

    def test_drift_snapshot_bridge_and_primary_feature(self):
        ref_candles = _make_synthetic_candles(MarketState.TREND_BULL.value, "1h", 620)
        cur_candles = _make_synthetic_candles(MarketState.TREND_BULL.value, "1h", 220, shifted="returns")
        ref = build_reference_distribution("BTCUSDT", "1h", MarketState.TREND_BULL.value, ref_candles)
        snapshot = drift_snapshot_from_result(ref, cur_candles, MarketState.TREND_BULL.value)
        snapshot.validate()
        self.assertTrue(snapshot.reference_available)
        self.assertTrue(snapshot.regime_match)
        self.assertIsNotNone(snapshot.primary_drifted_feature)
        self.assertTrue(any(d.is_primary_driver for d in snapshot.per_feature_details))
        self.assertIn(snapshot.severity, {DriftSeverity.NONE, DriftSeverity.MILD, DriftSeverity.SEVERE})

    def test_no_update_during_severe_drift(self):
        severe = DriftSnapshot(severity=DriftSeverity.SEVERE, overall_kl_divergence=1.0, overall_psi=0.3, overall_jsd=0.4, size_multiplier=0.0)
        regime = RegimeSnapshot(state=MarketState.TREND_BULL, confidence=0.9, confidence_label="HIGH", regime_duration_bars=20, transition_confirmed=True)
        self.assertFalse(can_update_reference(severe, regime, bars_since_last_update=1000, same_regime_bars=200))

    def test_report_writes_all_required_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "memory" / "dynamic_regime_classifier_state_stability"
            src.mkdir(parents=True)
            (src / "r48_1_regime_classifier_report.json").write_text(json.dumps({
                "r48_1_passed": True,
                "r48_1_decision": "DYNAMIC_REGIME_CLASSIFIER_READY_FOR_FEATURE_DRIFT_REVIEW",
            }), encoding="utf-8")
            out = root / "out"
            report = run_feature_drift_detector(
                out,
                overwrite_output=True,
                project_root=root,
                # Use the full default symbol/timeframe/regime matrix so the
                # acceptance gate is tested under the same distribution as the
                # production smoke, not a two-symbol edge case where one
                # deliberate severe sample becomes 50% of the universe.
            )
            self.assertTrue(report["r48_2_passed"])
            self.assertEqual(report["symbol_decision_scope"], "CURRENT_REGIME_ONLY")
            self.assertLess(report["severe_symbol_percent"], 30.0)
            self.assertTrue(report["snapshot_bridge_valid"])
            self.assertTrue(report["no_update_during_severe"])
            self.assertGreaterEqual(report["reference_build_coverage_percent"], 80.0)
            for name in [
                "r48_2_drift_map.csv",
                "r48_2_feature_drift_details.csv",
                "r48_2_reference_registry.csv",
                "r48_2_drift_timeline.csv",
                "r48_2_drift_detector_report.json",
            ]:
                self.assertTrue((out / name).exists(), name)

    def test_symbol_decision_uses_current_regime_not_all_reference_buckets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "memory" / "dynamic_regime_classifier_state_stability"
            src.mkdir(parents=True)
            (src / "r48_1_regime_classifier_report.json").write_text(json.dumps({
                "r48_1_passed": True,
                "r48_1_decision": "DYNAMIC_REGIME_CLASSIFIER_READY_FOR_FEATURE_DRIFT_REVIEW",
            }), encoding="utf-8")
            report = run_feature_drift_detector(
                root / "out",
                overwrite_output=True,
                project_root=root,
                symbols=("BTCUSDT", "BNBUSDT", "ADAUSDT"),
                timeframes=("15m", "1h", "4h"),
                regimes=(
                    MarketState.TREND_BULL.value,
                    MarketState.RANGE.value,
                    MarketState.CHAOS.value,
                    MarketState.BREAKOUT_IMMINENT.value,
                ),
            )
            self.assertEqual(report["symbol_decision_scope"], "CURRENT_REGIME_ONLY")
            self.assertLess(report["severe_symbol_percent"], 100.0)
            self.assertNotEqual(set(report["symbols_halted"]), {"BTCUSDT", "BNBUSDT", "ADAUSDT"})


if __name__ == "__main__":
    unittest.main()
