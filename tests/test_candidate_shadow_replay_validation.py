import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.candidate_shadow_replay_validation import (
    VERSION,
    build_deterministic_shadow_candles,
    replay_candidate,
    CandidateContract,
    run_default_candidate_shadow_replay_validation,
)


class R47CandidateShadowReplayValidationTests(unittest.TestCase):
    def _write_r46_source(self, root: Path, eligible_count: int = 2, extra_candidate: bool = False) -> None:
        root.mkdir(parents=True, exist_ok=True)
        report = {
            "version": "0.45.7.46-r46.0",
            "r46_0_passed": True,
            "r46_0_decision": "EDGE_EXIT_HARDENING_READY_FOR_CANDIDATE_SHADOW_REPLAY_NO_ACTIVATION",
            "next_candidate_shadow_replay_allowed": True,
            "shadow_replay_eligible_count": eligible_count,
            "warning_count": 0,
            "blocker_summary": [],
            "candidate_policy_runtime_activated": False,
            "capital_runtime_change_allowed": False,
            "risk_percent_increase_applied": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading_enabled": False,
        }
        with (root / "edge_exit_candidate_hardening_shadow_replay_eligibility_report.json").open("w", encoding="utf-8") as f:
            json.dump(report, f)
        rows = [
            {
                "candidate_id": "R46-CANDIDATE-BTC",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "direction": "ADAPTIVE",
                "shadow_replay_eligible": "true",
                "strict_entry_score": "0.91",
                "hardened_raw_kelly_fraction": "0.23",
                "hardened_win_rate": "0.57",
                "hardened_avg_win_r": "1.18",
            },
            {
                "candidate_id": "R46-CANDIDATE-ETH",
                "symbol": "ETHUSDT",
                "timeframe": "1h",
                "direction": "ADAPTIVE",
                "shadow_replay_eligible": "true",
                "strict_entry_score": "0.89",
                "hardened_raw_kelly_fraction": "0.20",
                "hardened_win_rate": "0.55",
                "hardened_avg_win_r": "1.11",
            },
        ]
        if extra_candidate:
            rows.append(
                {
                    "candidate_id": "R46-CANDIDATE-SOL",
                    "symbol": "SOLUSDT",
                    "timeframe": "1h",
                    "direction": "ADAPTIVE",
                    "shadow_replay_eligible": "true",
                    "strict_entry_score": "0.50",
                    "hardened_raw_kelly_fraction": "0.10",
                    "hardened_win_rate": "0.51",
                    "hardened_avg_win_r": "1.02",
                }
            )
        with (root / "candidate_replay_contract.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def test_replay_candidate_on_deterministic_candles(self):
        candidate = CandidateContract(candidate_id="unit", symbol="BTCUSDT")
        summary, observations = replay_candidate(candidate, build_deterministic_shadow_candles("BTCUSDT"))
        self.assertGreaterEqual(summary["observation_count"], 18)
        self.assertTrue(summary["candidate_survived"])
        self.assertTrue(all(obs["shadow_only_no_order"] for obs in observations))

    def test_ready_with_valid_r46_source_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "r46"
            out = root / "out"
            self._write_r46_source(source)
            report = run_default_candidate_shadow_replay_validation(
                source_dir=source,
                output_dir=out,
                overwrite_output=True,
                progress=False,
                allow_public_network=False,
                offline=True,
            )
            self.assertEqual(report["version"], VERSION)
            self.assertTrue(report["source_r46_report_loaded"])
            self.assertTrue(report["source_r46_passed"])
            self.assertTrue(report["source_candidate_contract_loaded"])
            self.assertTrue(report["candidate_contract_gate_passed"])
            self.assertEqual(report["shadow_replay_candidate_count"], 2)
            self.assertTrue(report["shadow_replay_completed"])
            self.assertTrue(report["candidate_stability_passed"])
            self.assertTrue(report["governance_passed"])
            self.assertTrue(report["r47_0_passed"])
            self.assertFalse(report["candidate_policy_runtime_activated"])
            self.assertFalse(report["capital_runtime_change_allowed"])
            self.assertFalse(report["risk_percent_increase_applied"])
            self.assertFalse(report["kelly_parameter_published"])
            self.assertFalse(report["half_kelly_runtime_activated"])
            self.assertFalse(report["shadow_replay_runtime_activated"])
            self.assertFalse(report["real_credentials_loaded"])
            self.assertFalse(report["api_key_required"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])
            self.assertTrue(report["risk_final_authority"])

    def test_missing_source_blocks_pass_without_activation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_default_candidate_shadow_replay_validation(
                source_dir=root / "missing",
                output_dir=root / "out",
                overwrite_output=True,
                progress=False,
                allow_public_network=False,
                offline=True,
            )
            self.assertFalse(report["source_r46_report_loaded"])
            self.assertFalse(report["r47_0_passed"])
            self.assertIn("SOURCE_R46_GATE_NOT_READY_FOR_SHADOW_REPLAY", report["blocker_summary"])
            self.assertTrue(report["governance_passed"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["live_trading_enabled"])

    def test_limits_to_two_r46_candidates_even_when_more_rows_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "r46"
            out = root / "out"
            self._write_r46_source(source, eligible_count=2, extra_candidate=True)
            report = run_default_candidate_shadow_replay_validation(
                source_dir=source,
                output_dir=out,
                overwrite_output=True,
                progress=False,
                allow_public_network=False,
                offline=True,
            )
            self.assertEqual(report["shadow_replay_candidate_count"], 2)
            with (out / "candidate_shadow_replay_candidate_summary.csv").open("r", encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 2)
            self.assertNotIn("R46-CANDIDATE-SOL", {row["candidate_id"] for row in rows})

    def test_output_artifacts_are_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "r46"
            out = root / "out"
            self._write_r46_source(source)
            run_default_candidate_shadow_replay_validation(
                source_dir=source,
                output_dir=out,
                overwrite_output=True,
                progress=False,
                allow_public_network=False,
                offline=True,
            )
            expected = [
                "candidate_shadow_replay_validation_report.json",
                "candidate_shadow_replay_candidate_summary.csv",
                "candidate_shadow_replay_observations.csv",
                "candidate_shadow_replay_governance_report.csv",
                "candidate_shadow_replay_replay_instructions.txt",
            ]
            for name in expected:
                self.assertTrue((out / name).exists(), name)
            with (out / "candidate_shadow_replay_validation_report.json").open("r", encoding="utf-8") as f:
                report = json.load(f)
            self.assertEqual(report["r47_0_status"], "CANDIDATE_SHADOW_REPLAY_VALIDATION_COMPLETED")


if __name__ == "__main__":
    unittest.main()
