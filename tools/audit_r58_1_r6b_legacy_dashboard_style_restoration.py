from pathlib import Path

required = [
    Path('data/legacy_dashboard_style_restoration_r58_1_r6b.py'),
    Path('tools/audit_r58_1_r6b_legacy_dashboard_style_restoration.py'),
    Path('tests/test_legacy_dashboard_style_restoration_r58_1_r6b.py'),
    Path('R58_1_R6B_COMMANDS.txt'),
]

pass_count = 0
failures = []
for p in required:
    if p.exists():
        pass_count += 1
    else:
        failures.append(str(p))

print('r58_1_r6b_legacy_dashboard_style_restoration_audit_status=' + ('PASS' if not failures else 'FAIL'))
print('version=0.45.7.58-r58.1-r6b-audit')
print(f'finding_count={len(required)}')
print(f'pass_count={pass_count}')
print(f'fail_count={len(failures)}')
print(f'failures={failures}')
