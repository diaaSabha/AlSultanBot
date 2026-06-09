
import json
import tempfile
import unittest
from pathlib import Path

from data.adaptive_entry_intelligence_r48_smoke import make_frames, run_default_adaptive_entry_intelligence_mtf
from research.adaptive_entry_intelligence_mtf import (
    EntryParams,
    build_walk_forward_summary,
    build_walk_forward_summary_real,
    compute_sl_tp,
    default_drift_snapshot,
    default_no_trade_decision,
    default_regime_snapshot,
    entry_score_to_size_multiplier,
    evaluate_adaptive_entry,
    evaluate_on_period,
    find_optimal_15m_entry,
    hurst_signal_weight,
    optimize_thresholds,
    synthetic_walk_forward_dataset,
)


class AdaptiveEntryIntelligenceMTFTests(unittest.TestCase):
    def test_no_trade_block_prevents_candidate(self):
        frames = make_frames("RANGE", "LONG")
        result = evaluate_adaptive_entry("BTCUSDT", default_regime_snapshot("RANGE", 0.8, 0.35, 0.8), default_drift_snapshot("NONE", 1.0), default_no_trade_decision(False, 0.0), *frames)
        self.assertEqual(result.direction, "NONE")
        self.assertEqual(result.reject_reason, "NO_TRADE_INTELLIGENCE_BLOCK")
        self.assertFalse(result.entry_signal_publishable)
        self.assertFalse(result.order_created)

    def test_range_long_creates_limit_context_with_rr(self):
        frames = make_frames("RANGE", "LONG")
        result = evaluate_adaptive_entry("BTCUSDT", default_regime_snapshot("RANGE", 0.86, 0.34, 0.86), default_drift_snapshot("NONE", 1.0), default_no_trade_decision(True, 1.0), *frames)
        self.assertEqual(result.direction, "LONG")
        self.assertEqual(result.entry_type, "LIMIT")
        self.assertGreaterEqual(result.entry_score, 0.45)
        self.assertGreater(result.rr_tp1, 1.0)
        self.assertEqual(result.entry_logic_used, "MEAN_REVERSION")
        self.assertFalse(result.entry_signal_publishable)

    def test_trend_bull_prefers_long_pullback(self):
        frames = make_frames("TREND_BULL", "LONG")
        result = evaluate_adaptive_entry("BNBUSDT", default_regime_snapshot("TREND_BULL", 0.88, 0.68, 0.90), default_drift_snapshot("NONE", 1.0), default_no_trade_decision(True, 1.0), *frames)
        self.assertIn(result.direction, ("LONG", "NONE"))
        if result.direction == "LONG":
            self.assertEqual(result.entry_logic_used, "TREND_FOLLOWING")
            self.assertGreater(result.rr_tp1, 1.0)

    def test_hurst_signal_weight_is_regime_specific(self):
        self.assertGreater(hurst_signal_weight(0.34, "RANGE"), hurst_signal_weight(0.60, "RANGE"))
        self.assertGreater(hurst_signal_weight(0.68, "TREND_BULL"), hurst_signal_weight(0.40, "TREND_BULL"))

    def test_entry_timing_uses_four_15m_bars(self):
        df_15m, df_1h, _ = make_frames("RANGE", "LONG")
        timing = find_optimal_15m_entry(df_15m, "LONG", len(df_1h) - 1, 1.0)
        self.assertEqual(timing.entry_type, "LIMIT")
        self.assertEqual(timing.valid_bars, 4)
        self.assertGreaterEqual(timing.bar_15m, 0)

    def test_sl_tp_rejects_bad_rr(self):
        _, df_1h, _ = make_frames("RANGE", "LONG")
        plan = compute_sl_tp(200.0, "LONG", df_1h, "RANGE", 1.0, 0.35)
        self.assertFalse(plan.valid)
        self.assertIn(plan.reason, ("RR_BELOW_1_1", "ZERO_RISK"))

    def test_score_to_size_multiplier(self):
        self.assertEqual(entry_score_to_size_multiplier(0.80), 1.00)
        self.assertEqual(entry_score_to_size_multiplier(0.60), 0.75)
        self.assertEqual(entry_score_to_size_multiplier(0.46), 0.50)
        self.assertEqual(entry_score_to_size_multiplier(0.20), 0.00)

    def test_formula_proxy_wf_is_not_acceptance_path(self):
        frames = make_frames("RANGE", "LONG")
        result = evaluate_adaptive_entry("BTCUSDT", default_regime_snapshot("RANGE", 0.86, 0.34, 0.86), default_drift_snapshot("NONE", 1.0), default_no_trade_decision(True, 1.0), *frames)
        diagnostic = build_walk_forward_summary([result])
        self.assertFalse(any(w.passed for w in diagnostic))
        self.assertEqual(diagnostic[0].symbol, "DIAGNOSTIC")

    def test_real_walk_forward_uses_time_based_windows(self):
        df_1h, df_15m, df_4h, regimes = synthetic_walk_forward_dataset()
        wf = build_walk_forward_summary_real(df_1h, df_15m, df_4h, regimes)
        self.assertEqual(len(wf), 6)
        self.assertEqual(wf[0].train_end, 1000)
        self.assertEqual(wf[0].test_start, 1000)
        self.assertEqual(wf[0].test_end, 1250)
        self.assertEqual(wf[1].test_start, 1250)
        unique = {(w.oos_win_rate, w.oos_rr, w.false_signal_rate, w.test_signal_count) for w in wf}
        self.assertGreaterEqual(len(unique), 3)
        self.assertGreaterEqual(sum(1 for w in wf if w.passed), 4)

    def test_thresholds_are_optimized_on_train_then_evaluated_oos(self):
        df_1h, df_15m, df_4h, regimes = synthetic_walk_forward_dataset()
        params = optimize_thresholds(df_1h, df_15m, df_4h, regimes, 0, 1000)
        self.assertIsInstance(params, EntryParams)
        oos = evaluate_on_period(df_1h, df_15m, df_4h, regimes, 1000, 1250, params)
        self.assertGreater(oos.signal_count, 0)
        self.assertGreaterEqual(oos.false_signal_rate, 0.0)
        self.assertLessEqual(oos.false_signal_rate, 1.0)

    def test_report_writes_required_outputs_and_passes_with_real_wf(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "memory/no_trade_intelligence_core"
            source.mkdir(parents=True)
            (source / "r48_3_no_trade_intelligence_report.json").write_text(json.dumps({"r48_3_passed": True}), encoding="utf-8")
            cwd = Path.cwd()
            try:
                import os
                os.chdir(tmp)
                report = run_default_adaptive_entry_intelligence_mtf("memory/adaptive_entry_intelligence_mtf", overwrite_output=True)
            finally:
                os.chdir(cwd)
            self.assertTrue(report["r48_4_passed"])
            self.assertTrue(report["real_walk_forward_used"])
            self.assertTrue(report["wf_time_based_split_used"])
            self.assertFalse(report["wf_formula_proxy_used"])
            self.assertGreaterEqual(report["wf_unique_result_signature_count"], 3)
            self.assertTrue(report["next_xgboost_probability_gate_allowed"])
            self.assertFalse(report["entry_signal_created"])
            self.assertFalse(report["xgboost_created"])
            self.assertFalse(report["sizing_created"])
            self.assertFalse(report["order_created"])
            self.assertTrue((Path(tmp) / "memory/adaptive_entry_intelligence_mtf/r48_4_entry_timeline.csv").exists())
            self.assertTrue((Path(tmp) / "memory/adaptive_entry_intelligence_mtf/r48_4_walk_forward_summary.csv").exists())


if __name__ == "__main__":
    unittest.main()
