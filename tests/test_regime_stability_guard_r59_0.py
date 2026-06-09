import unittest
from data.regime_stability_guard_r59_0 import RegimeStabilityGuardR590

class RegimeStabilityGuardR590Tests(unittest.TestCase):
    def test_minimum_run_length_blocks_fast_transition(self):
        g = RegimeStabilityGuardR590(confirmation_cycles=3, minimum_run_length=5, transition_cooldown=10)
        first = g.update(1, "EXTREME_BULL", 8, 8, 1.0)
        self.assertTrue(first.transition_accepted)
        second = g.update(2, "BEAR", 8, 8, 1.0)
        self.assertFalse(second.transition_accepted)
        self.assertEqual(second.rejection_reason, "MINIMUM_RUN_LENGTH_NOT_MET")

    def test_confirmation_cycles_pending(self):
        g = RegimeStabilityGuardR590(confirmation_cycles=3, minimum_run_length=1, transition_cooldown=0, flip_flop_guard=False)
        g.update(1, "SIDEWAYS", 8, 8, 1.0)
        d = g.update(2, "BULL", 8, 8, 1.0)
        self.assertFalse(d.transition_accepted)
        self.assertEqual(d.confirmation_cycles_remaining, 2)

if __name__ == "__main__":
    unittest.main()
