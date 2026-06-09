import json
import tempfile
import unittest
from pathlib import Path

from research.live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack import (
    run_live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack,
    run_default_live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack,
)
from tools.audit_step_r18_0_live_public_paper_wallet import run_audit

class LivePublicMarketDataPaperTradingVirtualWalletMegaPackTests(unittest.TestCase):
    def _source(self, root):
        path = Path(root) / "src"
        path.mkdir()
        (path / "pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack_report.json").write_text(json.dumps({
            "pre_live_blocker_matrix_decision": "PRE_LIVE_REVIEW_COMPLETED_LIVE_ACTIVATION_BLOCKED_EXTERNAL_SUBMIT_REVIEW_NOT_ALLOWED_YET",
            "pre_live_review_passed": True,
        }), encoding="utf-8")
        return path

    def test_fixture_public_paper_wallet_passes_with_r17_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack(
                self._source(tmp), Path(tmp) / "out", True, False, True
            )
            self.assertTrue(report["live_public_market_data_paper_trading_passed"], report)
            self.assertEqual(report["version"], "0.45.7.06-r18.0")
            self.assertEqual(report["market_snapshot_count"], 5)
            self.assertEqual(report["virtual_wallet_scenario_count"], 2)
            self.assertGreaterEqual(report["paper_trade_count"], 2)
            self.assertEqual(report["wallet_pass_percent"], 100.0)
            self.assertEqual(report["paper_order_only_pass_percent"], 100.0)
            self.assertTrue(report["next_read_only_dashboard_review_allowed"])
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack(
                Path(tmp) / "missing", Path(tmp) / "out", True, False, True
            )
            self.assertFalse(report["live_public_market_data_paper_trading_passed"])
            self.assertIn("SOURCE_R17_0_PRE_LIVE_REVIEW_MISSING", report["blocker_summary"])

    def test_no_api_key_no_private_no_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack(
                self._source(tmp), Path(tmp) / "out", True, False, True
            )
            self.assertTrue(report["live_public_market_data_only"])
            self.assertTrue(report["paper_orders_only"])
            self.assertTrue(report["no_api_key"])
            self.assertFalse(report["api_key_required"])
            self.assertFalse(report["api_key_input_allowed"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["external_submit_allowed"])
            self.assertFalse(report["live_trading_enabled"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack))

if __name__ == "__main__":
    unittest.main()
