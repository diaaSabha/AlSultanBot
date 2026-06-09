import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data import virtual_paper_observation_runner_r60_18 as mod
from tools.audit_r60_18_virtual_observation_runner import run_audit


class R6018VirtualObservationRunnerTests(unittest.TestCase):
    def patch_paths(self, root: Path):
        return mock.patch.multiple(
            mod,
            R60_ROOT=root,
            RUNNER_STATE_PATH=root / "r60_18_runner_state.json",
            SESSION_LEDGER_PATH=root / "r60_18_session_ledger.csv",
            TRADE_LEDGER_PATH=root / "r60_18_trade_ledger.csv",
            DAILY_REPORT_PATH=root / "r60_18_daily_report.json",
            LATEST_STATUS_PATH=root / "r60_18_latest_runtime_status.json",
            SOURCE_OF_TRUTH_PATH=root / "r60_18_source_of_truth.json",
            ATTRIBUTION_LEDGER_PATH=root / "r60_18_strict_vs_observation_attribution.csv",
            DASHBOARD_DIR=root / "r60_18_dashboard_latest",
            DASHBOARD_LATEST_PATH=root / "r60_18_dashboard_latest" / "latest_runtime_status.json",
            R60_3_PATH=root / "r60_3_signal_scores_latest.json",
            R60_4_R2_PATH=root / "r60_4_r2_entry_gate_latest.json",
            R60_15_STATUS_PATH=root / "r60_15_latest_runtime_status.json",
        )

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_virtual_capital_and_locks(self):
        self.assertEqual(mod.VIRTUAL_CAPITAL_USD, 10000.0)
        self.assertTrue(mod.PAPER_ONLY)
        self.assertTrue(mod.PUBLIC_DATA_ONLY)
        self.assertFalse(mod.LIVE_TRADING)
        self.assertFalse(mod.REAL_ORDER_SUBMITTED)

    def test_extract_observation_candidates_filters_short_and_low_score(self):
        source = {
            "signals": [
                {"symbol": "BTCUSDT", "edge_type": "TREND_BULL_LONG", "direction": "LONG", "signal_score": 10},
                {"symbol": "ETHUSDT", "edge_type": "FUNDING_SHORT", "direction": "SHORT", "signal_score": 10},
                {"symbol": "SOLUSDT", "edge_type": "VOLATILITY_PULLBACK", "direction": "LONG", "signal_score": 6},
            ]
        }
        candidates = mod.extract_observation_candidates(source)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["symbol"], "BTCUSDT")

    def test_observation_opens_when_strict_rejected_but_candidate_exists(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with self.patch_paths(root), \
                 mock.patch.object(mod.PipelineRunner, "run", return_value={
                     "pipeline_ran": True,
                     "strict_approved": False,
                     "strict_candidate": {},
                     "observation_candidate": {"symbol": "BNBUSDT", "edge_type": "TREND_BULL_LONG", "direction": "LONG", "signal_score": 10, "blockers": "ADAPTIVE_CHASING_SPIKE_HARD_BLOCK"},
                     "observation_candidate_count": 1,
                     "regime": "EXTREME_BULL",
                     "rejection_reasons": ["NO_ENTRY_APPROVED_AFTER_R60_4_R2"],
                 }), \
                 mock.patch.object(mod, "fetch_public_price", return_value=609.45), \
                 mock.patch.object(mod, "fetch_klines", return_value=[[0, 0, "610", "608"] for _ in range(20)]):
                runner = mod.VirtualObservationRunner(progress=False, allow_public_network=True, no_sleep=True, run_hours=1)
                report = runner.run_for_cycles(1)
                self.assertTrue(report["position_open"])
                self.assertEqual(report["position_symbol"], "BNBUSDT")
                self.assertEqual(report["position_entry_mode"], mod.ENTRY_MODE_OBSERVATION)
                self.assertEqual(report["observation_entry_count"], 1)
                self.assertEqual(report["strict_pipeline_approval_count"], 0)
                self.assertTrue((root / "r60_18_dashboard_latest" / "latest_runtime_status.json").exists())

    def test_strict_candidate_takes_strict_mode(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with self.patch_paths(root), \
                 mock.patch.object(mod.PipelineRunner, "run", return_value={
                     "pipeline_ran": True,
                     "strict_approved": True,
                     "strict_candidate": {"symbol": "BTCUSDT", "edge_type": "TREND_BULL_LONG", "direction": "LONG", "signal_score": 10},
                     "observation_candidate": {"symbol": "BNBUSDT", "edge_type": "TREND_BULL_LONG", "direction": "LONG", "signal_score": 10},
                     "observation_candidate_count": 1,
                     "regime": "EXTREME_BULL",
                     "rejection_reasons": [],
                 }), \
                 mock.patch.object(mod, "fetch_public_price", return_value=63700.0), \
                 mock.patch.object(mod, "fetch_klines", return_value=[[0, 0, "63800", "63600"] for _ in range(20)]):
                runner = mod.VirtualObservationRunner(progress=False, allow_public_network=True, no_sleep=True, run_hours=1)
                report = runner.run_for_cycles(1)
                self.assertTrue(report["position_open"])
                self.assertEqual(report["position_symbol"], "BTCUSDT")
                self.assertEqual(report["position_entry_mode"], mod.ENTRY_MODE_STRICT)
                self.assertEqual(report["strict_pipeline_approval_count"], 1)
                self.assertEqual(report["strict_entry_count"], 1)

    def test_safety_guard_halts_on_daily_loss(self):
        state = mod.RunnerState(
            session_date=mod.utc_today(),
            session_start_utc=mod.utc_now(),
            runner_status="ACTIVE",
            session_pnl_usd=-16.0,
        )
        safe, reason = mod.SafetyGuard(state).check()
        self.assertFalse(safe)
        self.assertEqual(reason, "DAILY_LOSS_LIMIT_REACHED")


if __name__ == "__main__":
    unittest.main()
