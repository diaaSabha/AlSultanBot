
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.online_shadow_learning import (
    ALPHA_BY_REGIME,
    BELIEF_UPDATE_ALPHA,
    MIN_RELIABLE_SAMPLES,
    RecalibrationRequest,
    ShadowLearningSnapshot,
    ShadowLearningStore,
    TradeOutcome,
    build_default_trade_outcomes,
    build_recalibration_request,
    build_regime_learning_insights,
    build_shadow_learning_snapshot,
    compute_information_ratio,
    create_initial_belief,
    kelly_from_belief,
    run_default_online_shadow_learning,
    run_online_shadow_learning,
    update_belief,
    update_shadow_learning_store,
)


class OnlineShadowLearningTests(unittest.TestCase):
    def make_outcome(self, hit_tp=True, regime="TREND_BULL", prob=0.60, rr=None, idx=1):
        return TradeOutcome(
            trade_id=f"T{idx}", symbol="BTCUSDT", regime_at_entry=regime, direction="LONG",
            entry_timestamp=1000 + idx, xgb_probability=prob, xgb_confidence_tier="MEDIUM",
            entry_score=0.70, outcome_rr=(1.3 if rr is None and hit_tp else -1.0 if rr is None else rr),
            hit_tp=hit_tp, hit_sl=not hit_tp, bars_held=5,
            feature_snapshot={"ret_zscore": 0.2, "range_pos": 0.3}, drift_severity="NONE",
        )

    def test_trade_outcome_validation_rejects_bad_probability(self):
        bad = self.make_outcome(prob=1.2)
        with self.assertRaises(ValueError):
            bad.validate()

    def test_ema_update_formula_and_kelly_reconciliation(self):
        outcome = self.make_outcome(hit_tp=True, prob=0.60)
        belief = create_initial_belief("TREND_BULL", "LONG", 0.60, 1)
        updated = update_belief(belief, outcome, 0.05)
        self.assertAlmostEqual(updated.estimated_win_rate, 0.05 * 1.0 + 0.95 * 0.60)
        self.assertAlmostEqual(updated.estimated_kelly, kelly_from_belief(updated.estimated_win_rate, updated.estimated_avg_rr))
        self.assertEqual(updated.sample_count, 1)

    def test_losing_trade_updates_win_rate_not_avg_rr(self):
        outcome = self.make_outcome(hit_tp=False, prob=0.60)
        belief = create_initial_belief("TREND_BULL", "LONG", 0.60, 1)
        updated = update_belief(belief, outcome, 0.05)
        self.assertLess(updated.estimated_win_rate, belief.estimated_win_rate)
        self.assertEqual(updated.estimated_avg_rr, belief.estimated_avg_rr)

    def test_chaos_alpha_zero_no_learning(self):
        outcome = self.make_outcome(hit_tp=False, regime="CHAOS", prob=0.55)
        store = ShadowLearningStore(initialization_timestamp=1)
        updated_store = update_shadow_learning_store(store, outcome)
        belief = updated_store.beliefs["CHAOS_LONG"]
        self.assertEqual(ALPHA_BY_REGIME["CHAOS"], 0.0)
        self.assertAlmostEqual(belief.estimated_win_rate, 0.55)

    def test_information_ratio_formula(self):
        rr = [1.0, -1.0, 1.2, 1.1, -0.8, 1.4]
        ir = compute_information_ratio(rr, window=20)
        self.assertIsInstance(ir, float)
        self.assertGreater(ir, -2.0)
        self.assertLess(ir, 2.0)

    def test_store_flags_remain_shadow_only(self):
        store = ShadowLearningStore(initialization_timestamp=1)
        for i in range(3):
            store = update_shadow_learning_store(store, self.make_outcome(hit_tp=(i != 1), idx=i+1))
        self.assertTrue(store.shadow_only)
        self.assertFalse(store.affects_live_trading)
        self.assertFalse(store.affects_paper_trading)
        self.assertFalse(store.modifies_position_size)

    def test_consecutive_losses_alert(self):
        store = ShadowLearningStore(initialization_timestamp=1)
        for i in range(6):
            store = update_shadow_learning_store(store, self.make_outcome(hit_tp=False, idx=i+1))
        alerts = [a.value for a in store.active_alerts]
        self.assertIn("CONSECUTIVE_LOSSES", alerts)

    def test_insights_and_snapshot_contract(self):
        artifacts = run_online_shadow_learning(build_default_trade_outcomes(count=12))
        self.assertGreaterEqual(len(artifacts.insights), 1)
        artifacts.snapshot.validate()
        self.assertTrue(artifacts.snapshot.in_memory_only)
        self.assertTrue(artifacts.snapshot.public_only)

    def test_recalibration_requires_minimum_samples(self):
        few = run_online_shadow_learning(build_default_trade_outcomes(count=10))
        self.assertIsNone(few.recalibration_request)
        many = run_online_shadow_learning(build_default_trade_outcomes(count=36))
        if many.recalibration_request is not None:
            self.assertIsInstance(many.recalibration_request, RecalibrationRequest)
            self.assertFalse(many.recalibration_request.auto_execute)
            self.assertTrue(many.recalibration_request.requires_operator_approval)

    def test_reliability_threshold(self):
        outcomes = tuple(self.make_outcome(hit_tp=True, idx=i+1) for i in range(MIN_RELIABLE_SAMPLES))
        artifacts = run_online_shadow_learning(outcomes)
        belief = artifacts.store.beliefs["TREND_BULL_LONG"]
        self.assertTrue(belief.is_reliable)

    def test_default_smoke_writes_required_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_default_online_shadow_learning(output_dir=Path(tmp), overwrite_output=True, progress=False)
            self.assertTrue(report["r48_6_passed"])
            for filename in [
                "r48_6_shadow_learning_store.json",
                "r48_6_trade_outcomes.csv",
                "r48_6_belief_timeline.csv",
                "r48_6_regime_insights.csv",
                "r48_6_alerts.csv",
                "r48_6_shadow_report.json",
            ]:
                self.assertTrue((Path(tmp) / filename).exists(), filename)
            saved = json.loads((Path(tmp) / "r48_6_shadow_report.json").read_text(encoding="utf-8"))
            self.assertTrue(saved["shadow_only"])
            self.assertFalse(saved["modifies_position_size"])

    def test_default_report_contains_acceptance_fields(self):
        artifacts = run_online_shadow_learning(build_default_trade_outcomes(count=36))
        report = artifacts.report
        self.assertTrue(report["kelly_matches_ema"])
        self.assertTrue(report["ir_formula_correct"])
        self.assertGreaterEqual(report["belief_update_count"], 10)
        self.assertFalse(report["order_created"])
        self.assertFalse(report["sizing_modified"])
        self.assertFalse(report["xgb_retrained"])


if __name__ == "__main__":
    unittest.main()
