
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.shadow_integration_readiness_advisory_bridge import (
    Advisory,
    EXPECTED_ADVISORIES,
    EXPECTED_LAYERS,
    IntegrationCheck,
    OperatorSignOff,
    PipelineLayerStatus,
    build_integration_advisory_report,
    check_contract_compatibility,
    check_data_flow_integrity,
    check_paper_trading_readiness,
    compute_integration_score,
    run_default_shadow_integration_readiness,
)


def _write_report(root: Path, rel: str, payload: dict) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _seed_reports(root: Path) -> None:
    _write_report(root, "memory/dynamic_regime_classifier_state_stability/r48_1_regime_classifier_report.json", {
        "version": "0.45.7.48-r48.1-r1", "r48_1_passed": True, "r48_1_decision": "DYNAMIC_REGIME_CLASSIFIER_READY_FOR_FEATURE_DRIFT_REVIEW", "avg_confidence": 0.87392, "avg_flip_rate": 3.04
    })
    _write_report(root, "memory/feature_drift_detector/r48_2_drift_detector_report.json", {
        "version": "0.45.7.48-r48.2-r1", "r48_2_passed": True, "r48_2_decision": "FEATURE_DRIFT_DETECTOR_READY_FOR_NO_TRADE_INTELLIGENCE_REVIEW", "reference_build_coverage_percent": 100.0, "severe_symbol_percent": 22.222222, "symbol_decision_scope": "CURRENT_REGIME_ONLY"
    })
    _write_report(root, "memory/no_trade_intelligence_core/r48_3_no_trade_intelligence_report.json", {
        "version": "0.45.7.48-r48.3", "r48_3_passed": True, "r48_3_decision": "NO_TRADE_INTELLIGENCE_READY_FOR_ADAPTIVE_ENTRY_MTF_REVIEW", "no_trade_rate_percent": 80.0, "reason_taxonomy_coverage_passed": True, "gate_layer_coverage_passed": True
    })
    _write_report(root, "memory/adaptive_entry_intelligence_mtf/r48_4_adaptive_entry_intelligence_report.json", {
        "version": "0.45.7.48-r48.4-r1", "r48_4_passed": True, "r48_4_decision": "ADAPTIVE_ENTRY_INTELLIGENCE_READY_FOR_XGBOOST_PROBABILITY_GATE_REVIEW", "avg_rr_tp1": 2.48, "wf_windows_passed": 4, "wf_window_count": 6, "real_walk_forward_used": True, "wf_formula_proxy_used": False
    })
    _write_report(root, "memory/xgboost_probability_gate/r48_5_xgb_report.json", {
        "version": "0.45.7.48-r48.5", "r48_5_passed": True, "r48_5_decision": "XGBOOST_PROBABILITY_GATE_READY_FOR_ONLINE_SHADOW_LEARNING_REVIEW", "avg_oos_accuracy": 0.818, "avg_oos_logloss": 0.408, "no_temporal_leakage": True, "calibration_applied": True, "order_created": False, "sizing_created": False, "activation_created": False, "live_trading": False
    })
    _write_report(root, "memory/online_shadow_learning/r48_6_shadow_report.json", {
        "version": "0.45.7.48-r48.6", "r48_6_passed": True, "r48_6_decision": "ONLINE_SHADOW_LEARNING_READY_FOR_SHADOW_INTEGRATION_REVIEW", "shadow_only": True, "modifies_position_size": False, "information_ratio": 0.234884755, "overall_win_rate": 0.638888889, "overall_kelly": 0.234519634, "recalibration_needed": True, "recalibration_urgency": "SCHEDULED", "active_alert_count": 0, "order_created": False, "sizing_modified": False, "xgb_retrained": False, "live_trading": False
    })


class R48ShadowIntegrationReadinessTests(unittest.TestCase):
    def test_contract_compatibility_passes(self):
        check = check_contract_compatibility()
        self.assertTrue(check.passed)
        self.assertEqual(check.blocker_count, 0)

    def test_data_flow_dry_run_passes_and_stays_non_publishable(self):
        check = check_data_flow_integrity()
        self.assertTrue(check.passed)
        self.assertEqual(check.details["steps_completed"], 6)

    def test_paper_readiness_requires_operator(self):
        check = check_paper_trading_readiness()
        self.assertTrue(check.passed)
        self.assertIn("OPERATOR_SIGN_OFF_REQUIRED", check.advisories)

    def test_operator_signoff_cannot_auto_approve_or_live(self):
        bad = OperatorSignOff(
            operator_id="diaa", review_timestamp="2026-06-01T00:00:00Z", advisory_report_id="R48_7_X",
            reviewed_all_advisories=True, reviewed_all_checks=True, acknowledged_limitations=True,
            decision="APPROVED", conditions=[], rejection_reason="", paper_trading_pilot_approved=True,
            max_paper_capital=1000.0, max_paper_positions=4, live_trading_approved=True, auto_approve_allowed=False,
        )
        with self.assertRaises(ValueError):
            bad.validate()

    def test_expected_advisories_are_non_blocking(self):
        self.assertGreaterEqual(len(EXPECTED_ADVISORIES), 4)
        self.assertTrue(all(not a.blocking for a in EXPECTED_ADVISORIES))

    def test_score_reaches_ready_for_seeded_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_reports(root)
            report = build_integration_advisory_report(root)
            self.assertTrue(report.all_layers_passed)
            self.assertEqual(report.blockers, [])
            self.assertGreaterEqual(report.integration_score, 0.95)
            self.assertEqual(report.readiness_level, "EXEMPLARY")
            self.assertFalse(report.paper_trading_gate_open)
            self.assertTrue(report.requires_operator_sign_off)

    def test_smoke_outputs_required_files_and_gate_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_reports(root)
            old = Path.cwd()
            try:
                import os
                os.chdir(root)
                out = run_default_shadow_integration_readiness(output_dir=Path("memory/shadow_integration_readiness"), overwrite_output=True)
            finally:
                os.chdir(old)
            self.assertTrue(out["r48_7_passed"])
            self.assertTrue(out["next_paper_trading_pilot_allowed"])
            self.assertFalse(out["paper_trading_gate_open"])
            self.assertFalse(out["order_created"])
            self.assertFalse(out["sizing_modified"])
            self.assertFalse(out["xgb_retrained"])
            self.assertFalse(out["activation_created"])
            self.assertFalse(out["live_trading"])
            for name in [
                "r48_7_layer_status.csv", "r48_7_integration_checks.csv", "r48_7_advisories.csv",
                "r48_7_paper_readiness_checklist.csv", "r48_7_integration_advisory_report.json",
            ]:
                self.assertTrue((root / "memory/shadow_integration_readiness" / name).exists())

    def test_missing_report_creates_blocker(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = build_integration_advisory_report(Path(tmp))
            self.assertFalse(report.all_layers_passed)
            self.assertTrue(any(b.startswith("MISSING_LAYER_REPORT") for b in report.blockers))
            self.assertEqual(report.readiness_level, "CONDITIONAL")  # contracts/data/safety still pass

    def test_expected_layers_include_pipeline(self):
        self.assertIn("r48.1_dynamic_regime_classifier", EXPECTED_LAYERS)
        self.assertIn("r48.6_online_shadow_learning", EXPECTED_LAYERS)

if __name__ == "__main__":
    unittest.main()
