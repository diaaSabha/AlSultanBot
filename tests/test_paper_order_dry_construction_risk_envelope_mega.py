from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.paper_order_dry_construction_risk_envelope_mega import (
    run_default_paper_order_dry_construction_risk_envelope_mega,
    run_paper_order_dry_construction_risk_envelope_mega,
)
from tools.audit_step_r13_27_mega_paper_order_dry_construction import run_audit


class PaperOrderDryConstructionRiskEnvelopeMegaTests(unittest.TestCase):
    def _write_source(self, root: Path):
        contract = root / "contract"
        contract.mkdir()
        report = {
            "paperbroker_controlled_order_contract_review_mega_decision": "PAPERBROKER_CONTROLLED_ORDER_CONTRACT_REVIEW_MEGA_READY_FOR_PAPER_ORDER_DRY_CONSTRUCTION_NO_SUBMIT",
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }
        (contract / "paperbroker_controlled_order_contract_review_mega_report.json").write_text(json.dumps(report), encoding="utf-8")

        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT"]
        timeframes = ["15m", "1h"]
        states = ["RANGE_MEAN_REVERSION", "BREAKOUT_EXPANSION"]
        rows = []
        for i in range(150):
            rows.append({
                "eligibility_id": f"ELIG-{i}",
                "observation_id": f"OBS-{i}",
                "shadow_dry_run_id": f"DRY-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": timeframes[i % len(timeframes)],
                "market_state": states[i % len(states)],
                "rule_family": "THRESHOLD_CONFIRMATION_CORE",
                "observation_outcome_score": "0.10",
                "virtual_r_multiple": "0.12",
                "eligible_for_order_dry_construction": "True",
            })
        with (contract / "paper_order_eligible_observation_set.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return contract

    def test_dry_construction_passes_with_contract_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            contract = self._write_source(root)
            report = run_paper_order_dry_construction_risk_envelope_mega(
                contract_dir=contract,
                output_dir=root / "out",
                overwrite=True,
                config={"maximum_paper_order_candidates": 50, "minimum_paper_order_candidates": 25},
            )
            self.assertTrue(report["paper_order_dry_construction_passed"], report)
            self.assertTrue(report["paper_order_candidate_created"])
            self.assertEqual(report["risk_valid_share_percent"], 100.0)
            self.assertLessEqual(report["total_exposure_percent"], report["max_total_exposure_percent"])
            self.assertTrue(report["rounding_safety_haircut_applied"])
            self.assertTrue(report["rounding_tolerance_applied"])
            self.assertEqual(report["readback_match_percent"], 100.0)
            self.assertEqual(report["reconciliation_diff_count"], 0)
            self.assertFalse(report["next_paper_order_submit_allowed"])
            self.assertFalse(report["paper_order_request_created"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            contract = root / "contract"
            contract.mkdir()
            report = run_paper_order_dry_construction_risk_envelope_mega(
                contract_dir=contract,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_order_dry_construction_passed"])
            self.assertIn("SOURCE_CONTRACT_REPORT_MISSING", report["blocker_summary"])

    def test_no_submit_or_fill_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            contract = self._write_source(root)
            report = run_paper_order_dry_construction_risk_envelope_mega(
                contract_dir=contract,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["paper_order_submitted"])
            self.assertFalse(report["paper_order_fill_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["runtime_publish_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_paper_order_dry_construction_risk_envelope_mega))


if __name__ == "__main__":
    unittest.main()
