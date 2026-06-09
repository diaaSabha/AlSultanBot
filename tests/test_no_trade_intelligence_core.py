import json
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path

from research.no_trade_intelligence_core import (
    EdgeAssessment,
    NoTradeAnalytics,
    NoTradeReason,
    Position,
    check_directional_alignment,
    compute_drawdown_scalar,
    decision_to_dict,
    evaluate_no_trade_decision,
    get_session_multiplier,
)
from data.no_trade_intelligence_r48_smoke import run_default_no_trade_intelligence_core


@dataclass(frozen=True)
class Regime:
    state: str
    confidence: float
    state_4h: str = "TREND_BULL"
    state_1h: str = "TREND_BULL"
    state_15m: str = "TREND_BULL"
    mtf_agreement_score: float = 1.0


@dataclass(frozen=True)
class Drift:
    severity: str
    primary_drifted_feature: str | None = None
    reference_available: bool = True


GOOD_EDGE = EdgeAssessment(0.05, 0.05, 0.55, 1.2, 0.55)


class NoTradeIntelligenceCoreTests(unittest.TestCase):
    def test_regime_gate_blocks_chaos(self):
        decision = evaluate_no_trade_decision(
            symbol="BTCUSDT",
            proposed_direction="LONG",
            regime_snapshot=Regime("CHAOS", 0.9, "CHAOS", "CHAOS", "CHAOS"),
            drift_snapshot=Drift("NONE"),
            edge_assessment=GOOD_EDGE,
        )
        self.assertFalse(decision.trade_allowed)
        self.assertEqual(decision.primary_reason, NoTradeReason.CHAOS_REGIME)
        self.assertEqual(decision.blocking_layer, "regime")

    def test_regime_confidence_blocks_low_confidence(self):
        decision = evaluate_no_trade_decision(
            symbol="BTCUSDT",
            proposed_direction="LONG",
            regime_snapshot=Regime("RANGE", 0.40, "RANGE", "RANGE", "RANGE"),
            drift_snapshot=Drift("NONE"),
            edge_assessment=GOOD_EDGE,
        )
        self.assertFalse(decision.trade_allowed)
        self.assertEqual(decision.primary_reason, NoTradeReason.LOW_REGIME_CONFIDENCE)

    def test_drift_gate_blocks_severe_log_returns(self):
        decision = evaluate_no_trade_decision(
            symbol="BTCUSDT",
            proposed_direction="LONG",
            regime_snapshot=Regime("TREND_BULL", 0.8),
            drift_snapshot=Drift("SEVERE", "log_returns"),
            edge_assessment=GOOD_EDGE,
        )
        self.assertFalse(decision.trade_allowed)
        self.assertEqual(decision.primary_reason, NoTradeReason.SEVERE_DRIFT_MODEL_INVALID)
        self.assertEqual(decision.blocking_layer, "drift")

    def test_mild_volume_drift_reduces_without_blocking(self):
        decision = evaluate_no_trade_decision(
            symbol="BNBUSDT",
            proposed_direction="LONG",
            regime_snapshot=Regime("TREND_BULL", 0.8),
            drift_snapshot=Drift("MILD", "volume_zscore"),
            edge_assessment=GOOD_EDGE,
            utc_hour=13,
        )
        self.assertTrue(decision.trade_allowed)
        self.assertLess(decision.size_multiplier, 1.0)
        self.assertIn("MILD_DRIFT_HALF_SIZE", decision.all_reasons)

    def test_direction_against_4h_blocks(self):
        decision = evaluate_no_trade_decision(
            symbol="ADAUSDT",
            proposed_direction="SHORT",
            regime_snapshot=Regime("TREND_BULL", 0.8, "TREND_BULL", "TREND_BULL", "TREND_BULL"),
            drift_snapshot=Drift("NONE"),
            edge_assessment=GOOD_EDGE,
        )
        self.assertFalse(decision.trade_allowed)
        self.assertEqual(decision.primary_reason, NoTradeReason.DIRECTION_AGAINST_4H)

    def test_edge_gate_blocks_non_positive_kelly(self):
        weak_edge = EdgeAssessment(0.0, 0.05, 0.55, 1.2, 0.55)
        decision = evaluate_no_trade_decision(
            symbol="DOGEUSDT",
            proposed_direction="LONG",
            regime_snapshot=Regime("RANGE", 0.7, "RANGE", "RANGE", "RANGE"),
            drift_snapshot=Drift("NONE"),
            edge_assessment=weak_edge,
        )
        self.assertFalse(decision.trade_allowed)
        self.assertEqual(decision.primary_reason, NoTradeReason.KELLY_NON_POSITIVE)

    def test_portfolio_limit_blocks_max_positions(self):
        positions = [
            Position("BTCUSDT", 5, "TREND_BULL"),
            Position("ETHUSDT", 5, "TREND_BULL"),
            Position("BNBUSDT", 5, "RANGE"),
            Position("XRPUSDT", 5, "RANGE"),
        ]
        decision = evaluate_no_trade_decision(
            symbol="LINKUSDT",
            proposed_direction="LONG",
            regime_snapshot=Regime("TREND_BULL", 0.8),
            drift_snapshot=Drift("NONE"),
            edge_assessment=GOOD_EDGE,
            open_positions=positions,
            proposed_risk_usd=5,
        )
        self.assertFalse(decision.trade_allowed)
        self.assertEqual(decision.primary_reason, NoTradeReason.MAX_CONCURRENT_POSITIONS)

    def test_drawdown_and_consecutive_loss_rules(self):
        mult, msg = compute_drawdown_scalar(790.0, 1000.0, 2)
        self.assertEqual(mult, 0.0)
        self.assertIn("HALT", msg)
        mult2, msg2 = compute_drawdown_scalar(950.0, 1000.0, 5)
        self.assertEqual(mult2, 0.5)
        self.assertIn("CONSEC_5", msg2)

    def test_session_dead_zone_blocks(self):
        decision = evaluate_no_trade_decision(
            symbol="SOLUSDT",
            proposed_direction="LONG",
            regime_snapshot=Regime("TREND_BULL", 0.8),
            drift_snapshot=Drift("NONE"),
            edge_assessment=GOOD_EDGE,
            utc_hour=21,
        )
        self.assertFalse(decision.trade_allowed)
        self.assertEqual(decision.primary_reason, NoTradeReason.DEAD_ZONE_SESSION)
        self.assertEqual(get_session_multiplier("BTCUSDT", 21), 0.5)

    def test_full_pass_returns_trade_allowed_with_multiplier(self):
        decision = evaluate_no_trade_decision(
            symbol="BTCUSDT",
            proposed_direction="LONG",
            regime_snapshot=Regime("TREND_BULL", 0.8),
            drift_snapshot=Drift("NONE"),
            edge_assessment=GOOD_EDGE,
            utc_hour=13,
        )
        self.assertTrue(decision.trade_allowed)
        self.assertGreaterEqual(decision.size_multiplier, 1.0)
        self.assertEqual(decision.blocking_layer, "none")
        data = decision_to_dict(decision)
        self.assertTrue(data["trade_allowed"])

    def test_directional_alignment_helper(self):
        ok, msg = check_directional_alignment("LONG", "TREND_BULL", "TREND_BULL", "RANGE")
        self.assertTrue(ok)
        bad, reason = check_directional_alignment("LONG", "TREND_BEAR", "TREND_BULL", "TREND_BULL")
        self.assertFalse(bad)
        self.assertEqual(reason, "LONG_AGAINST_4H_TREND_BEAR")

    def test_analytics_tracks_reasons_and_layers(self):
        analytics = NoTradeAnalytics()
        decision = evaluate_no_trade_decision(
            symbol="BTCUSDT",
            proposed_direction="LONG",
            regime_snapshot=Regime("CHAOS", 0.9, "CHAOS", "CHAOS", "CHAOS"),
            drift_snapshot=Drift("NONE"),
            edge_assessment=GOOD_EDGE,
        )
        analytics.update(decision, outcome=-0.2)
        insights = analytics.get_insights()
        self.assertEqual(insights["top_no_trade_reason"], "CHAOS_REGIME")
        self.assertEqual(insights["top_blocking_layer"], "regime")
        self.assertEqual(insights["total_evaluations"], 1)

    def test_smoke_report_writes_outputs_when_source_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            cwd = Path(tmp)
            source_dir = cwd / "memory" / "feature_drift_detector"
            source_dir.mkdir(parents=True)
            (source_dir / "r48_2_drift_detector_report.json").write_text(
                json.dumps({"r48_2_passed": True, "next_no_trade_intelligence_allowed": True}),
                encoding="utf-8",
            )
            old_cwd = Path.cwd()
            try:
                import os
                os.chdir(cwd)
                report = run_default_no_trade_intelligence_core(cwd / "out", overwrite=True, progress=False)
            finally:
                os.chdir(old_cwd)
            self.assertTrue(report["r48_3_passed"])
            self.assertTrue(report["reason_taxonomy_coverage_passed"])
            self.assertTrue((cwd / "out" / "r48_3_no_trade_decisions.csv").exists())
            self.assertTrue((cwd / "out" / "r48_3_reason_summary.csv").exists())
            self.assertTrue((cwd / "out" / "r48_3_layer_summary.csv").exists())
            self.assertTrue((cwd / "out" / "r48_3_no_trade_analytics.json").exists())


if __name__ == "__main__":
    unittest.main()
