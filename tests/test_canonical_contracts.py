import unittest

from core.canonical_contracts import (
    ConditionTag,
    Direction,
    FeeModel,
    SignalCandidate,
    StrategyFamily,
    DataEvidence,
)


class TestCanonicalContracts(unittest.TestCase):
    def test_fee_model_is_conservative_20_bps(self):
        self.assertEqual(FeeModel().round_trip_cost_bps, 20.0)
        self.assertAlmostEqual(FeeModel().cost_fraction(), 0.002)

    def test_strategy_family_must_match_condition(self):
        candidate = SignalCandidate(
            symbol="LINKUSDT",
            timeframe="1h",
            condition_tag=ConditionTag.CONFIRMED_RANGE,
            strategy_family=StrategyFamily.RANGE_MEAN_REVERSION,
            direction=Direction.LONG,
            confidence=0.7,
        )
        candidate.validate()
        bad = SignalCandidate(
            symbol="LINKUSDT",
            timeframe="1h",
            condition_tag=ConditionTag.CONFIRMED_RANGE,
            strategy_family=StrategyFamily.RELATIVE_STRENGTH_VS_BTC,
            direction=Direction.LONG,
            confidence=0.7,
        )
        with self.assertRaises(ValueError):
            bad.validate()

    def test_chaos_cannot_create_directional_signal(self):
        bad = SignalCandidate(
            symbol="BTCUSDT",
            timeframe="1h",
            condition_tag=ConditionTag.CHAOS_OR_UNCLEAR,
            strategy_family=StrategyFamily.NONE,
            direction=Direction.LONG,
            confidence=0.5,
        )
        with self.assertRaises(ValueError):
            bad.validate()

    def test_fixture_cannot_claim_real_network_evidence(self):
        with self.assertRaises(ValueError):
            DataEvidence(source_mode="FIXTURE_UNIT", is_fixture=True, real_network_evidence=True).validate_for_real_data_review()
