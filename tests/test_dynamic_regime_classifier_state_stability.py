from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.dynamic_regime_classifier import (
    ACCEPTANCE_GATES,
    MIN_BARS_15M,
    MIN_BARS_1H,
    MIN_BARS_4H,
    StateStabilityTracker,
    adx_metrics,
    atr_ratio,
    classify_regime_timeline,
    classify_timeframe,
    classify_unclear_fixture_once,
    compute_mtf_agreement,
    hurst_rs,
    make_synthetic_symbol_frames,
    make_state_coverage_symbol_frames,
    snapshot_from_timeline_row,
    price_structure,
    run_default_dynamic_regime_classifier_state_stability,
    volume_zscore,
)
from research.market_brain_contracts import MarketState, RegimeSnapshot


class R481DynamicRegimeClassifierTests(unittest.TestCase):
    def test_required_three_timeframe_minimums_are_explicit(self):
        self.assertEqual(MIN_BARS_15M, 200)
        self.assertEqual(MIN_BARS_1H, 150)
        self.assertEqual(MIN_BARS_4H, 50)
        frames = make_synthetic_symbol_frames("BTCUSDT")
        self.assertGreaterEqual(len(frames["15m"]), MIN_BARS_15M)
        self.assertGreaterEqual(len(frames["1h"]), MIN_BARS_1H)
        self.assertGreaterEqual(len(frames["4h"]), MIN_BARS_4H)

    def test_five_required_metrics_are_computable(self):
        frames = make_synthetic_symbol_frames("BTCUSDT")
        one_hour = frames["1h"]
        self.assertGreaterEqual(hurst_rs(one_hour), 0.0)
        self.assertGreater(atr_ratio(one_hour), 0.0)
        self.assertIsInstance(volume_zscore(one_hour), float)
        adx, plus_di, minus_di = adx_metrics(one_hour)
        self.assertGreaterEqual(adx, 0.0)
        self.assertGreaterEqual(plus_di, 0.0)
        self.assertGreaterEqual(minus_di, 0.0)
        self.assertIn(price_structure(one_hour), {"HH+HL", "LH+LL", "HH+LL", "LH+HL", "FLAT", "UNKNOWN"})

    def test_timeframe_classifier_returns_state_and_confidence(self):
        frames = make_synthetic_symbol_frames("BTCUSDT")
        metrics = classify_timeframe(frames["1h"], "1h")
        self.assertTrue(metrics.enough_bars)
        self.assertIn(metrics.state, {s.value for s in MarketState} | {"BREAKOUT_IMMINENT", "UNCLEAR"})
        self.assertGreaterEqual(metrics.confidence, 0.0)
        self.assertLessEqual(metrics.confidence, 1.0)
        self.assertIn(metrics.confidence_label, {"HIGH", "MEDIUM", "LOW"})

    def test_state_stability_requires_run_length_before_switching(self):
        tracker = StateStabilityTracker()
        first = tracker.update(MarketState.RANGE.value)
        self.assertEqual(first[0], MarketState.UNKNOWN.value)
        second = tracker.update(MarketState.RANGE.value)
        self.assertEqual(second[0], MarketState.RANGE.value)
        proposed_once = tracker.update(MarketState.TREND_BULL.value)
        self.assertEqual(proposed_once[0], MarketState.RANGE.value)
        tracker.update(MarketState.TREND_BULL.value)
        confirmed = tracker.update(MarketState.TREND_BULL.value)
        self.assertEqual(confirmed[0], MarketState.TREND_BULL.value)
        immediate = tracker.update(MarketState.CHAOS.value)
        self.assertEqual(immediate[0], MarketState.CHAOS.value)

    def test_mtf_agreement_handles_conflict(self):
        self.assertEqual(compute_mtf_agreement("RANGE", "RANGE", "RANGE"), 1.0)
        conflict = compute_mtf_agreement("TREND_BULL", "TREND_BEAR", "RANGE")
        self.assertLess(conflict, 0.60)
        aligned = compute_mtf_agreement("TREND_BULL", "TREND_BULL", "RANGE")
        self.assertGreater(aligned, conflict)

    def test_timeline_contains_required_diagnostics_and_no_entry_logic(self):
        frames = make_synthetic_symbol_frames("BTCUSDT")
        timeline = classify_regime_timeline("BTCUSDT", frames["15m"], frames["1h"], frames["4h"])
        self.assertGreater(len(timeline), 50)
        row = timeline[-1]
        for key in [
            "state_4h", "state_1h", "state_15m", "final_state", "confidence", "hurst_1h",
            "atr_ratio", "adx", "flip_rate", "regime_duration", "mtf_agreement", "is_transition",
        ]:
            self.assertIn(key, row)
        self.assertFalse(row["entry_signal_created"])
        self.assertFalse(row["xgboost_used"])
        self.assertFalse(row["sizing_created"])

    def test_state_coverage_fixture_exercises_required_paths(self):
        frames_by_symbol = make_state_coverage_symbol_frames()
        observed = set()
        proposed = set()
        for symbol, frames in frames_by_symbol.items():
            timeline = classify_regime_timeline(symbol, frames["15m"], frames["1h"], frames["4h"])
            observed.update(str(row["final_state"]) for row in timeline)
            proposed.update(str(row["proposed_state"]) for row in timeline)
        self.assertIn(MarketState.TREND_BULL.value, observed)
        self.assertIn(MarketState.RANGE.value, observed)
        self.assertIn(MarketState.CHAOS.value, observed)
        self.assertIn(MarketState.BREAKOUT_IMMINENT.value, observed)
        unclear_state, unclear_agreement = classify_unclear_fixture_once()
        self.assertEqual(unclear_state, MarketState.UNCLEAR.value)
        self.assertLess(unclear_agreement, 0.60)

    def test_regime_snapshot_bridge_converts_classifier_row(self):
        frames = make_synthetic_symbol_frames("BTCUSDT", "trend")
        timeline = classify_regime_timeline("BTCUSDT", frames["15m"], frames["1h"], frames["4h"])
        snapshot = snapshot_from_timeline_row(timeline[-1])
        snapshot.validate()
        self.assertEqual(snapshot.state, MarketState.TREND_BULL)
        self.assertGreater(snapshot.confidence, 0.50)
        self.assertIsNotNone(snapshot.hurst_1h)
        self.assertIsNotNone(snapshot.transition_flip_rate_percent)
        self.assertTrue(snapshot.smoothing_enabled)

    def test_report_writes_all_required_outputs_and_passes_on_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "memory" / "market_brain_kernel_source_of_truth").mkdir(parents=True)
            (root / "memory" / "market_brain_kernel_source_of_truth" / "r48_0_market_brain_kernel_report.json").write_text(
                json.dumps({"r48_0_passed": True, "source_of_truth_passed": True}),
                encoding="utf-8",
            )
            out = root / "out"
            report = run_default_dynamic_regime_classifier_state_stability(out, overwrite_output=True, project_root=root)
            self.assertEqual(report["r48_1_status"], "DYNAMIC_REGIME_CLASSIFIER_STATE_STABILITY_R1_COVERAGE_BRIDGE_COMPLETED")
            self.assertTrue(report["source_r48_0_report_loaded"])
            self.assertTrue(report["r48_1_passed"])
            self.assertLess(report["avg_flip_rate"], ACCEPTANCE_GATES["max_avg_flip_rate_percent"])
            self.assertGreater(report["avg_confidence"], ACCEPTANCE_GATES["min_avg_confidence"])
            self.assertGreater(report["mtf_agreement_avg"], ACCEPTANCE_GATES["min_mtf_agreement_avg"])
            self.assertTrue((out / "r48_1_regime_timeline.csv").exists())
            self.assertTrue((out / "r48_1_flip_rate_summary.csv").exists())
            self.assertTrue((out / "r48_1_state_distribution.csv").exists())
            self.assertTrue((out / "r48_1_regime_classifier_report.json").exists())
            self.assertTrue(report["fixture_state_coverage_passed"])
            self.assertTrue(report["regime_snapshot_bridge_created"])
            self.assertIn(MarketState.RANGE.value, report["observed_states"])
            self.assertIn(MarketState.CHAOS.value, report["observed_states"])
            self.assertIn(MarketState.BREAKOUT_IMMINENT.value, report["observed_states"])
            self.assertFalse(report["entry_signal_created"])
            self.assertFalse(report["xgboost_created"])
            self.assertFalse(report["sizing_created"])

    def test_regime_snapshot_contract_accepts_r48_1_fields(self):
        snapshot = RegimeSnapshot(
            state=MarketState.TREND_BULL,
            confidence=0.75,
            confidence_label="HIGH",
            hurst_1h=0.62,
            hurst_4h=0.60,
            atr_ratio_1h=1.1,
            volume_zscore_1h=0.5,
            adx_1h=30.0,
            price_structure="HH+HL",
            regime_duration_bars=5,
            transition_flip_rate_percent=8.0,
            minimum_run_length=3,
            minimum_run_met=True,
            smoothing_enabled=True,
            state_4h=MarketState.TREND_BULL,
            state_1h=MarketState.TREND_BULL,
            state_15m=MarketState.RANGE,
            mtf_agreement_score=0.8,
            is_transition=False,
            transition_confirmed=True,
        )
        snapshot.validate()
        with self.assertRaises(ValueError):
            RegimeSnapshot(confidence=0.5, confidence_label="BAD").validate()


if __name__ == "__main__":
    unittest.main()
