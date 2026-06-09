from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.paperbroker_controlled_order_contract_review_mega import (
    run_default_paperbroker_controlled_order_contract_review_mega,
    run_paperbroker_controlled_order_contract_review_mega,
)
from tools.audit_step_r13_26_mega_paper_order_contract import run_audit


class PaperBrokerControlledOrderContractReviewMegaTests(unittest.TestCase):
    def _write_source(self, root: Path):
        obs = root / "obs"
        obs.mkdir()
        report = {
            "controlled_paperbroker_shadow_observation_mega_decision": "CONTROLLED_PAPERBROKER_SHADOW_OBSERVATION_MEGA_READY_FOR_PAPERBROKER_CONTROLLED_PAPER_ORDER_CONTRACT_REVIEW",
            "candidate_symbol_count": 6,
            "candidate_timeframe_count": 3,
            "candidate_state_count": 3,
            "positive_observation_share_percent": 88.0,
            "exit_quality_pass_share_percent": 76.0,
            "stability_pass_share_percent": 76.0,
            "observation_readback_match_percent": 100.0,
            "observation_reconciliation_diff_count": 0,
            "order_violation_count": 0,
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }
        (obs / "controlled_paperbroker_shadow_observation_mega_report.json").write_text(json.dumps(report), encoding="utf-8")
        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT", "XRPUSDT"]
        timeframes = ["15m", "1h", "4h"]
        states = ["RANGE_MEAN_REVERSION", "BREAKOUT_EXPANSION", "TRENDING_UP_ROTATION"]
        for i in range(500):
            rows.append({
                "observation_id": f"OBS-{i}",
                "shadow_dry_run_id": f"DRY-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": timeframes[i % len(timeframes)],
                "market_state": states[i % len(states)],
                "rule_family": "THRESHOLD_CONFIRMATION_CORE",
                "observation_outcome_score": "0.08",
                "virtual_r_multiple": "0.10",
                "exit_quality_passed": "True",
                "stability_passed": "True",
                "paper_order_request_created": "False",
                "paper_order_fill_created": "False",
                "real_order_request_created": "False",
            })
        with (obs / "controlled_shadow_observation_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return obs

    def test_contract_review_passes_with_observation_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            obs = self._write_source(root)
            report = run_paperbroker_controlled_order_contract_review_mega(
                observation_dir=obs,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["paper_order_contract_review_passed"], report)
            self.assertTrue(report["contract_frozen"])
            self.assertTrue(report["safety_envelope_frozen"])
            self.assertTrue(report["next_paper_order_dry_construction_no_submit_allowed"])
            self.assertFalse(report["next_paper_order_submit_allowed"])
            self.assertFalse(report["paper_order_candidate_created"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            obs = root / "obs"
            obs.mkdir()
            report = run_paperbroker_controlled_order_contract_review_mega(
                observation_dir=obs,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_order_contract_review_passed"])
            self.assertIn("SOURCE_OBSERVATION_REPORT_MISSING", report["blocker_summary"])

    def test_no_order_objects_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            obs = self._write_source(root)
            report = run_paperbroker_controlled_order_contract_review_mega(
                observation_dir=obs,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_order_candidate_created"])
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["paper_order_fill_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["runtime_publish_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_paperbroker_controlled_order_contract_review_mega))


if __name__ == "__main__":
    unittest.main()
