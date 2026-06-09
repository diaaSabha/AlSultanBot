import json
import tempfile
import unittest
from pathlib import Path

from research.paper_runtime_shadow_validation_controlled_micro_sizing_candidate import (
    VERSION,
    run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate,
)


class R43ShadowValidationTests(unittest.TestCase):
    def _write_r42_source(self, root: Path, payload: dict) -> Path:
        source_dir = root / "memory" / "r42_controlled_micro_sizing_candidate_freeze"
        source_dir.mkdir(parents=True, exist_ok=True)
        (source_dir / "controlled_micro_sizing_candidate_freeze_report.json").write_text(
            json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8"
        )
        return source_dir

    def test_version_marker_loaded(self):
        self.assertEqual(VERSION, "0.43.0-r1-r1-patch5")

    def test_ready_with_valid_r42_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source_dir = self._write_r42_source(root, {
                "candidate_freeze_decision": "CONTROLLED_MICRO_SIZING_CANDIDATE_FREEZE_READY_FOR_SHADOW_VALIDATION",
                "controlled_micro_sizing_candidate_frozen": True,
                "controlled_micro_sizing_candidate_freeze_passed": True,
                "network_used": True,
                "public_network_requests_executed": True,
                "blocker_summary": [],
                "real_order_request_created": False,
                "real_order_submitted": False,
                "live_trading_enabled": False,
            })
            rep = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                project_root=str(root), source_dir=str(source_dir), output_dir=str(root / "out"), overwrite=True
            )
            self.assertTrue(rep["network_used"]); self.assertTrue(rep["r43_passed"]); self.assertTrue(rep["next_extended_paper_observation_allowed"])
            self.assertFalse(rep["real_order_request_created"]); self.assertFalse(rep["real_order_submitted"]); self.assertFalse(rep["live_trading_enabled"])

    def test_offline_mode_holds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source_dir = self._write_r42_source(root, {
                "candidate_freeze_decision": "CONTROLLED_MICRO_SIZING_CANDIDATE_FREEZE_READY_FOR_SHADOW_VALIDATION",
                "controlled_micro_sizing_candidate_frozen": True,
                "controlled_micro_sizing_candidate_freeze_passed": True,
                "network_used": False,
                "public_network_requests_executed": False,
                "blocker_summary": [],
                "real_order_request_created": False,
                "real_order_submitted": False,
                "live_trading_enabled": False,
            })
            rep = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                project_root=str(root), source_dir=str(source_dir), output_dir=str(root / "out"), overwrite=True
            )
            self.assertFalse(rep["network_used"]); self.assertFalse(rep["r43_passed"])
            self.assertFalse(rep["next_extended_paper_observation_allowed"])
            self.assertFalse(rep["real_order_request_created"]); self.assertFalse(rep["real_order_submitted"]); self.assertFalse(rep["live_trading_enabled"])

    def test_source_blockers_hold(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source_dir = self._write_r42_source(root, {
                "candidate_freeze_decision": "CONTROLLED_MICRO_SIZING_CANDIDATE_FREEZE_HELD_FOR_REPAIR",
                "controlled_micro_sizing_candidate_frozen": False,
                "network_used": True,
                "blocker_summary": ["SOURCE_R42_BLOCKER"],
                "real_order_request_created": False,
                "real_order_submitted": False,
                "live_trading_enabled": False,
            })
            rep = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                project_root=str(root), source_dir=str(source_dir), output_dir=str(root / "out"), overwrite=True
            )
            self.assertTrue(rep["network_used"])
            self.assertFalse(rep["r43_passed"])
            self.assertFalse(rep["next_extended_paper_observation_allowed"])


if __name__ == "__main__":
    unittest.main()
