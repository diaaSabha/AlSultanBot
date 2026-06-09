import unittest
from data.adaptive_edge_router_r59_0 import route_edges, edge3_policy_contract

def edge3(regime): return [r for r in route_edges(regime, 0.625) if r['edge_type'] == 'VOLATILITY_PULLBACK'][0]
def eth(regime): return [r for r in route_edges(regime, 0.625) if r['edge_type'] == 'FUNDING_SHORT'][0]

class RegimeCorrectEdge3RouterR590R6Tests(unittest.TestCase):
    def test_edge3_blocked_in_sideways(self):
        r = edge3('SIDEWAYS')
        self.assertFalse(r['allowed']); self.assertEqual(r['decision'], 'BLOCKED'); self.assertEqual(r['risk_multiplier'], 0.0)
        self.assertIn('MOVEMENT_TOO_SMALL_VS_COST', r['reason'])
    def test_edge3_allowed_in_correct_regimes(self):
        for regime in ['HIGH_VOLATILITY', 'BEAR', 'EXTREME_BULL', 'BULL']:
            with self.subTest(regime=regime):
                r = edge3(regime); self.assertTrue(r['allowed']); self.assertGreater(r['risk_multiplier'], 0.0)
    def test_sideways_keeps_eth_primary_edge_only(self):
        self.assertTrue(eth('SIDEWAYS')['allowed']); self.assertFalse(edge3('SIDEWAYS')['allowed'])
        trend = [r for r in route_edges('SIDEWAYS', 0.625) if r['edge_type'] == 'TREND_BULL_LONG']
        self.assertTrue(all(not r['allowed'] for r in trend))
    def test_contract_safety_flags(self):
        c = edge3_policy_contract()
        self.assertTrue(c['dashboard_compatible']); self.assertTrue(c['paper_only'])
        self.assertFalse(c['private_endpoint_used']); self.assertFalse(c['signed_request_used']); self.assertFalse(c['order_endpoint_used'])
        self.assertFalse(c['real_order_submitted']); self.assertFalse(c['live_trading'])
if __name__ == '__main__': unittest.main()
