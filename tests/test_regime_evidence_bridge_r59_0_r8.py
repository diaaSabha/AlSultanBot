
import json,tempfile,unittest
from pathlib import Path
import data.adaptive_edge_router_r59_0 as router
class RegimeEvidenceBridgeR590R8Tests(unittest.TestCase):
 def setUp(self):
  self.td=tempfile.TemporaryDirectory(); router.DASHBOARD_DIR=Path(self.td.name); router.EVIDENCE_PATH=Path(self.td.name)/'r59_0_regime_evidence_latest.json'; router.BRIDGE_DECISION_PATH=Path(self.td.name)/'r59_0_regime_bridge_latest.json'
 def tearDown(self): self.td.cleanup()
 def write_evidence(self,regime): router.EVIDENCE_PATH.write_text(json.dumps({'evidence_available':True,'classifier_calibrated':True,'evidence_regime':regime,'version':'0.45.7.59-r59.0-r7b'}),encoding='utf-8')
 def test_bull_evidence_overrides_sideways(self):
  self.write_evidence('BULL'); edges=router.route_edges('SIDEWAYS',0.625); eth=[e for e in edges if e['edge_type']=='FUNDING_SHORT'][0]; trend=[e for e in edges if e['edge_type']=='TREND_BULL_LONG']; edge3=[e for e in edges if e['edge_type']=='VOLATILITY_PULLBACK'][0]
  self.assertTrue(all(e['regime_bridge_used'] for e in edges)); self.assertFalse(eth['allowed']); self.assertTrue(all(e['allowed'] for e in trend)); self.assertTrue(edge3['allowed']); self.assertEqual(edge3['resolved_regime'],'BULL')
 def test_sideways_without_mismatch_uses_sideways(self):
  self.write_evidence('SIDEWAYS'); edges=router.route_edges('SIDEWAYS',0.625); eth=[e for e in edges if e['edge_type']=='FUNDING_SHORT'][0]; edge3=[e for e in edges if e['edge_type']=='VOLATILITY_PULLBACK'][0]
  self.assertFalse(any(e['regime_bridge_used'] for e in edges)); self.assertTrue(eth['allowed']); self.assertFalse(edge3['allowed'])
 def test_contract_safety(self):
  c=router.bridge_contract(); self.assertTrue(c['dashboard_compatible']); self.assertFalse(c['dashboard_rebuild_required']); self.assertFalse(c['runner_logic_changed']); self.assertFalse(c['private_endpoint_used']); self.assertFalse(c['signed_request_used']); self.assertFalse(c['order_endpoint_used']); self.assertFalse(c['real_order_submitted']); self.assertFalse(c['live_trading'])
if __name__=='__main__': unittest.main()
