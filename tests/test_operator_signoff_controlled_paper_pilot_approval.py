
import json
import tempfile
import unittest
from pathlib import Path

from research.operator_signoff_controlled_paper_pilot_approval import (
    VERSION,
    PILOT_LIMITS,
    REQUIRED_OPERATOR_ACKS,
    OperatorSignOffDecision,
    explicit_decision,
    derive_source_r48_7_passed,
    load_source_r48_7,
    run_default_operator_signoff_controlled_paper_pilot_approval,
)


def _seed_r48_7(root: Path):
    out = root / "memory" / "shadow_integration_readiness"
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "r48_7_status": "SHADOW_INTEGRATION_READINESS_COMPLETED",
        "r48_7_decision": "SHADOW_INTEGRATION_READY_FOR_OPERATOR_REVIEW",
        "version": "0.45.7.48-r48.7",
        "pipeline_version": "0.45.7.48",
        "all_layers_passed": True,
        "contract_check_passed": True,
        "data_flow_check_passed": True,
        "governance_check_passed": True,
        "performance_check_passed": True,
        "paper_readiness_check_passed": True,
        "integration_score": 1.0,
        "readiness_level": "EXEMPLARY",
        "advisory_count": 5,
        "blocker_count": 0,
        "operator_recommendation": "PROCEED_TO_PAPER_TRADING",
        "requires_operator_sign_off": True,
        "paper_trading_gate_open": False,
        "next_paper_trading_pilot_allowed": True,
        "order_created": False,
        "sizing_modified": False,
        "xgb_retrained": False,
        "activation_created": False,
        "live_trading": False,
        "r48_7_passed": True,
        "blocker_summary": [],
    }
    (out / "r48_7_integration_advisory_report.json").write_text(json.dumps(report), encoding="utf-8")


class R48_8OperatorSignOffTests(unittest.TestCase):
    def test_pending_mode_creates_package_but_does_not_start_pilot(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _seed_r48_7(root)
            cwd = Path.cwd()
            try:
                import os
                os.chdir(root)
                rep = run_default_operator_signoff_controlled_paper_pilot_approval(overwrite=True)
            finally:
                os.chdir(cwd)
            self.assertEqual(rep.version, VERSION)
            self.assertTrue(rep.source_r48_7_report_loaded)
            self.assertTrue(rep.source_r48_7_passed)
            self.assertTrue(rep.operator_signoff_template_created)
            self.assertFalse(rep.operator_signed_off)
            self.assertEqual(rep.operator_decision, "PENDING")
            self.assertFalse(rep.paper_pilot_approved_now)
            self.assertFalse(rep.paper_pilot_start_allowed)
            self.assertFalse(rep.paper_trading_gate_open)
            self.assertFalse(rep.next_controlled_paper_pilot_start_allowed)
            self.assertTrue(rep.r48_8_passed)
            self.assertEqual(rep.blocker_summary, [])


    def test_source_readiness_derived_without_explicit_pass_field(self):
        report = {
            "r48_7_status": "SHADOW_INTEGRATION_READINESS_COMPLETED",
            "r48_7_decision": "SHADOW_INTEGRATION_READY_FOR_OPERATOR_REVIEW",
            "version": "0.45.7.48-r48.7",
            "all_layers_passed": True,
            "contract_check_passed": True,
            "data_flow_check_passed": True,
            "governance_check_passed": True,
            "performance_check_passed": True,
            "paper_readiness_check_passed": True,
            "integration_score": 1.0,
            "readiness_level": "EXEMPLARY",
            "blocker_count": 0,
            "operator_recommendation": "PROCEED_TO_PAPER_TRADING",
            "requires_operator_sign_off": True,
            "operator_review_required": True,
            "paper_trading_gate_open": False,
            "next_paper_trading_pilot_allowed": True,
            "blocker_summary": [],
        }
        self.assertTrue(derive_source_r48_7_passed(report, []))


    def test_source_readiness_overrides_stale_explicit_false_when_evidence_is_ready(self):
        report = {
            "r48_7_passed": False,
            "r48_7_status": "SHADOW_INTEGRATION_READINESS_COMPLETED",
            "r48_7_decision": "SHADOW_INTEGRATION_READY_FOR_OPERATOR_REVIEW",
            "version": "0.45.7.48-r48.7",
            "all_layers_passed": True,
            "contract_check_passed": True,
            "data_flow_check_passed": True,
            "governance_check_passed": True,
            "performance_check_passed": True,
            "paper_readiness_check_passed": True,
            "integration_score": 1.0,
            "readiness_level": "EXEMPLARY",
            "blocker_count": 0,
            "operator_recommendation": "PROCEED_TO_PAPER_TRADING",
            "requires_operator_sign_off": True,
            "operator_review_required": True,
            "paper_trading_gate_open": False,
            "next_paper_trading_pilot_allowed": True,
            "blocker_summary": [],
        }
        self.assertTrue(derive_source_r48_7_passed(report, []))


    def test_real_world_compact_source_report_from_console_passes(self):
        report = {
            "r48_7_decision": "SHADOW_INTEGRATION_READY_FOR_OPERATOR_REVIEW",
            "readiness_level": "EXEMPLARY",
            "integration_score": 1.0,
            "blocker_count": 0,
            "operator_recommendation": "PROCEED_TO_PAPER_TRADING",
            "requires_operator_sign_off": True,
            "paper_trading_gate_open": False,
            "blocker_summary": [],
        }
        self.assertTrue(derive_source_r48_7_passed(report, []))

    def test_stale_false_source_with_headline_evidence_passes(self):
        report = {
            "r48_7_passed": False,
            "readiness_level": "EXEMPLARY",
            "integration_score": 1.0,
            "blocker_count": 0,
            "operator_recommendation": "PROCEED_TO_PAPER_TRADING",
            "requires_operator_sign_off": True,
            "paper_trading_gate_open": False,
            "blocker_summary": [],
        }
        self.assertTrue(derive_source_r48_7_passed(report, []))

    def test_explicit_operator_approval_validates_acknowledgements(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _seed_r48_7(root)
            cwd = Path.cwd()
            try:
                import os
                os.chdir(root)
                source = load_source_r48_7()
                decision = explicit_decision(source, "OPERATOR_LOCAL", "APPROVED", 10000.0, 4, True)
                decision.validate()
            finally:
                os.chdir(cwd)
            self.assertTrue(decision.paper_trading_pilot_approved)
            self.assertTrue(all(decision.acknowledgements.values()))
            self.assertFalse(decision.live_trading_approved)
            self.assertFalse(decision.auto_approve_allowed)

    def test_approval_rejects_missing_acknowledgement(self):
        bad = OperatorSignOffDecision(
            operator_id="OP",
            review_timestamp="2026-06-01T00:00:00+00:00",
            advisory_report_id="x",
            decision="APPROVED",
            acknowledgements={k: False for k in REQUIRED_OPERATOR_ACKS},
            conditions=(),
            rejection_reason="",
            max_paper_capital_usd=100.0,
            max_paper_positions=1,
            paper_trading_pilot_approved=True,
        )
        with self.assertRaises(ValueError):
            bad.validate()

    def test_approval_rejects_limit_excess(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _seed_r48_7(root)
            cwd = Path.cwd()
            try:
                import os
                os.chdir(root)
                source = load_source_r48_7()
                with self.assertRaises(ValueError):
                    explicit_decision(source, "OP", "APPROVED", 50000.0, 4, True)
            finally:
                os.chdir(cwd)

    def test_no_live_or_real_order_boundaries(self):
        self.assertFalse(PILOT_LIMITS["live_trading_allowed"])
        self.assertFalse(PILOT_LIMITS["real_order_allowed"])
        self.assertFalse(PILOT_LIMITS["order_endpoint_allowed"])
        self.assertFalse(PILOT_LIMITS["private_endpoints_allowed"])
        self.assertFalse(PILOT_LIMITS["signed_requests_allowed"])
        self.assertTrue(PILOT_LIMITS["public_data_only"])

    def test_outputs_exist(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _seed_r48_7(root)
            cwd = Path.cwd()
            try:
                import os
                os.chdir(root)
                rep = run_default_operator_signoff_controlled_paper_pilot_approval(overwrite=True)
            finally:
                os.chdir(cwd)
            out = root / "memory" / "operator_signoff_controlled_paper_pilot"
            self.assertTrue((out / "r48_8_operator_signoff_template.json").exists())
            self.assertTrue((out / "r48_8_operator_signoff_decision.json").exists())
            self.assertTrue((out / "r48_8_paper_pilot_limits.csv").exists())
            self.assertTrue((out / "r48_8_operator_review_checklist.csv").exists())
            self.assertTrue((out / "r48_8_approval_gates.csv").exists())
            self.assertTrue((out / "r48_8_operator_approval_report.json").exists())
            self.assertTrue(rep.r48_8_report_path.endswith("r48_8_operator_approval_report.json"))

    def test_source_with_blocker_does_not_pass(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = root / "memory" / "shadow_integration_readiness"
            out.mkdir(parents=True, exist_ok=True)
            (out / "r48_7_integration_advisory_report.json").write_text(json.dumps({"r48_7_passed": False, "blocker_count": 1, "requires_operator_sign_off": True, "paper_trading_gate_open": False, "blocker_summary": ["X"]}), encoding="utf-8")
            cwd = Path.cwd()
            try:
                import os
                os.chdir(root)
                rep = run_default_operator_signoff_controlled_paper_pilot_approval(overwrite=True)
            finally:
                os.chdir(cwd)
            self.assertFalse(rep.source_r48_7_passed)
            self.assertFalse(rep.r48_8_passed)
            self.assertIn("SOURCE_R48_7_NOT_READY", rep.blocker_summary)

    def test_cli_approval_mode_still_does_not_start_runtime(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _seed_r48_7(root)
            cwd = Path.cwd()
            try:
                import os
                os.chdir(root)
                rep = run_default_operator_signoff_controlled_paper_pilot_approval(overwrite=True, operator_id="OP", decision="APPROVED", acknowledge_all=True, max_paper_capital_usd=1000.0, max_paper_positions=2)
            finally:
                os.chdir(cwd)
            self.assertTrue(rep.operator_signed_off)
            self.assertTrue(rep.paper_pilot_approved_now)
            self.assertFalse(rep.paper_pilot_start_allowed)
            self.assertFalse(rep.paper_trading_gate_open)
            self.assertTrue(rep.next_controlled_paper_pilot_start_allowed)
            self.assertTrue(rep.r48_8_passed)


if __name__ == "__main__":
    unittest.main()
