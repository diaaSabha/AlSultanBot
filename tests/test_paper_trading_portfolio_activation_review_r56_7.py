from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.paper_trading_portfolio_activation_review_r56_7 import (
    OUTPUT_EDGE_REVIEW,
    OUTPUT_OPERATOR_CHECKLIST,
    OUTPUT_READINESS_MANIFEST,
    OUTPUT_REPORT,
    OUTPUT_RUNTIME_CONTRACT_HELD,
    SOURCE_R56_6_MANIFEST,
    SOURCE_R56_6_POLICY_DIR,
    SOURCE_R56_6_REPORT,
    run_paper_trading_portfolio_activation_review,
)


class PaperTradingPortfolioActivationReviewR567Tests(unittest.TestCase):
    def _write_source(self, root: Path) -> None:
        manifest_path = root / SOURCE_R56_6_MANIFEST
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest = {
            "version": "0.45.7.56-r56.6-r1",
            "edge_count": 2,
            "portfolio_kelly_fraction": 0.03259594,
            "quarter_kelly_applied": True,
            "max_concurrent_positions": 2,
            "edges": [
                {
                    "edge_id": "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT",
                    "source": "r55.4",
                    "direction": "SHORT",
                    "mechanism": "LIQUIDATION_CASCADE",
                    "edge_origin": "DOMAIN_HYPOTHESIS",
                    "monitoring_tier": "STANDARD",
                    "oos_win_rate": 0.52406417,
                    "oos_avg_net_r": 0.02912672,
                    "oos_profit_factor": 1.05245987,
                    "oos_sample_count": 187,
                    "quarter_kelly_fraction": 0.006,
                },
                {
                    "edge_id": "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT",
                    "source": "r56.5",
                    "direction": "SHORT",
                    "mechanism": "FUNDING_RATE_REVERSION",
                    "edge_origin": "AUTOMATED_SEARCH_CONFIRMED",
                    "monitoring_tier": "STRICT",
                    "oos_win_rate": 0.549,
                    "oos_avg_net_r": 0.1007,
                    "oos_profit_factor": 1.2,
                    "oos_sample_count": 328,
                    "quarter_kelly_fraction": 0.025,
                },
            ],
        }
        with manifest_path.open("w", encoding="utf-8") as f:
            json.dump(manifest, f)
        with (root / SOURCE_R56_6_REPORT).open("w", encoding="utf-8") as f:
            json.dump({"r56_6_passed": True}, f)
        policy_dir = root / SOURCE_R56_6_POLICY_DIR
        policy_dir.mkdir(parents=True, exist_ok=True)
        for edge in manifest["edges"]:
            with (policy_dir / f"edge_policy_{edge['edge_id']}.json").open("w", encoding="utf-8") as f:
                json.dump({"edge_id": edge["edge_id"], "direction": edge["direction"]}, f)

    def test_successful_review_requires_operator_approval_but_no_autostart(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root)
            report = run_paper_trading_portfolio_activation_review(root, overwrite_output=True)
            self.assertTrue(report["r56_7_passed"])
            self.assertEqual(report["next_step_allowed"], "OPERATOR_APPROVAL_REQUIRED_BEFORE_PAPER_RUNTIME_START")
            self.assertTrue(report["operator_approval_required"])
            self.assertFalse(report["operator_approval_granted"])
            self.assertFalse(report["paper_start_allowed"])
            self.assertFalse(report["paper_runtime_autostart_enabled"])

    def test_standard_and_strict_monitoring_are_both_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root)
            report = run_paper_trading_portfolio_activation_review(root, overwrite_output=True)
            self.assertEqual(report["standard_monitoring_edge_count"], 1)
            self.assertEqual(report["strict_monitoring_edge_count"], 1)

    def test_missing_manifest_blocks_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_paper_trading_portfolio_activation_review(root, overwrite_output=True)
            self.assertFalse(report["r56_7_passed"])
            self.assertIn("SOURCE_R56_6_PORTFOLIO_MANIFEST_MISSING", report["blocker_summary"])

    def test_runtime_contract_is_held_pending_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root)
            run_paper_trading_portfolio_activation_review(root, overwrite_output=True)
            contract_path = root / OUTPUT_RUNTIME_CONTRACT_HELD
            with contract_path.open("r", encoding="utf-8") as f:
                contract = json.load(f)
            self.assertEqual(contract["contract_status"], "HELD_PENDING_EXPLICIT_OPERATOR_APPROVAL")
            self.assertFalse(contract["paper_runtime_started"])
            self.assertFalse(contract["paper_runtime_autostart_enabled"])
            self.assertFalse(contract["paper_start_allowed"])

    def test_operator_checklist_created_with_unchecked_items(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root)
            run_paper_trading_portfolio_activation_review(root, overwrite_output=True)
            with (root / OUTPUT_OPERATOR_CHECKLIST).open("r", encoding="utf-8") as f:
                checklist = json.load(f)
            self.assertTrue(checklist["operator_approval_required"])
            self.assertFalse(checklist["operator_approval_granted"])
            self.assertGreaterEqual(checklist["operator_checklist_item_count"], 5)
            self.assertTrue(all(item["operator_checked"] is False for item in checklist["items"]))

    def test_edge_review_csv_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root)
            run_paper_trading_portfolio_activation_review(root, overwrite_output=True)
            with (root / OUTPUT_EDGE_REVIEW).open("r", encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 2)
            self.assertEqual({r["monitoring_tier"] for r in rows}, {"STANDARD", "STRICT"})
            self.assertTrue(all(r["activation_review_decision"] == "READY_FOR_OPERATOR_REVIEW" for r in rows))

    def test_portfolio_kelly_limit_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root)
            manifest_path = root / SOURCE_R56_6_MANIFEST
            with manifest_path.open("r", encoding="utf-8") as f:
                manifest = json.load(f)
            manifest["portfolio_kelly_fraction"] = 0.25
            with manifest_path.open("w", encoding="utf-8") as f:
                json.dump(manifest, f)
            report = run_paper_trading_portfolio_activation_review(root, overwrite_output=True)
            self.assertFalse(report["r56_7_passed"])
            self.assertIn("PORTFOLIO_KELLY_FRACTION_ABOVE_REVIEW_LIMIT", report["blocker_summary"])

    def test_no_credential_or_order_flags_are_true(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root)
            report = run_paper_trading_portfolio_activation_review(root, overwrite_output=True)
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
            ]:
                self.assertFalse(report[key])

    def test_readiness_manifest_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root)
            run_paper_trading_portfolio_activation_review(root, overwrite_output=True)
            with (root / OUTPUT_READINESS_MANIFEST).open("r", encoding="utf-8") as f:
                manifest = json.load(f)
            self.assertTrue(manifest["activation_review_passed"])
            self.assertTrue(manifest["operator_approval_required"])
            self.assertFalse(manifest["operator_approval_granted"])
            self.assertFalse(manifest["paper_start_allowed"])


if __name__ == "__main__":
    unittest.main()
