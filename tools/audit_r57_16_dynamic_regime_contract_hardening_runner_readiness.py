from __future__ import annotations
import ast
from pathlib import Path

FILES = [
    Path('data/dynamic_regime_contract_hardening_runner_readiness_r57_16.py'),
    Path('tests/test_dynamic_regime_contract_hardening_runner_readiness_r57_16.py'),
    Path('dashboard/r57_12_r1_read_only_dashboard.py'),
    Path('docs/R57_16_DYNAMIC_REGIME_CONTRACT_HARDENING_RUNNER_READINESS.md'),
]
REQUIRED_STRINGS = [
    'VERSION = "0.45.7.57-r57.16"',
    'EXTREME_BULL',
    'no_breadth_only_rule_created',
    'profit_locking_hwm_created',
    'runner_start_allowed',
    'activation_allowed',
    'real_order_request_created',
    'live_trading',
    'REPORT_FILE',
    'build_dashboard_payload',
]

def main():
    failures=[]
    pass_count=0
    for p in FILES:
        if p.exists(): pass_count+=1
        else: failures.append(f'MISSING_FILE:{p}')
    for p in [FILES[0], Path('dashboard/r57_12_r1_read_only_dashboard.py')]:
        if p.exists():
            try:
                ast.parse(p.read_text(encoding='utf-8'))
                pass_count+=1
            except SyntaxError as e:
                failures.append(f'SYNTAX_ERROR:{p}:{e}')
    joined='\n'.join(p.read_text(encoding='utf-8') for p in FILES if p.exists())
    for s in REQUIRED_STRINGS:
        if s in joined: pass_count+=1
        else: failures.append(f'MISSING_REQUIRED_STRING:{s}')
    status='PASS' if not failures else 'FAIL'
    print(f'r57_16_dynamic_regime_contract_hardening_runner_readiness_audit_status={status}')
    print(f'overall_status={status}')
    print('version=0.45.7.57-r57.16-audit')
    print(f'finding_count={pass_count+len(failures)}')
    print(f'pass_count={pass_count}')
    print(f'fail_count={len(failures)}')
    print(f'failures={failures}')
    return 0 if not failures else 1
if __name__=='__main__':
    raise SystemExit(main())
