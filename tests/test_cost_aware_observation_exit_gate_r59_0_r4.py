import tempfile
import unittest
from data.regime_gated_runner_v2_r59_0_r4 import OpenObservation, build_parser, evaluate_close, observation_cost_usd, run

class CostAwareExitGateR590R4Tests(unittest.TestCase):
    def _obs(self):
        return OpenObservation("x","Edge #1","TREND","TREND_BULL_LONG","BTCUSDT","LONG",1,"x",1,20,100.0,125.0,"BULL","BULL",6,0.75,1.0,0.175)

    def test_observation_cost(self):
        self.assertAlmostEqual(observation_cost_usd(125.0, 10, 2, 2), 0.175)

    def test_cost_not_covered_holds(self):
        args = build_parser().parse_args(["--cycles","1","--sleep-seconds","0","--min-hold-cycles","1"])
        should_close, reason, diag = evaluate_close(self._obs(), 2, 100.05, "BULL", args)
        self.assertFalse(should_close)
        self.assertEqual(reason, "COST_NOT_COVERED_HOLD")
        self.assertLess(diag["net_unrealized_after_costs_usd"], diag["required_net_profit_usd"])

    def test_profit_target_closes(self):
        args = build_parser().parse_args(["--cycles","1","--sleep-seconds","0","--min-hold-cycles","1"])
        should_close, reason, diag = evaluate_close(self._obs(), 2, 101.0, "BULL", args)
        self.assertTrue(should_close)
        self.assertEqual(reason, "CLOSED_NET_PROFIT_TARGET")
        self.assertGreater(diag["net_unrealized_after_costs_usd"], 0)

    def test_smoke_safe_flags(self):
        with tempfile.TemporaryDirectory() as td:
            args = build_parser().parse_args(["--output-dir",td,"--overwrite","--cycles","5","--hours","0.0833","--sleep-seconds","0"])
            report = run(args)
            self.assertTrue(report["cost_aware_exit_gate_enabled"])
            self.assertFalse(report["cost_report_only"])
            self.assertTrue(report["cost_gate_enabled"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading"])

if __name__ == "__main__":
    unittest.main()
