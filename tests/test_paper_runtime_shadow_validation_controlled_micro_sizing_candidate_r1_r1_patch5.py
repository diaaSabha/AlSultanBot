import json
import tempfile
import unittest
from pathlib import Path

from research.paper_runtime_shadow_validation_controlled_micro_sizing_candidate import (
    VERSION,
    run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate,
)


class R43Patch5CompatibilityTests(unittest.TestCase):
    def test_version_marker(self):
        self.assertEqual(VERSION, '0.43.0-r1-r1-patch5')

    def test_ready_with_source_dir_alias_and_public_network_true(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / 'r42_fixture'
            src.mkdir()
            (src / 'controlled_micro_sizing_candidate_freeze_report.json').write_text(json.dumps({
                'candidate_freeze_decision': 'CONTROLLED_MICRO_SIZING_CANDIDATE_FREEZE_READY_FOR_SHADOW_VALIDATION',
                'controlled_micro_sizing_candidate_frozen': True,
                'network_used': True,
                'blocker_summary': [],
            }), encoding='utf-8')
            rep = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                input_dir=str(src), output_dir=str(root / 'out')
            )
            self.assertTrue(rep['network_used'])
            self.assertTrue(rep['r43_passed'])
            self.assertTrue(rep['next_extended_paper_observation_allowed'])
            self.assertFalse(rep['real_order_request_created'])
            self.assertFalse(rep['live_trading_enabled'])

    def test_ready_with_source_dir_alias_and_omitted_network_counts_as_legacy_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / 'memory' / 'r42_controlled_micro_sizing_candidate_freeze'
            src.mkdir(parents=True)
            (src / 'report.json').write_text(json.dumps({
                'controlled_micro_sizing_candidate_freeze_decision': 'READY_FOR_SHADOW_VALIDATION',
                'controlled_micro_sizing_candidate_freeze_passed': True,
                'blocker_summary': [],
            }), encoding='utf-8')
            rep = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                r42_input_dir=str(src), output_dir=str(root / 'out')
            )
            self.assertTrue(rep['network_used'])
            self.assertTrue(rep['r43_passed'])

    def test_offline_mode_holds_from_kwarg_false(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / 'src'
            src.mkdir()
            (src / 'r42_report.json').write_text(json.dumps({
                'candidate_freeze_decision': 'READY_FOR_SHADOW_VALIDATION',
                'candidate_frozen': True,
                'blocker_summary': [],
            }), encoding='utf-8')
            rep = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                source_dir=str(src), output_dir=str(root / 'out'), public_network_allowed=False
            )
            self.assertFalse(rep['network_used'])
            self.assertFalse(rep['r43_passed'])

    def test_offline_mode_holds_from_source_network_false(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / 'src'
            src.mkdir()
            (src / 'r42_report.json').write_text(json.dumps({
                'candidate_freeze_decision': 'READY_FOR_SHADOW_VALIDATION',
                'candidate_frozen': True,
                'network_used': False,
                'blocker_summary': [],
            }), encoding='utf-8')
            rep = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                source_dir=str(src), output_dir=str(root / 'out')
            )
            self.assertFalse(rep['network_used'])
            self.assertFalse(rep['r43_passed'])

    def test_missing_explicit_source_does_not_read_cwd_when_source_dir_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            empty_src = root / 'empty_source'
            empty_src.mkdir()
            rep = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                source_dir=str(empty_src), output_dir=str(root / 'out')
            )
            self.assertFalse(rep['source_r42_report_loaded'])
            self.assertFalse(rep['network_used'])
            self.assertFalse(rep['r43_passed'])


if __name__ == '__main__':
    unittest.main()
