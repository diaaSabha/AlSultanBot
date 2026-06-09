from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from data.execution_friction_alignment_r49_strict_diagnostic import run_strict_execution_friction_alignment
from research.institutional_cost_drag_engine_r49_strict import (
    StrictCostDragConfig,
    build_edge_decay_rows,
    build_preflight_rows,
    total_friction_bps,
)
from research.institutional_execution_state_machine_r49_strict import build_state_transition_table


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class R49StrictExecutionFrictionAlignmentTests(unittest.TestCase):
    def make_inputs(self, root: Path) -> tuple[Path, Path, Path, Path, Path]:
        candidates = root / "candidates.csv"
        l2 = root / "l2.csv"
        tca = root / "tca.csv"
        sizing = root / "sizing.csv"
        out = root / "out"
        write_text(
            candidates,
            "symbol,bar_type,median_effective_risk_pct,median_break_even_win_rate_percent\n"
            "ADAUSDT,dollar_imbalance,0.52,58.9\n"
            "LINKUSDT,volume_imbalance,0.42,62.9\n",
        )
        write_text(
            l2,
            "symbol,available_liquidity_usd,ofi_score,spread_bps\n"
            "ADAUSDT,5000000,0.20,4.5\n"
            "LINKUSDT,4000000,0.10,5.0\n",
        )
        write_text(
            tca,
            "symbol,expected_slippage_bps,realized_slippage_bps_ema,tca_confidence_score\n"
            "ADAUSDT,4.0,3.8,0.82\n"
            "LINKUSDT,5.0,4.9,0.80\n",
        )
        write_text(
            sizing,
            "symbol,bar_type,proposed_notional_usd,reward_gross_bps,risk_gross_bps,holding_period_hours,funding_rate_bps_per_hour\n"
            "ADAUSDT,dollar_imbalance,25000,300,160,4,0.2\n"
            "LINKUSDT,volume_imbalance,25000,320,170,4,0.2\n",
        )
        return candidates, l2, tca, sizing, out

    def test_missing_l2_tca_sizing_blocks_without_proxy_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidates = root / "candidates.csv"
            write_text(
                candidates,
                "symbol,bar_type,median_effective_risk_pct,median_break_even_win_rate_percent\n"
                "ADAUSDT,dollar_imbalance,0.52,58.9\n",
            )
            report = run_strict_execution_friction_alignment(
                candidates_path=candidates,
                l2_ofi_path=root / "missing_l2.csv",
                tca_path=root / "missing_tca.csv",
                sizing_path=root / "missing_sizing.csv",
                output_dir=root / "out",
                overwrite_output=True,
            )
            self.assertFalse(report["r49_0_r1_passed"])
            self.assertEqual(report["r49_0_r1_decision"], "EXECUTION_FRICTION_ALIGNMENT_BLOCKED_REQUIRED_SOURCE_ARTIFACTS_NO_PROXY_PASS")
            self.assertEqual(report["proxy_used_count"], 0)
            self.assertGreater(report["required_artifact_failure_count"], 0)

    def test_complete_sources_create_green_or_review_preflight_rows(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidates, l2, tca, sizing, out = self.make_inputs(root)
            report = run_strict_execution_friction_alignment(
                candidates_path=candidates,
                l2_ofi_path=l2,
                tca_path=tca,
                sizing_path=sizing,
                output_dir=out,
                overwrite_output=True,
            )
            self.assertTrue(report["source_ready"])
            self.assertEqual(report["candidate_row_count"], 2)
            self.assertEqual(report["preflight_row_count"], 2)
            self.assertEqual(report["proxy_used_count"], 0)
            self.assertGreaterEqual(report["green_light_review_only_count"], 1)
            self.assertTrue((out / "r49_0_r1_preflight_gate_results.csv").exists())

    def test_market_impact_increases_with_size(self) -> None:
        small = total_friction_bps(
            proposed_notional_usd=10_000,
            available_liquidity_usd=5_000_000,
            fee_bps_per_side=10,
            expected_slippage_bps=4,
            funding_rate_bps_per_hour=0.1,
            holding_period_hours=4,
            market_impact_gamma_bps=45,
            safety_cost_buffer_bps=0,
        )
        large = total_friction_bps(
            proposed_notional_usd=500_000,
            available_liquidity_usd=5_000_000,
            fee_bps_per_side=10,
            expected_slippage_bps=4,
            funding_rate_bps_per_hour=0.1,
            holding_period_hours=4,
            market_impact_gamma_bps=45,
            safety_cost_buffer_bps=0,
        )
        self.assertGreater(large["market_impact_bps"], small["market_impact_bps"])
        self.assertGreater(large["total_friction_bps"], small["total_friction_bps"])

    def test_edge_decay_simulator_rejects_large_cost_drag(self) -> None:
        config = StrictCostDragConfig()
        rows = build_preflight_rows(
            candidate_rows=[{"symbol": "ADAUSDT", "bar_type": "dollar_imbalance", "median_effective_risk_pct": "0.5", "median_break_even_win_rate_percent": "59"}],
            l2_rows=[{"symbol": "ADAUSDT", "available_liquidity_usd": "500000", "ofi_score": "0.1", "spread_bps": "5"}],
            tca_rows=[{"symbol": "ADAUSDT", "expected_slippage_bps": "5", "realized_slippage_bps_ema": "5", "tca_confidence_score": "0.9"}],
            sizing_rows=[{"symbol": "ADAUSDT", "bar_type": "dollar_imbalance", "proposed_notional_usd": "25000", "reward_gross_bps": "180", "risk_gross_bps": "120", "holding_period_hours": "4", "funding_rate_bps_per_hour": "0.1"}],
            config=config,
        )
        decay = build_edge_decay_rows(base_preflight_rows=rows, config=config)
        self.assertTrue(any(row["edge_decay_reject"] for row in decay))

    def test_state_transition_table_contains_required_institutional_states(self) -> None:
        states = build_state_transition_table()
        all_states = {row["from_state"] for row in states} | {row["to_state"] for row in states}
        for required in [
            "PARTIALLY_FILLED_REVIEW_ONLY",
            "CANCEL_REST_REVIEW_ONLY",
            "RECONCILE_REVIEW_ONLY",
            "RISK_REDUCE_REVIEW_ONLY",
            "CLOSED_REVIEW_ONLY",
        ]:
            self.assertIn(required, all_states)
        self.assertTrue(all(row["order_created"] is False for row in states))

    def test_schema_failure_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidates, l2, tca, sizing, out = self.make_inputs(root)
            write_text(l2, "symbol,ofi_score,spread_bps\nADAUSDT,0.2,4.5\n")
            report = run_strict_execution_friction_alignment(
                candidates_path=candidates,
                l2_ofi_path=l2,
                tca_path=tca,
                sizing_path=sizing,
                output_dir=out,
                overwrite_output=True,
            )
            self.assertFalse(report["r49_0_r1_passed"])
            self.assertGreater(report["schema_failure_count"], 0)
            self.assertEqual(report["green_light_review_only_count"], 0)

    def test_no_runtime_order_or_private_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidates, l2, tca, sizing, out = self.make_inputs(root)
            report = run_strict_execution_friction_alignment(
                candidates_path=candidates,
                l2_ofi_path=l2,
                tca_path=tca,
                sizing_path=sizing,
                output_dir=out,
                overwrite_output=True,
            )
            for key in [
                "replay_validation_executed",
                "runtime_parameters_published",
                "paper_order_created",
                "real_order_created",
                "paper_trading_started",
                "live_trading",
                "private_endpoint_used",
                "signed_request_used",
                "account_endpoint_used",
                "order_endpoint_used",
            ]:
                self.assertFalse(report[key])


if __name__ == "__main__":
    unittest.main()
