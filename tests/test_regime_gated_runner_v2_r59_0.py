import tempfile
import unittest
from data.regime_gated_runner_v2_r59_0 import build_parser, run

class RegimeGatedRunnerV2R590Tests(unittest.TestCase):
    def test_smoke_run_is_paper_only_safe(self):
        with tempfile.TemporaryDirectory() as td:
            args = build_parser().parse_args([
                "--output-dir", td,
                "--overwrite",
                "--cycles", "5",
                "--hours", "0.0833",
                "--sleep-seconds", "0",
            ])
            report = run(args)
            self.assertTrue(report["dynamic_regime_detector_enabled"])
            self.assertTrue(report["regime_confidence_engine_enabled"])
            self.assertTrue(report["regime_stability_guard_enabled"])
            self.assertTrue(report["adaptive_edge_router_enabled"])
            self.assertTrue(report["cost_report_only"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading"])

if __name__ == "__main__":
    unittest.main()
