import json
import tempfile
import unittest
from pathlib import Path

from data.pre_private_pre_live_readiness_audit_mega_pack import run_pre_private_pre_live_readiness_audit_mega_pack
from tools.audit_step_r38_0_pre_private_pre_live_readiness import run_audit

class R38PrePrivatePreLiveReadinessTests(unittest.TestCase):
    def _source(self, root):
        src = Path(root) / "r37"
        src.mkdir()
        (src / "controlled_paper_runtime_7_14_day_observation_mega_pack_report.json").write_text(json.dumps({
            "r37_decision": "CONTROLLED_PAPER_RUNTIME_7_14_DAY_OBSERVATION_STABLE_READY_FOR_PRE_PRIVATE_READINESS_AUDIT_NO_LIVE_ACTIVATION",
            "r37_passed": True,
            "active_paper_policy_id": "R32R2R1-CAL-0003",
            "network_used": True,
            "public_data_source": "BINANCE_PUBLIC_KLINES",
            "day_count": 7,
            "closed_trade_count": 944,
            "win_rate_percent": 83.686441,
            "profit_factor": 6.973799,
            "net_pnl_usd": 57.33701313,
            "average_reward_risk_ratio": 1.359449,
            "max_drawdown_percent": 0.098958,
            "max_consecutive_losses": 1,
            "daily_pass_share_percent": 100.0,
            "window_pass_share_percent": 100.0,
            "symbol_pass_share_percent": 100.0,
            "regime_pass_share_percent": 75.0,
            "top_regime_pnl_share_percent": 64.533837,
            "rolling_window_pass_share_percent": 100.0,
            "persistence_fail_count": 0,
            "circuit_breaker_trigger_count": 0,
            "rollback_triggered": False,
        }), encoding="utf-8")
        return src

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_pre_private_pre_live_readiness_audit_mega_pack(
                r37_input_dir=Path(tmp) / "missing",
                output_dir=Path(tmp) / "out",
                overwrite=True,
            )
            self.assertFalse(report["r38_passed"])
            self.assertIn("SOURCE_R37_REPORT_MISSING", report["blocker_summary"])

    def test_ready_with_valid_r37_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_pre_private_pre_live_readiness_audit_mega_pack(
                r37_input_dir=src,
                output_dir=Path(tmp) / "out",
                overwrite=True,
            )
            self.assertTrue(report["r38_passed"])
            self.assertTrue(report["next_read_only_private_architecture_review_allowed"])
            self.assertFalse(report["next_private_runtime_activation_allowed"])
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = self._source(tmp)
            report = run_pre_private_pre_live_readiness_audit_mega_pack(
                r37_input_dir=src,
                output_dir=Path(tmp) / "out",
                overwrite=True,
            )
            self.assertFalse(report["real_credentials_loaded"])
            self.assertFalse(report["api_key_input_allowed"])
            self.assertFalse(report["api_key_loaded"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

if __name__ == "__main__":
    unittest.main()
