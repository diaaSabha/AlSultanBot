import json
import tempfile
import unittest
from pathlib import Path

from data.legacy_r43_r2_audit_contract_cleanup import run_legacy_r43_r2_audit_contract_cleanup
from tools.audit_step_r43_0_r2_cost_model_calibration import run_audit as run_r43_audit

class R44R1R2LegacyR43R2AuditContractCleanupTests(unittest.TestCase):
    def test_r43_legacy_audit_contract_is_updated(self):
        result = run_r43_audit()
        self.assertEqual(result["overall_status"], "PASS")
        self.assertTrue(result["legacy_audit_contract_updated"])
        self.assertTrue(result["realistic_cost_can_exceed_fixed_cost_accepted"])
        self.assertTrue(result["micro_candidate_not_economic_failure_accepted"])
        self.assertFalse(result["real_order_submitted"])
        self.assertFalse(result["live_trading_enabled"])

    def test_cleanup_run_accepts_micro_not_economic_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            r43_dir = Path(tmp) / "r43"
            r43_dir.mkdir()
            (r43_dir / "repaired_micro_shadow_rerun_cost_model_calibration_report.json").write_text(json.dumps({
                "r43_r2_passed": False,
                "r43_r2_decision": "REPAIRED_MICRO_SHADOW_RERUN_HELD_FOR_CANDIDATE_RECALIBRATION_NO_ACTIVATION"
            }), encoding="utf-8")
            rep = run_legacy_r43_r2_audit_contract_cleanup(
                output_dir=Path(tmp) / "out",
                r43_r2_dir=r43_dir,
                overwrite_output=True,
            )
            self.assertTrue(rep["r44_r1_r2_passed"])
            self.assertEqual(rep["critical_gate_fail_count"], 0)
            self.assertFalse(rep["candidate_policy_runtime_activated"])
            self.assertFalse(rep["real_order_submitted"])
            self.assertFalse(rep["live_trading_enabled"])

if __name__ == "__main__":
    unittest.main()
