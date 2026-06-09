import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data import institutional_continuous_runner_r60_17 as mod
from tools.audit_r60_17_continuous_runner import run_audit


class ContinuousRunnerR6017Tests(unittest.TestCase):
    def patch_paths(self, root: Path):
        return mock.patch.multiple(
            mod,
            R60_ROOT=root,
            RUNNER_STATE_PATH=root / "r60_17_runner_state.json",
            SESSION_LEDGER_PATH=root / "r60_17_session_ledger.csv",
            TRADE_LEDGER_PATH=root / "r60_17_trade_ledger.csv",
            DAILY_REPORT_PATH=root / "r60_17_daily_report.json",
            LATEST_STATUS_PATH=root / "r60_17_latest_runtime_status.json",
            SOURCE_OF_TRUTH_PATH=root / "r60_17_source_of_truth.json",
            DASHBOARD_DIR=root / "r60_17_dashboard_latest",
            DASHBOARD_LATEST_PATH=root / "r60_17_dashboard_latest" / "latest_runtime_status.json",
            BOUND_CONTRACT_PATH=root / "r60_15_bound_candidate_contract_latest.json",
            PIPELINE_STATUS_PATH=root / "r60_15_latest_runtime_status.json",
        )

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_virtual_capital_is_10000(self):
        self.assertEqual(mod.VIRTUAL_CAPITAL_USD, 10000.0)
        self.assertTrue(mod.PAPER_ONLY)
        self.assertTrue(mod.PUBLIC_DATA_ONLY)
        self.assertFalse(mod.LIVE_TRADING)
        self.assertFalse(mod.REAL_ORDER_SUBMITTED)

    def test_safety_guard_halts_on_loss_limit(self):
        state = mod.RunnerState(
            session_date=mod.utc_today(),
            session_start_utc=mod.utc_now(),
            runner_status="ACTIVE",
            session_pnl_usd=-16.0,
        )
        safe, reason = mod.SafetyGuard(state).check()
        self.assertFalse(safe)
        self.assertEqual(reason, "DAILY_LOSS_LIMIT_REACHED")

    def test_safety_guard_halts_on_consecutive_losses(self):
        state = mod.RunnerState(
            session_date=mod.utc_today(),
            session_start_utc=mod.utc_now(),
            runner_status="ACTIVE",
            consecutive_losses=5,
        )
        safe, reason = mod.SafetyGuard(state).check()
        self.assertFalse(safe)
        self.assertEqual(reason, "MAX_CONSECUTIVE_LOSSES_REACHED")

    def test_no_entry_if_position_open(self):
        state = mod.RunnerState(
            session_date=mod.utc_today(),
            session_start_utc=mod.utc_now(),
            runner_status="ACTIVE",
            position_open=True,
        )
        safe, reason = mod.SafetyGuard(state).check()
        self.assertFalse(safe)
        self.assertEqual(reason, "POSITION_ALREADY_OPEN")

    def test_allocation_scales_from_500_to_10000(self):
        self.assertEqual(mod.scale_allocation_to_virtual(44.625), 892.5)
        self.assertLessEqual(mod.scale_allocation_to_virtual(1000), mod.MAX_SINGLE_POSITION_USD)

    def test_position_open_uses_pipeline_candidate_not_default_btc(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with self.patch_paths(root), \
                 mock.patch.object(mod, "fetch_public_price", return_value=609.45), \
                 mock.patch.object(mod, "fetch_klines", return_value=[[0, 0, "610", "608"] for _ in range(20)]):
                state = mod.RunnerState(session_date=mod.utc_today(), session_start_utc=mod.utc_now(), runner_status="ACTIVE")
                mgr = mod.PositionManager(state, allow_public_network=True)
                opened = mgr.open({
                    "symbol": "BNBUSDT",
                    "edge_type": "TREND_BULL_LONG",
                    "direction": "LONG",
                    "allocation_usd_on_500": 44.625,
                    "risk_heat_usd_on_500": 0.322161,
                    "regime": "EXTREME_BULL",
                })
                self.assertTrue(opened)
                self.assertEqual(state.position_symbol, "BNBUSDT")
                self.assertEqual(state.position_allocation_usd, 892.5)
                self.assertNotEqual(state.position_symbol, "BTCUSDT")

    def test_runner_writes_dashboard_on_rejection(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with self.patch_paths(root), \
                 mock.patch.object(mod.PipelineRunner, "run", return_value={
                     "approved": False,
                     "contract_created": False,
                     "symbol": None,
                     "edge_type": None,
                     "direction": None,
                     "regime": "EXTREME_BULL",
                     "rejection_reasons": ["NO_ENTRY_APPROVED_AFTER_R60_4_R2"],
                 }):
                runner = mod.InstitutionalContinuousRunner(progress=False, allow_public_network=False, no_sleep=True)
                report = runner.run_for_cycles(1)
                self.assertEqual(report["virtual_capital_usd"], 10000.0)
                self.assertEqual(report["pipeline_check_count"], 1)
                self.assertFalse(report["position_open"])
                self.assertTrue((root / "r60_17_dashboard_latest" / "latest_runtime_status.json").exists())


if __name__ == "__main__":
    unittest.main()
