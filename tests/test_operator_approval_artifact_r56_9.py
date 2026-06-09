import json
import tempfile
import unittest
from pathlib import Path

from research.operator_approval_artifact_r56_9 import (
    APPROVAL_ARTIFACT,
    APPROVAL_CHECKLIST,
    APPROVAL_SIGNATURE,
    APPROVAL_TEMPLATE,
    DASHBOARD_STATUS,
    MANUAL_START_CONTRACT,
    MANUAL_START_READINESS,
    PORTFOLIO_MANIFEST,
    REPORT_PATH,
    run_operator_approval_artifact_r56_9,
    validate_operator_approval_artifact,
)


class OperatorApprovalArtifactR569Tests(unittest.TestCase):
    def _root(self):
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        (root / PORTFOLIO_MANIFEST).parent.mkdir(parents=True, exist_ok=True)
        (root / PORTFOLIO_MANIFEST).write_text(json.dumps({
            "version": "0.45.7.56-r56.6-r1",
            "edge_count": 2,
            "portfolio_kelly_fraction": 0.03259594,
            "max_concurrent_positions": 2,
            "quarter_kelly_applied": True,
            "edges": [
                {"edge_id": "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT", "monitoring_tier": "STANDARD"},
                {"edge_id": "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT", "monitoring_tier": "STRICT"},
            ],
        }), encoding="utf-8")
        r56_7_dir = root / "memory/paper_trading_portfolio_activation_review_r56_7"
        r56_7_dir.mkdir(parents=True, exist_ok=True)
        (r56_7_dir / "r56_7_report.json").write_text(json.dumps({"r56_7_passed": True}), encoding="utf-8")
        r56_8_dir = root / "memory/paper_runtime_start_contract_r56_8"
        r56_8_dir.mkdir(parents=True, exist_ok=True)
        (r56_8_dir / "r56_8_report.json").write_text(json.dumps({"r56_8_passed": True}), encoding="utf-8")
        return tmp, root

    def test_default_run_waits_for_approval_artifact(self):
        tmp, root = self._root()
        with tmp:
            report = run_operator_approval_artifact_r56_9(root=root, overwrite_output=True)
            self.assertTrue(report["r56_9_passed"])
            self.assertFalse(report["operator_approval_artifact_loaded"])
            self.assertFalse(report["operator_approval_valid"])
            self.assertFalse(report["paper_runtime_manual_start_allowed"])
            self.assertFalse(report["paper_runtime_started"])
            self.assertFalse(report["paper_runtime_autostart_enabled"])
            self.assertEqual(report["next_step_allowed"], "AWAIT_OPERATOR_APPROVAL_ARTIFACT")
            self.assertTrue((root / APPROVAL_TEMPLATE).exists())
            self.assertTrue((root / APPROVAL_CHECKLIST).exists())
            self.assertTrue((root / MANUAL_START_CONTRACT).exists())
            self.assertTrue((root / MANUAL_START_READINESS).exists())
            self.assertTrue((root / REPORT_PATH).exists())
            self.assertTrue((root / DASHBOARD_STATUS).exists())

    def test_issue_operator_approval_creates_valid_manual_start_readiness(self):
        tmp, root = self._root()
        with tmp:
            report = run_operator_approval_artifact_r56_9(
                root=root,
                overwrite_output=True,
                issue_operator_approval=True,
                operator_name="Diaa Sabha",
                approval_id="R56-9-TEST-APPROVAL",
            )
            self.assertTrue(report["operator_approval_artifact_issued"])
            self.assertTrue(report["operator_approval_valid"])
            self.assertTrue(report["paper_runtime_manual_start_allowed"])
            self.assertTrue(report["paper_runtime_manual_start_ready"])
            self.assertFalse(report["paper_runtime_started"])
            self.assertFalse(report["paper_runtime_autostart_enabled"])
            self.assertFalse(report["real_credentials_loaded"])
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["live_trading"])
            artifact = json.loads((root / APPROVAL_ARTIFACT).read_text(encoding="utf-8"))
            self.assertEqual(artifact["approval_signature"], APPROVAL_SIGNATURE)
            self.assertEqual(artifact["operator_name"], "Diaa Sabha")
            contract = json.loads((root / MANUAL_START_CONTRACT).read_text(encoding="utf-8"))
            self.assertTrue(contract["paper_runtime_manual_start_allowed"])
            self.assertFalse(contract["paper_runtime_started"])
            self.assertFalse(contract["network_used"])
            dashboard = json.loads((root / DASHBOARD_STATUS).read_text(encoding="utf-8"))
            self.assertTrue(dashboard["paper_runtime_manual_start_ready"])

    def test_existing_invalid_artifact_is_rejected(self):
        tmp, root = self._root()
        with tmp:
            (root / APPROVAL_ARTIFACT).parent.mkdir(parents=True, exist_ok=True)
            (root / APPROVAL_ARTIFACT).write_text(json.dumps({
                "version": "bad",
                "approval_scope": "REAL_TRADING",
                "approval_signature": "BAD",
                "operator_name": "",
                "paper_only": False,
                "no_real_credentials": False,
                "no_real_orders": False,
                "no_auto_start": False,
                "manual_start_required": False,
                "approved_edge_count": 99,
                "artifact_hash": "bad",
            }), encoding="utf-8")
            report = run_operator_approval_artifact_r56_9(root=root, overwrite_output=True)
            self.assertTrue(report["operator_approval_artifact_loaded"])
            self.assertFalse(report["operator_approval_valid"])
            self.assertFalse(report["paper_runtime_manual_start_allowed"])
            readiness = json.loads((root / MANUAL_START_READINESS).read_text(encoding="utf-8"))
            self.assertGreater(len(readiness["validation_failures"]), 1)

    def test_validation_rejects_tampered_hash(self):
        tmp, root = self._root()
        with tmp:
            run_operator_approval_artifact_r56_9(root=root, issue_operator_approval=True)
            artifact = json.loads((root / APPROVAL_ARTIFACT).read_text(encoding="utf-8"))
            manifest = json.loads((root / PORTFOLIO_MANIFEST).read_text(encoding="utf-8"))
            artifact["operator_name"] = "Tampered"
            failures = validate_operator_approval_artifact(artifact, manifest)
            self.assertIn("APPROVAL_HASH_INVALID", failures)

    def test_report_never_starts_runtime_or_orders(self):
        tmp, root = self._root()
        with tmp:
            report = run_operator_approval_artifact_r56_9(root=root, issue_operator_approval=True)
            forbidden_true_fields = [
                "paper_runtime_started", "paper_runtime_autostart_enabled", "real_credentials_loaded",
                "api_key_required", "private_endpoint_used", "signed_request_used", "order_endpoint_used",
                "paper_order_request_created", "real_order_request_created", "real_order_submitted",
                "live_trading", "network_used", "runtime_publish_allowed", "config_write_allowed",
            ]
            for key in forbidden_true_fields:
                self.assertFalse(report[key], key)


if __name__ == "__main__":
    unittest.main()
