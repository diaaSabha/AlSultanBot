import json
import tempfile
import unittest
from pathlib import Path

from data.clean_24h_public_paper_runner_restoration_r58_1_r2 import (
    PaperPosition,
    RuntimeConfig,
    build_portfolio_row,
    run_restored_runner,
    validate_accounting_row,
)


class R581R2Clean24HRunnerRestorationTests(unittest.TestCase):
    def test_close_cycle_does_not_double_count_pnl(self):
        pos = PaperPosition(
            paper_position_id="P1",
            symbol="BTCUSDT",
            direction="LONG",
            entry_cycle=1,
            entry_price=100.0,
            applied_budget_usd=100.0,
        )
        pos.close(cycle_id=2, price=110.0, reason="TEST_CLOSE")
        cfg = RuntimeConfig(
            operator_id="TEST",
            allow_public_network=False,
            symbols=["BTCUSDT"],
            total_budget_usd=100.0,
            max_positions=1,
            hours=24.0,
            cycles=120,
            sleep_seconds=0.0,
            output_dir=Path("memory/test_unused"),
            progress=False,
            overwrite=True,
            close_at_end=False,
            enable_reentry=False,
            enable_controlled_exits=False,
            take_profit_pct=None,
            stop_loss_pct=None,
            max_position_age_cycles=0,
            offline_prices_path=None,
        )
        row, _ = build_portfolio_row(2, cfg, [pos], {"BTCUSDT": 110.0}, 0.0)
        self.assertEqual(row["open_position_count"], 0)
        self.assertEqual(row["open_paper_pnl_usd"], 0.0)
        self.assertEqual(row["closed_paper_pnl_usd"], 10.0)
        self.assertEqual(row["total_public_price_pnl_usd"], 10.0)
        validate_accounting_row(row)

    def test_short_smoke_is_diagnostic_only_not_approval_ready(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            fixture = td_path / "prices.json"
            fixture.write_text(
                json.dumps({
                    "BTCUSDT": [100.0, 101.0, 102.0, 103.0, 104.0],
                    "BNBUSDT": [10.0, 10.0, 10.1, 10.2, 10.3],
                    "SOLUSDT": [20.0, 19.9, 20.1, 20.2, 20.3],
                }),
                encoding="utf-8",
            )
            cfg = RuntimeConfig(
                operator_id="TEST",
                allow_public_network=False,
                symbols=["BTCUSDT", "BNBUSDT", "SOLUSDT"],
                total_budget_usd=500.0,
                max_positions=3,
                hours=0.0833,
                cycles=5,
                sleep_seconds=0.0,
                output_dir=td_path / "out",
                progress=False,
                overwrite=True,
                close_at_end=True,
                enable_reentry=True,
                enable_controlled_exits=False,
                take_profit_pct=None,
                stop_loss_pct=None,
                max_position_age_cycles=0,
                offline_prices_path=fixture,
            )
            report = run_restored_runner(cfg)
            self.assertTrue(report["r58_1_r2_passed"])
            self.assertFalse(report["approval_ready"])
            self.assertTrue(report["short_run_diagnostic_only"])
            self.assertIn("SHORT_RUN_DIAGNOSTIC_ONLY_NOT_24H_EVIDENCE", report["blocker_summary"])

    def test_clean_full_length_offline_fixture_can_be_approval_shape_without_network(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            fixture = td_path / "prices.json"
            fixture.write_text(
                json.dumps({
                    "BTCUSDT": [100.0 + i * 0.01 for i in range(120)],
                    "BNBUSDT": [10.0 + i * 0.001 for i in range(120)],
                    "SOLUSDT": [20.0 + i * 0.002 for i in range(120)],
                }),
                encoding="utf-8",
            )
            cfg = RuntimeConfig(
                operator_id="TEST",
                allow_public_network=False,
                symbols=["BTCUSDT", "BNBUSDT", "SOLUSDT"],
                total_budget_usd=500.0,
                max_positions=3,
                hours=24.0,
                cycles=120,
                sleep_seconds=0.0,
                output_dir=td_path / "out",
                progress=False,
                overwrite=True,
                close_at_end=True,
                enable_reentry=True,
                enable_controlled_exits=False,
                take_profit_pct=None,
                stop_loss_pct=None,
                max_position_age_cycles=0,
                offline_prices_path=fixture,
            )
            report = run_restored_runner(cfg)
            self.assertTrue(report["r58_1_r2_passed"])
            self.assertFalse(report["approval_ready"])  # offline fixture is never live-public approval
            self.assertTrue(report["accounting_invariant_passed"])
            self.assertEqual(report["open_paper_position_count"], 0)
            self.assertEqual(report["open_paper_pnl_usd"], 0.0)
            self.assertAlmostEqual(
                float(report["total_public_price_pnl_usd"]),
                float(report["closed_paper_pnl_usd"]),
                places=6,
            )

    def test_reentry_after_controlled_close_is_explicit_and_budget_fixed(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            fixture = td_path / "prices.json"
            fixture.write_text(
                json.dumps({
                    "BTCUSDT": [100.0, 101.0, 101.0, 100.0],
                }),
                encoding="utf-8",
            )
            cfg = RuntimeConfig(
                operator_id="TEST",
                allow_public_network=False,
                symbols=["BTCUSDT"],
                total_budget_usd=100.0,
                max_positions=1,
                hours=24.0,
                cycles=4,
                sleep_seconds=0.0,
                output_dir=td_path / "out",
                progress=False,
                overwrite=True,
                close_at_end=False,
                enable_reentry=True,
                enable_controlled_exits=True,
                take_profit_pct=0.5,
                stop_loss_pct=None,
                max_position_age_cycles=0,
                offline_prices_path=fixture,
            )
            report = run_restored_runner(cfg)
            self.assertGreaterEqual(report["close_event_count"], 1)
            self.assertGreaterEqual(report["reentry_event_count"], 1)
            self.assertEqual(report["total_budget_usd"], 100.0)
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])


if __name__ == "__main__":
    unittest.main()
