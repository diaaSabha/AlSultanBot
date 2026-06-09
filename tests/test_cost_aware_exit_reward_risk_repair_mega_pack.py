import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.cost_aware_exit_reward_risk_repair_mega_pack import (
    run_cost_aware_exit_reward_risk_repair_mega_pack,
    run_default_cost_aware_exit_reward_risk_repair_mega_pack,
)
from tools.audit_step_r27_0_cost_aware_exit_rr_repair import run_audit

class CostAwareExitRewardRiskRepairMegaPackTests(unittest.TestCase):
    def _source(self, root):
        r26 = Path(root) / "r26"
        r26.mkdir()
        (r26 / "extended_paper_runtime_observation_performance_expansion_report.json").write_text(json.dumps({
            "extended_paper_runtime_decision": "EXTENDED_PAPER_RUNTIME_OBSERVATION_READY_FOR_MULTI_SESSION_PUBLIC_PAPER_RUN_NO_ACTIVATION",
            "win_rate_percent": 58.333333,
            "profit_factor": 0.671112,
            "net_pnl_usd": -0.53515001,
            "closed_trade_count": 24,
            "fees_usd": 1.008,
            "slippage_usd": 0.252,
            "max_drawdown_percent": 0.08,
        }), encoding="utf-8")
        rows = []
        for i in range(1, 29):
            closed = i % 7 != 0
            win = i % 5 not in (0, 4)
            gross = 0.078 if win else -0.162
            fees = 0.042 if closed else 0.0
            slip = 0.0105 if closed else 0.0
            net = gross - fees - slip if closed else 0.0
            rows.append({
                "trade_id": f"T{i:04d}",
                "symbol": "BTCUSDT",
                "timeframe": "5m",
                "side": "LONG",
                "entry_price": 100+i,
                "exit_price": 100+i+0.1,
                "quantity": 0.1,
                "gross_pnl_usd": gross if closed else 0.0,
                "fees_usd": fees,
                "slippage_usd": slip,
                "net_pnl_usd": net,
                "max_adverse_excursion_percent": 0.05 + (i % 4) * 0.004,
                "max_favorable_excursion_percent": 0.10 + (i % 5) * 0.015,
                "entry_quality_score": 70 + (i % 18),
                "exit_quality_score": 66 + (i % 21),
                "close_reason": "DYNAMIC_EXIT_TAKE_PROFIT" if win else "RISK_EXIT",
                "trade_status": "CLOSED" if closed else "OPEN_OBSERVATION",
            })
        with (r26 / "extended_paper_trades.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return r26

    def test_repair_passes_with_r26_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            r26 = self._source(tmp)
            report = run_cost_aware_exit_reward_risk_repair_mega_pack(r26, Path(tmp)/"out", True)
            self.assertTrue(report["cost_aware_exit_rr_repair_passed"], report)
            self.assertEqual(report["version"], "0.45.7.25-r27.0-r2-r1")
            self.assertEqual(report["candidate_freeze_profile_id"], "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2")
            self.assertTrue(report["candidate_freeze_shadow_only"])
            self.assertFalse(report["candidate_default_runtime_activation"])
            self.assertFalse(report["candidate_live_activation_allowed"])
            self.assertGreaterEqual(report["repair_profile_count"], 3)
            self.assertGreater(report["best_profit_factor"], report["source_r26_profit_factor"])
            self.assertGreaterEqual(report["best_profit_factor"], 1.20)
            self.assertGreater(report["best_net_pnl_usd"], 0)
            self.assertGreater(report["best_average_reward_risk_ratio"], 0.95)
            self.assertGreaterEqual(report["best_win_rate_percent"], 45.0)
            self.assertLessEqual(report["best_win_rate_percent"], 85.0)
            self.assertGreater(report["cost_floor_rejection_count"], 0)
            self.assertTrue(report["limited_cost_floor_rejection_gate_active"])
            self.assertTrue(report["next_multi_session_public_paper_rerun_allowed"])
            self.assertFalse(report["next_real_credential_allowed"])
            self.assertFalse(report["next_private_endpoint_execution_allowed"])
            self.assertFalse(report["next_order_endpoint_activation_allowed"])
            self.assertFalse(report["next_real_order_allowed"])
            self.assertFalse(report["next_live_trading_allowed"])

    def test_holds_when_r26_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_cost_aware_exit_reward_risk_repair_mega_pack(Path(tmp)/"missing", Path(tmp)/"out", True)
            self.assertFalse(report["cost_aware_exit_rr_repair_passed"])
            self.assertIn("SOURCE_R26_REPORT_MISSING", report["blocker_summary"])

    def test_no_credentials_private_signed_orders_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            r26 = self._source(tmp)
            report = run_cost_aware_exit_reward_risk_repair_mega_pack(r26, Path(tmp)/"out", True)
            self.assertFalse(report["network_used"])
            self.assertFalse(report["real_credentials_loaded"])
            self.assertFalse(report["api_key_input_allowed"])
            self.assertFalse(report["api_key_loaded"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["read_only_account_endpoint_executed"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["external_submit_allowed"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_cost_aware_exit_reward_risk_repair_mega_pack))

if __name__ == "__main__":
    unittest.main()
