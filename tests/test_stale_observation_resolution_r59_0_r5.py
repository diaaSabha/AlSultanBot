import json, tempfile, unittest
from pathlib import Path
from data.regime_gated_runner_v2_r59_0_r5 import build_parser, run

class StaleObservationResolutionR590R5Tests(unittest.TestCase):
    def test_stale_loss_closes_and_dashboard_compat_files_exist(self):
        with tempfile.TemporaryDirectory() as td:
            args = build_parser().parse_args(['--output-dir', td, '--overwrite', '--cycles', '36', '--sleep-seconds', '0', '--fee-bps-round-trip', '7', '--spread-bps-round-trip', '2', '--slippage-bps-round-trip', '2', '--minimum-net-profit-usd', '0.05', '--cost-coverage-multiplier', '1.0', '--min-hold-cycles', '2', '--max-ttl-cycles', '8', '--stale-grace-cycles', '2', '--stale-max-loss-usd', '0.25', '--market-mode', 'fixture', '--no-latest-publish'])
            status = run(args); out = Path(td)
            self.assertTrue(status['slot_freeze_protection_enabled'])
            self.assertTrue(status['duplicate_open_prevention_enabled'])
            self.assertGreaterEqual(status['stale_closed_count'], 1)
            self.assertGreaterEqual(status['slot_freeze_prevented_count'], 1)
            for name in ['r59_0_r4_open_observations.csv','r59_0_r4_closed_observations.csv','r59_0_r4_cost_hold_ledger.csv','r59_0_r4_portfolio_pnl_timeseries.csv']:
                self.assertTrue((out/name).exists())
            self.assertIn('CLOSED_STALE_MAX_TTL_LOSS_LIMIT', (out/'r59_0_r4_closed_observations.csv').read_text(encoding='utf-8'))
            latest=json.loads((out/'latest_runtime_status.json').read_text(encoding='utf-8'))
            self.assertFalse(latest['real_order_submitted']); self.assertFalse(latest['live_trading'])
    def test_profit_target_still_requires_net_cost_coverage(self):
        with tempfile.TemporaryDirectory() as td:
            args = build_parser().parse_args(['--output-dir', td, '--overwrite', '--cycles', '18', '--sleep-seconds', '0', '--fee-bps-round-trip', '7', '--spread-bps-round-trip', '2', '--slippage-bps-round-trip', '2', '--minimum-net-profit-usd', '0.05', '--cost-coverage-multiplier', '1.0', '--min-hold-cycles', '2', '--max-ttl-cycles', '20', '--stale-max-loss-usd', '0.50', '--market-mode', 'fixture', '--no-latest-publish'])
            status = run(args)
            self.assertGreaterEqual(status['closed_observation_count'], 1)
            closed=(Path(td)/'r59_0_r4_closed_observations.csv').read_text(encoding='utf-8')
            self.assertIn('CLOSED_NET_PROFIT_TARGET', closed)
            self.assertNotIn('CLOSED_STALE_MAX_TTL_COST_NOT_COVERED', closed)
if __name__ == '__main__': unittest.main()
