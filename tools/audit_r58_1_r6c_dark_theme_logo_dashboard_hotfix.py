from pathlib import Path
required = [
    Path('data/dark_theme_logo_dashboard_hotfix_r58_1_r6c.py'),
    Path('tools/audit_r58_1_r6c_dark_theme_logo_dashboard_hotfix.py'),
    Path('tests/test_dark_theme_logo_dashboard_hotfix_r58_1_r6c.py'),
    Path('R58_1_R6C_COMMANDS.txt'),
]
failures = [str(p) for p in required if not p.exists()]
pass_count = len(required) - len(failures)
print('r58_1_r6c_dark_theme_logo_dashboard_hotfix_audit_status=' + ('PASS' if not failures else 'FAIL'))
print('version=0.45.7.58-r58.1-r6c-audit')
print(f'finding_count={len(required)}')
print(f'pass_count={pass_count}')
print(f'fail_count={len(failures)}')
print(f'failures={failures}')
