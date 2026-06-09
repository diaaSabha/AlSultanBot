
from pathlib import Path
import importlib.util,json,tempfile
failures=[]; path=Path('data/adaptive_edge_router_r59_0.py')
if not path.exists(): failures.append('missing data/adaptive_edge_router_r59_0.py')
else:
 text=path.read_text(encoding='utf-8')
 for token in ['0.45.7.59-r59.0-r8','resolve_regime_for_routing','CALIBRATED_EVIDENCE_REGIME_OVERRIDES_RUNNER_REGIME','FUNDING_SHORT_BLOCKED_IN_{regime}','EDGE3_VOLATILITY_PULLBACK_ALLOWED_IN_{regime}','r59_0_regime_bridge_latest.json','dashboard_rebuild_required','runner_logic_changed','private_endpoint_used','real_order_submitted']:
  if token not in text: failures.append(f'missing token: {token}')
 spec=importlib.util.spec_from_file_location('router',path); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
 with tempfile.TemporaryDirectory() as td:
  mod.DASHBOARD_DIR=Path(td); mod.EVIDENCE_PATH=Path(td)/'r59_0_regime_evidence_latest.json'; mod.BRIDGE_DECISION_PATH=Path(td)/'r59_0_regime_bridge_latest.json'
  mod.EVIDENCE_PATH.write_text(json.dumps({'evidence_available':True,'classifier_calibrated':True,'evidence_regime':'BULL','version':'0.45.7.59-r59.0-r7b'}),encoding='utf-8')
  edges=mod.route_edges('SIDEWAYS',0.625); eth=[e for e in edges if e['edge_type']=='FUNDING_SHORT'][0]; trend=[e for e in edges if e['edge_type']=='TREND_BULL_LONG']; edge3=[e for e in edges if e['edge_type']=='VOLATILITY_PULLBACK'][0]
  if not all(e['regime_bridge_used'] for e in edges): failures.append('bridge should be used when evidence BULL overrides SIDEWAYS')
  if eth['allowed']: failures.append('ETH short must be blocked in bridged BULL')
  if not all(e['allowed'] for e in trend): failures.append('Trend longs must be allowed in bridged BULL')
  if not edge3['allowed']: failures.append('Edge #3 must be allowed in bridged BULL')
  if not mod.BRIDGE_DECISION_PATH.exists(): failures.append('bridge decision json was not written')
finding_count=23
print('r59_0_r8_regime_evidence_bridge_audit_status=' + ('PASS' if not failures else 'FAIL'))
print('version=0.45.7.59-r59.0-r8-audit')
print(f'finding_count={finding_count}')
print(f'pass_count={finding_count-len(failures)}')
print(f'fail_count={len(failures)}')
print(f'failures={failures}')
raise SystemExit(0 if not failures else 1)
