from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.local_paper_fill_simulation_readback_mega import (
    run_default_local_paper_fill_simulation_readback_mega,
    run_local_paper_fill_simulation_readback_mega,
)
from tools.audit_step_r13_28_mega_local_paper_fill import run_audit


class LocalPaperFillSimulationReadbackMegaTests(unittest.TestCase):
    def _write_source(self, root: Path):
        dry = root / "dry"
        dry.mkdir()
        report = {
            "paper_order_dry_construction_risk_envelope_mega_decision": "PAPER_ORDER_DRY_CONSTRUCTION_RISK_ENVELOPE_MEGA_READY_FOR_LOCAL_PAPER_FILL_SIMULATION_REVIEW",
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }
        (dry / "paper_order_dry_construction_risk_envelope_mega_report.json").write_text(json.dumps(report), encoding="utf-8")

        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT"]
        timeframes = ["15m", "1h"]
        states = ["RANGE_MEAN_REVERSION", "BREAKOUT_EXPANSION"]
        rows = []
        for i in range(50):
            rows.append({
                "paper_order_candidate_id": f"CAND-{i}",
                "source_observation_id": f"OBS-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": timeframes[i % len(timeframes)],
                "market_state": states[i % len(states)],
                "rule_family": "THRESHOLD_CONFIRMATION_CORE",
                "side": "BUY_REVIEW_ONLY",
                "order_type": "LIMIT_REVIEW_ONLY",
                "quantity": "1.0",
                "notional_usd": "400.0",
                "entry_price_proxy": "400.0",
                "stop_loss_proxy": "396.0",
                "take_profit_proxy": "407.2",
                "reward_risk_multiple": "1.8",
                "observation_outcome_score": "0.10",
                "risk_envelope_valid": "True",
                "paper_order_candidate_created": "True",
                "paper_order_request_created": "False",
                "paper_order_submitted": "False",
                "paper_order_fill_created": "False",
                "real_order_request_created": "False",
            })
        with (dry / "paper_order_dry_candidates.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return dry

    def test_local_fill_simulation_passes_with_dry_order_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dry = self._write_source(root)
            report = run_local_paper_fill_simulation_readback_mega(
                dry_order_dir=dry,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["local_paper_fill_simulation_passed"], report)
            self.assertTrue(report["paper_fill_simulated"])
            self.assertEqual(report["local_paper_fill_success_share_percent"], 100.0)
            self.assertEqual(report["fill_readback_match_percent"], 100.0)
            self.assertEqual(report["fill_reconciliation_diff_count"], 0)
            self.assertFalse(report["next_paper_order_submit_allowed"])
            self.assertFalse(report["paper_order_request_created"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dry = root / "dry"
            dry.mkdir()
            report = run_local_paper_fill_simulation_readback_mega(
                dry_order_dir=dry,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["local_paper_fill_simulation_passed"])
            self.assertIn("SOURCE_DRY_ORDER_REPORT_MISSING", report["blocker_summary"])

    def test_no_submit_or_real_order_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dry = self._write_source(root)
            report = run_local_paper_fill_simulation_readback_mega(
                dry_order_dir=dry,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["paper_order_submitted"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["runtime_publish_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_local_paper_fill_simulation_readback_mega))


if __name__ == "__main__":
    unittest.main()
