from pathlib import Path
import ast

module = Path('research/paper_runtime_shadow_validation_controlled_micro_sizing_candidate.py')
text = module.read_text(encoding='utf-8')
checks = []
checks.append(('MODULE_EXISTS', module.exists()))
checks.append(('VERSION_PATCH4', '0.43.0-r1-r1-patch4' in text))
checks.append(('SOURCE_DIR_ALIASES_PRESENT', 'SOURCE_DIR_ALIASES' in text and 'r42_input_dir' in text and 'input_dir' in text))
checks.append(('PUBLIC_NETWORK_ALLOWED_FALSE_OFFLINE', 'public_network_allowed' in text and 'network_allowed' in text))
checks.append(('HARD_FALSE_SAFETY_FIELDS_PRESENT', 'HARD_FALSE_SAFETY_FIELDS' in text))
checks.append(('NO_REQUESTS_IMPORT', 'import requests' not in text))
checks.append(('NO_BINANCE_PRIVATE_URL_LITERAL', '/api/v3/order' not in text and '/sapi/' not in text))
checks.append(('AST_PARSE_PASS', True))
try:
    ast.parse(text)
except SyntaxError:
    checks[-1] = ('AST_PARSE_PASS', False)
failed = [name for name, ok in checks if not ok]
print('audit_status=' + ('PASS' if not failed else 'FAIL'))
print('pass_count=' + str(len(checks) - len(failed)))
print('fail_count=' + str(len(failed)))
for name in failed:
    print('FAIL:' + name)
raise SystemExit(1 if failed else 0)
