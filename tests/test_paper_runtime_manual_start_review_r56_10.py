from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.paper_runtime_manual_start_review_r56_10 import (
    R56_10_BOOTSTRAP_CONTRACT,
    R56_10_DASHBOARD_STATUS,
    R56_10_REPORT,
    run_paper_runtime_manual_start_review,
)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


class R56ManualStartReviewTests(unittest.TestCase):
    def make_ready_sources(self, root: Path) -> None:
        write_json(root / "r56_6_portfolio_manifest.json", {
            "edge_count": 2,
            "portfolio_kelly_fraction": 0.03259594,
            "max_concurrent_positions": 2,
            "quarter_kelly_applied": True,
        })
        write_json(root / "r56_7_report.json", {"r56_7_passed": True})
        write_json(root / "r56_8_report.json", {"r56_8_passed": True})
        write_json(root / "r56_9_report.json", {
            "r56_9_passed": True,
            "operator_approval_granted": True,
            "operator_approval_valid": True,
            "paper_runtime_manual_start_ready": True,
            "paper_runtime_manual_start_allowed": True,
            "paper_runtime_started": False,
            "paper_runtime_autostart_enabled": False,
            "paper_only": True,
            "real_credentials_loaded": False,
            "api_key_required": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
            "network_used": False,
            "portfolio_kelly_fraction": 0.03259594,
            "max_concurrent_positions": 2,
            "quarter_kelly_applied": True,
        })
        write_json(root / "r56_9_operator_approval_artifact.json", {
            "operator_name": "Diaa Sabha",
            "operator_approval_granted": True,
            "operator_approval_valid": True,
            "paper_only": True,
        })
        write_json(root / "r56_9_manual_start_readiness_report.json", {
            "paper_runtime_manual_start_ready": True,
            "paper_runtime_manual_start_allowed": True,
        })
        write_json(root / "r56_9_dashboard_status.json", {"manual_start_ready": True})

    def test_ready_sources_create_bootstrap_without_starting_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "memory" / "auto_edge_discovery_engine_r56"
            self.make_ready_sources(root)
            report = run_paper_runtime_manual_start_review(input_dir=root, output_dir=root, overwrite_output=True)
            self.assertTrue(report["r56_10_passed"])
            self.assertTrue(report["local_read_only_paper_runner_bootstrap_ready"])
            self.assertFalse(report["paper_runtime_started"])
            self.assertFalse(report["paper_runtime_autostart_enabled"])
            self.assertFalse(report["runner_execution_started"])
            self.assertFalse(report["real_credentials_loaded"])
            self.assertFalse(report["paper_order_request_created"])
            self.assertTrue((root / R56_10_BOOTSTRAP_CONTRACT).exists())
            self.assertTrue((root / R56_10_REPORT).exists())

    def test_missing_operator_approval_holds_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "memory" / "auto_edge_discovery_engine_r56"
            root.mkdir(parents=True)
            write_json(root / "r56_6_portfolio_manifest.json", {"edge_count": 2})
            write_json(root / "r56_7_report.json", {"r56_7_passed": True})
            write_json(root / "r56_8_report.json", {"r56_8_passed": True})
            write_json(root / "r56_9_report.json", {"r56_9_passed": True, "operator_approval_valid": False})
            report = run_paper_runtime_manual_start_review(input_dir=root, output_dir=root, overwrite_output=True)
            self.assertFalse(report["r56_10_passed"])
            self.assertIn("OPERATOR_APPROVAL_ARTIFACT_LOADED", report["blocker_summary"])
            self.assertFalse(report["local_read_only_paper_runner_bootstrap_ready"])
            self.assertFalse(report["paper_runtime_started"])

    def test_r56_9_validated_sources_bridge_missing_direct_r56_7_r56_8_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "memory" / "auto_edge_discovery_engine_r56"
            root.mkdir(parents=True)
            write_json(root / "r56_6_portfolio_manifest.json", {"edge_count": 2, "portfolio_kelly_fraction": 0.03259594})
            write_json(root / "r56_9_report.json", {
                "r56_9_passed": True,
                "source_r56_7_activation_review_loaded": True,
                "source_r56_7_passed": True,
                "source_r56_8_start_contract_loaded": True,
                "source_r56_8_passed": True,
                "operator_approval_granted": True,
                "operator_approval_valid": True,
                "paper_runtime_manual_start_ready": True,
                "paper_runtime_manual_start_allowed": True,
                "paper_runtime_started": False,
                "paper_runtime_autostart_enabled": False,
                "paper_only": True,
                "real_credentials_loaded": False,
                "private_endpoint_used": False,
                "signed_request_used": False,
                "order_endpoint_used": False,
                "paper_order_request_created": False,
                "real_order_request_created": False,
                "real_order_submitted": False,
                "live_trading": False,
                "network_used": False,
            })
            write_json(root / "r56_9_operator_approval_artifact.json", {
                "operator_name": "Diaa Sabha",
                "operator_approval_granted": True,
                "operator_approval_valid": True,
                "paper_only": True,
            })
            write_json(root / "r56_9_manual_start_readiness_report.json", {
                "paper_runtime_manual_start_ready": True,
                "paper_runtime_manual_start_allowed": True,
            })
            report = run_paper_runtime_manual_start_review(input_dir=root, output_dir=root, overwrite_output=True)
            self.assertTrue(report["r56_10_passed"])
            self.assertTrue(report["source_r56_7_activation_review_loaded"])
            self.assertFalse(report["source_r56_7_direct_report_loaded"])
            self.assertTrue(report["source_r56_8_start_contract_loaded"])
            self.assertFalse(report["source_r56_8_direct_report_loaded"])
            self.assertEqual(report["blocker_summary"], [])

    def test_runtime_boundary_flags_remain_false_even_when_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "memory" / "auto_edge_discovery_engine_r56"
            self.make_ready_sources(root)
            report = run_paper_runtime_manual_start_review(input_dir=root, output_dir=root, overwrite_output=True)
            for key in [
                "real_credentials_loaded",
                "api_key_required",
                "private_endpoint_used",
                "signed_request_used",
                "order_endpoint_used",
                "paper_order_request_created",
                "real_order_request_created",
                "real_order_submitted",
                "live_trading",
                "network_used",
                "runtime_publish_allowed",
                "config_write_allowed",
            ]:
                self.assertFalse(report[key], key)

    def test_dashboard_status_is_written_for_live_dashboard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "memory" / "auto_edge_discovery_engine_r56"
            self.make_ready_sources(root)
            run_paper_runtime_manual_start_review(input_dir=root, output_dir=root, overwrite_output=True)
            status = json.loads((root / R56_10_DASHBOARD_STATUS).read_text(encoding="utf-8"))
            self.assertTrue(status["operator_approval_valid"])
            self.assertTrue(status["manual_start_review_passed"])
            self.assertTrue(status["local_read_only_paper_runner_bootstrap_ready"])
            self.assertFalse(status["paper_runtime_started"])
            self.assertFalse(status["paper_runtime_autostart_enabled"])

    def test_overwrite_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "memory" / "auto_edge_discovery_engine_r56"
            self.make_ready_sources(root)
            run_paper_runtime_manual_start_review(input_dir=root, output_dir=root, overwrite_output=True)
            with self.assertRaises(FileExistsError):
                run_paper_runtime_manual_start_review(input_dir=root, output_dir=root, overwrite_output=False)


if __name__ == "__main__":
    unittest.main()
