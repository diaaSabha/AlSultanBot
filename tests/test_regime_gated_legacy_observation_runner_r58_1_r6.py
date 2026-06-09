from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from data import regime_gated_legacy_24h_paper_observation_runner_r58_1_r6 as runner


class R581R6RegimeGatedLegacyObservationRunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="r58_1_r6_test_"))
        self.fixture = self.tmp / "prices.json"
        self.fixture.write_text(
            json.dumps({"prices": {"BTCUSDT": 100.0, "BNBUSDT": 50.0, "ETHUSDT": 25.0, "SOLUSDT": 10.0}}),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_extreme_bull_blocks_short_edge_two(self) -> None:
        allowed, rejected = runner.gated_candidates("EXTREME_BULL")
        self.assertTrue(all(c.direction != "SHORT" for c in allowed))
        self.assertTrue(any(r.symbol == "ETHUSDT" and r.direction == "SHORT" for r in rejected))
        self.assertTrue(any("BLOCKED_SHORT_IN_EXTREME_BULL" in r.rejection_reason for r in rejected))

    def test_offline_smoke_opens_only_longs_and_writes_outputs(self) -> None:
        code = runner.main([
            "--root", str(self.tmp / "memory"),
            "--overwrite",
            "--operator-id", "TEST_OPERATOR",
            "--offline-prices", str(self.fixture),
            "--selected-regime-v2", "EXTREME_BULL",
            "--hours", "0.001",
            "--cycles", "3",
            "--sleep-seconds", "0",
        ])
        self.assertEqual(code, 0)
        latest = self.tmp / "memory" / runner.LATEST_DIR_NAME
        runtime = json.loads((latest / "latest_runtime_status.json").read_text(encoding="utf-8"))
        heartbeat = json.loads((latest / "latest_supervised_heartbeat.json").read_text(encoding="utf-8"))
        self.assertEqual(runtime["selected_regime_v2"], "EXTREME_BULL")
        self.assertEqual(runtime["regime_gate_v2_status"], "PASSED")
        self.assertTrue(runtime["short_blocked_in_extreme_bull"])
        self.assertTrue(runtime["funding_unwind_short_blocked"])
        self.assertGreaterEqual(runtime["closed_observation_count"], 3)
        self.assertEqual(heartbeat["regime_gate_v2_status"], "PASSED")
        self.assertFalse(runtime["private_endpoint_used"])
        self.assertFalse(runtime["signed_request_used"])
        self.assertFalse(runtime["order_endpoint_used"])
        self.assertFalse(runtime["real_order_submitted"])
        self.assertFalse(runtime["live_trading"])

    def test_open_observations_csv_has_no_short_in_extreme_bull(self) -> None:
        runner.main([
            "--root", str(self.tmp / "memory"),
            "--overwrite",
            "--offline-prices", str(self.fixture),
            "--selected-regime-v2", "EXTREME_BULL",
            "--hours", "0.001",
            "--cycles", "2",
            "--sleep-seconds", "0",
        ])
        latest = self.tmp / "memory" / runner.LATEST_DIR_NAME
        text = (latest / "r58_1_r6_open_observations.csv").read_text(encoding="utf-8")
        self.assertIn("BTCUSDT,LONG", text)
        self.assertIn("BNBUSDT,LONG", text)
        self.assertIn("SOLUSDT,LONG", text)
        self.assertNotIn("ETHUSDT,SHORT", text)
        rej = (latest / "r58_1_r6_regime_gate_rejections.csv").read_text(encoding="utf-8")
        self.assertIn("ETHUSDT,SHORT,EXTREME_BULL", rej)

    def test_pnl_timeseries_uses_closed_observation_lifecycle(self) -> None:
        runner.main([
            "--root", str(self.tmp / "memory"),
            "--overwrite",
            "--offline-prices", str(self.fixture),
            "--selected-regime-v2", "EXTREME_BULL",
            "--hours", "0.001",
            "--cycles", "4",
            "--sleep-seconds", "0",
        ])
        latest = self.tmp / "memory" / runner.LATEST_DIR_NAME
        pnl = (latest / "r58_1_r6_portfolio_pnl_timeseries.csv").read_text(encoding="utf-8")
        self.assertIn("closed_observation_count", pnl)
        self.assertIn("regime_gate_rejection_count", pnl)
        runtime = json.loads((latest / "latest_runtime_status.json").read_text(encoding="utf-8"))
        # Cycle 1 opens 3 allowed long observations. Cycles 2-4 close 3 each.
        self.assertEqual(runtime["open_observation_count"], 3)
        self.assertEqual(runtime["closed_observation_count"], 9)
        self.assertEqual(runtime["blocked_short_observation_count"], 4)


if __name__ == "__main__":
    unittest.main()
