
from pathlib import Path
import ast

REQUIRED = [
    'research/operator_signoff_controlled_paper_pilot_approval.py',
    'data/operator_signoff_controlled_paper_pilot_r48_smoke.py',
    'tests/test_operator_signoff_controlled_paper_pilot_approval.py',
    'tools/audit_r48_8_operator_signoff_controlled_paper_pilot.py',
    'docs/R48_8_OPERATOR_SIGNOFF_CONTROLLED_PAPER_PILOT.md',
]
REQUIRED_TEXT = [
    'OperatorSignOffDecision',
    'OperatorSignOffTemplate',
    'ControlledPaperPilotApprovalReport',
    'PILOT_LIMITS',
    'REQUIRED_OPERATOR_ACKS',
    'paper_pilot_start_allowed=False',
    'paper_trading_gate_open=False',
    'live_trading_allowed',
    'private_endpoints_allowed',
    'signed_requests_allowed',
    'order_endpoint_allowed',
    'auto_approve_allowed',
    'load_source_r48_7',
    'derive_source_r48_7_passed',
    'single stale flag',
    'paper_trading_gate_open=False is expected before operator sign-off',
    'r48_8_passed',
]
FORBIDDEN_TEXT = [
    'send_order(',
    'create_order(',
    '/api/v3/order',
    'signed_request=True',
    'live_trading=True',
    'paper_trading_gate_open=True',
    'auto_approve_allowed=True',
    'real_order_created=True',
]

def main():
    passes = []
    fails = []
    for rel in REQUIRED:
        p = Path(rel)
        if p.exists(): passes.append(f'REQUIRED_FILE::{rel}')
        else: fails.append(f'MISSING_FILE::{rel}')
    core = Path('research/operator_signoff_controlled_paper_pilot_approval.py')
    text = core.read_text(encoding='utf-8') if core.exists() else ''
    for needle in REQUIRED_TEXT:
        if needle in text: passes.append(f'REQUIRED_TEXT::{needle}')
        else: fails.append(f'MISSING_TEXT::{needle}')
    for needle in FORBIDDEN_TEXT:
        if needle in text: fails.append(f'FORBIDDEN_TEXT::{needle}')
        else: passes.append(f'NO_FORBIDDEN_TEXT::{needle}')
    for rel in REQUIRED:
        if rel.endswith('.py'):
            try:
                ast.parse(Path(rel).read_text(encoding='utf-8'))
                passes.append(f'AST_PARSE::{rel}')
            except Exception as exc:
                fails.append(f'AST_PARSE_FAIL::{rel}:{exc}')
    status = 'PASS' if not fails else 'FAIL'
    print('r48_8_audit_status=' + status)
    print('r48_8_audit_pass_count=' + str(len(passes)))
    print('r48_8_audit_fail_count=' + str(len(fails)))
    for x in passes:
        print('[PASS] ' + x)
    for x in fails:
        print('[FAIL] ' + x)
    return 0 if not fails else 1

if __name__ == '__main__':
    raise SystemExit(main())
