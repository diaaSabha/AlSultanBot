import json
import tempfile
import unittest
from pathlib import Path

from research.paper_runtime_start_contract_r56_8 import (
    DEFAULT_APPROVAL_FILE,
    DEFAULT_R56_6_MANIFEST,
    MEMORY_R56,
    OUTPUT_CONTRACT,
    OUTPUT_REPORT,
    run_operator_approval_gate,
    validate_operator_approval,
)


def write_json(path: Path, payload: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def seed_sources(root: Path):
    write_json(root / DEFAULT_R56_6_MANIFEST, {
        "version": "0.45.7.56-r56.6-r1",
        "edge_count": 2,
        "edges": [
            {"edge_id": "EDGE_1", "monitoring_tier": "STANDARD"},
            {"edge_id": "EDGE_2", "monitoring_tier": "STRICT"},
        ],
        "portfolio_kelly_fraction": 0.03259594,
        "max_concurrent_positions": 2,
        "quarter_kelly_applied": True,
    })
    write_json(root / MEMORY_R56 / "r56_7_report.json", {
        "r56_7_passed": True,
        "source_r56_6_passed": True,
        "source_edge_count": 2,
        "standard_monitoring_edge_count": 1,
        "strict_monitoring_edge_count": 1,
        "portfolio_kelly_fraction": 0.03259594,
        "max_concurrent_positions": 2,
        "quarter_kelly_applied": True,
        "operator_approval_required": True,
        "paper_runtime_contract_created": True,
        "paper_start_allowed": False,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "real_credentials_loaded": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_request_created": False,
        "live_trading": False,
    })


def approval_payload():
    return {
        "operator_approval_granted": True,
        "operator_name": "OPERATOR",
        "paper_only_confirmed": True,
        "no_real_credentials_confirmed": True,
        "no_private_endpoints_confirmed": True,
        "no_signed_requests_confirmed": True,
        "no_real_orders_confirmed": True,
        "no_live_trading_confirmed": True,
        "no_autostart_confirmed": True,
        "portfolio_review_accepted": True,
    }


class PaperRuntimeStartContractR568Tests(unittest.TestCase):
    def test_missing_operator_approval_holds_without_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            seed_sources(root)
            rep = run_operator_approval_gate(root=root, overwrite_output=True)
            self.assertTrue(rep["r56_8_passed"])
            self.assertFalse(rep["operator_approval_granted"])
            self.assertFalse(rep["paper_runtime_start_allowed"])
            self.assertFalse(rep["paper_runtime_started"])
            self.assertFalse(rep["paper_runtime_autostart_enabled"])
            self.assertIn("AWAIT_OPERATOR_APPROVAL_ARTIFACT", rep["next_step_allowed"])

    def test_valid_operator_approval_allows_manual_paper_start_contract_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            seed_sources(root)
            write_json(root / DEFAULT_APPROVAL_FILE, approval_payload())
            rep = run_operator_approval_gate(root=root, overwrite_output=True)
            self.assertTrue(rep["operator_approval_granted"])
            self.assertTrue(rep["paper_runtime_start_allowed"])
            self.assertFalse(rep["paper_runtime_started"])
            self.assertFalse(rep["paper_runtime_autostart_enabled"])
            self.assertEqual(rep["next_step_allowed"], "MANUAL_PAPER_RUNTIME_START_REVIEW_ALLOWED")

    def test_invalid_approval_missing_operator_name_is_rejected(self):
        payload = approval_payload()
        payload["operator_name"] = ""
        valid, blockers = validate_operator_approval(payload)
        self.assertFalse(valid)
        self.assertIn("OPERATOR_NAME_MISSING", blockers)

    def test_approval_requires_paper_only_flags(self):
        payload = approval_payload()
        payload["no_real_orders_confirmed"] = False
        valid, blockers = validate_operator_approval(payload)
        self.assertFalse(valid)
        self.assertIn("OPERATOR_APPROVAL_FLAG_MISSING_OR_FALSE:no_real_orders_confirmed", blockers)

    def test_contract_file_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            seed_sources(root)
            rep = run_operator_approval_gate(root=root, overwrite_output=True)
            self.assertTrue((root / OUTPUT_CONTRACT).exists())
            contract = json.loads((root / OUTPUT_CONTRACT).read_text(encoding="utf-8"))
            self.assertEqual(contract["edge_count"], 2)
            self.assertFalse(contract["real_credentials_loaded"])
            self.assertFalse(contract["real_order_request_created"])

    def test_source_r56_7_must_have_passed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            seed_sources(root)
            report_path = root / MEMORY_R56 / "r56_7_report.json"
            report = json.loads(report_path.read_text(encoding="utf-8"))
            report["r56_7_passed"] = False
            write_json(report_path, report)
            rep = run_operator_approval_gate(root=root, overwrite_output=True)
            self.assertFalse(rep["r56_8_passed"])
            self.assertIn("SOURCE_R56_7_FIELD_MISMATCH:r56_7_passed", rep["blocker_summary"])

    def test_no_runtime_or_order_flags_are_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            seed_sources(root)
            write_json(root / DEFAULT_APPROVAL_FILE, approval_payload())
            rep = run_operator_approval_gate(root=root, overwrite_output=True)
            self.assertFalse(rep["real_credentials_loaded"])
            self.assertFalse(rep["api_key_required"])
            self.assertFalse(rep["private_endpoint_used"])
            self.assertFalse(rep["signed_request_used"])
            self.assertFalse(rep["order_endpoint_used"])
            self.assertFalse(rep["paper_order_request_created"])
            self.assertFalse(rep["real_order_request_created"])
            self.assertFalse(rep["live_trading"])

    def test_report_file_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            seed_sources(root)
            run_operator_approval_gate(root=root, overwrite_output=True)
            self.assertTrue((root / OUTPUT_REPORT).exists())
            rep = json.loads((root / OUTPUT_REPORT).read_text(encoding="utf-8"))
            self.assertEqual(rep["version"], "0.45.7.56-r56.8")

    def test_approval_template_is_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            seed_sources(root)
            rep = run_operator_approval_gate(root=root, overwrite_output=True)
            path = root / rep["output_approval_template_path"]
            self.assertTrue(path.exists())
            template = json.loads(path.read_text(encoding="utf-8"))
            self.assertFalse(template["operator_approval_granted"])
            self.assertTrue(template["paper_only_confirmed"])

    def test_source_manifest_missing_blocks_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            seed_sources(root)
            (root / DEFAULT_R56_6_MANIFEST).unlink()
            rep = run_operator_approval_gate(root=root, overwrite_output=True)
            self.assertFalse(rep["r56_8_passed"])
            self.assertIn("SOURCE_R56_6_PORTFOLIO_MANIFEST_MISSING", rep["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
