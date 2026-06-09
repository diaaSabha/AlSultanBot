import json
import tempfile
import unittest
from pathlib import Path

from data.paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup import (
    create_or_repair_paper_wallet_nav_source,
    run_paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup,
)
from tools.audit_step_r44_0_r1_r1_paper_wallet_nav_legacy_cleanup import run_audit

class R44R1R1PaperWalletNAVLegacyCleanupTests(unittest.TestCase):
    def test_creates_paper_wallet_nav_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            row = create_or_repair_paper_wallet_nav_source(Path(tmp) / "memory" / "paper_wallet", overwrite=True)
            self.assertTrue(Path(row.source_path).exists())
            self.assertGreater(row.nav_usd, 0)
            data = json.loads(Path(row.source_path).read_text(encoding="utf-8"))
            self.assertFalse(data["real_credentials_loaded"])
            self.assertFalse(data["real_order_submitted"])
            self.assertFalse(data["live_trading_enabled"])

    def test_cleanup_run_passes_with_r43_r2_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            r43 = Path(tmp) / "r43"
            r43.mkdir()
            (r43 / "repaired_micro_shadow_rerun_cost_model_calibration_report.json").write_text(json.dumps({
                "r43_r2_passed": False,
                "r43_r2_decision": "REPAIRED_MICRO_SHADOW_RERUN_HELD_FOR_CANDIDATE_RECALIBRATION_NO_ACTIVATION"
            }), encoding="utf-8")
            rep = run_paper_wallet_nav_source_legacy_r43_r2_test_contract_cleanup(
                output_dir=Path(tmp) / "out",
                paper_wallet_dir=Path(tmp) / "memory" / "paper_wallet",
                r43_r2_dir=r43,
                overwrite_wallet=True,
                overwrite_output=True,
            )
            self.assertTrue(rep["paper_wallet_nav_source_loaded"])
            self.assertTrue(rep["r44_r1_r1_passed"])
            self.assertEqual(rep["critical_gate_fail_count"], 0)
            self.assertFalse(rep["candidate_policy_runtime_activated"])
            self.assertFalse(rep["real_order_submitted"])
            self.assertFalse(rep["live_trading_enabled"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

if __name__ == "__main__":
    unittest.main()
