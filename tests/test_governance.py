import unittest

from core.governance import GovernanceState


class TestGovernance(unittest.TestCase):
    def test_default_governance_is_safe(self):
        GovernanceState().assert_safe()

    def test_runtime_enabled_fails(self):
        with self.assertRaises(RuntimeError):
            GovernanceState(runtime_enabled=True).assert_safe()
