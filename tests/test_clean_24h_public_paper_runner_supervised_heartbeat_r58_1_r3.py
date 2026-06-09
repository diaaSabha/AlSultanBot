from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from data.clean_24h_public_paper_runner_supervised_heartbeat_r58_1_r3 import RuntimeConfigR3, run_supervised_runner


class R581R3SupervisedHeartbeatTests(unittest.TestCase):
    def _fixture(self, root: Path) -> Path:
        path = root / "prices.json"
        payload = {
            "BTCUSDT": [100.0, 101.0, 100.5, 102.0],
            "BNBUSDT": [10.0, 10.1, 10.2, 10.3],
            "SOLUSDT": [5.0, 4.9, 5.1, 5.2],
        }
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def _config(self, root: Path, cycles: int = 4) -> RuntimeConfigR3:
        return RuntimeConfigR3(
            operator_id="UNIT_TEST_OPERATOR",
            allow_public_network=False,
            symbols=["BTCUSDT", "BNBUSDT", "SOLUSDT"],
            total_budget_usd=500.0,
            max_positions=3,
            hours=0.0666,
            cycles=cycles,
            sleep_seconds=0.0,
            output_dir=root / "out",
            latest_dashboard_dir=root / "latest",
            legacy_dashboard_dir=root / "legacy",
            progress=False,
            overwrite=True,
            close_at_end=True,
            enable_reentry=True,
            enable_controlled_exits=False,
            take_profit_pct=None,
            stop_loss_pct=None,
            max_position_age_cycles=0,
            offline_prices_path=self._fixture(root),
            write_dashboard_snapshot=True,
            mirror_to_legacy_dashboard=True,
            heartbeat_interval_cycles=1,
        )

    def test_offline_smoke_writes_heartbeat_dashboard_and_report(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = run_supervised_runner(self._config(root))
            self.assertTrue(report["r58_1_r3_passed"])
            self.assertFalse(report["approval_ready"])
            self.assertEqual(report["heartbeat_count"], 4)
            self.assertTrue(report["heartbeat_complete"])
            self.assertTrue(report["accounting_invariant_passed"])
            self.assertTrue((root / "out" / "r58_1_r3_supervised_heartbeat.json").exists())
            self.assertTrue((root / "out" / "r58_1_r3_runtime_status.json").exists())
            self.assertTrue((root / "out" / "r58_1_r3_heartbeat_history.csv").exists())
            self.assertTrue((root / "latest" / "latest_supervised_heartbeat.json").exists())
            self.assertTrue((root / "latest" / "dashboard_snapshot.html").exists())
            self.assertTrue((root / "legacy" / "r58_1_supervised_heartbeat.json").exists())

    def test_close_at_end_has_no_pnl_double_count(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = run_supervised_runner(self._config(root))
            self.assertEqual(report["open_paper_position_count"], 0)
            self.assertEqual(report["closed_paper_position_count"], 3)
            self.assertEqual(float(report["open_paper_pnl_usd"]), 0.0)
            self.assertAlmostEqual(
                float(report["total_public_price_pnl_usd"]),
                float(report["closed_paper_pnl_usd"]),
                places=6,
            )

    def test_safety_flags_remain_false(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = run_supervised_runner(self._config(root))
            self.assertTrue(report["paper_only"])
            self.assertTrue(report["public_data_only"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading"])
            self.assertFalse(report["budget_expansion_allowed_now"])
            self.assertFalse(report["strategy_logic_change_from_r58_1_r2"])

    def test_runtime_status_marks_final_heartbeat(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            run_supervised_runner(self._config(root, cycles=3))
            runtime = json.loads((root / "out" / "r58_1_r3_runtime_status.json").read_text(encoding="utf-8"))
            self.assertEqual(runtime["r58_1_r3_runtime_status"], "COMPLETED_SUPERVISED_HEARTBEAT_FINALIZED")
            self.assertFalse(runtime["supervised_heartbeat_active"])
            self.assertEqual(runtime["heartbeat_count"], 3)
            latest = json.loads((root / "latest" / "dashboard_compatibility_status.json").read_text(encoding="utf-8"))
            self.assertEqual(latest["runner_status"], "COMPLETED_SUPERVISED_HEARTBEAT_FINALIZED")


if __name__ == "__main__":
    unittest.main()
