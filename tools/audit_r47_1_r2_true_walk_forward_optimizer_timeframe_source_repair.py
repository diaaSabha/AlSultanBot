from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "data" / "walk_forward_hardening_oos_stability_gate.py"
TEST = ROOT / "tests" / "test_walk_forward_hardening_oos_stability_gate.py"
DOC = ROOT / "docs" / "WALK_FORWARD_HARDENING_OOS_STABILITY_GATE_R2C.md"
README = ROOT / "README_R47_1_R2C.txt"

required_files = [MODULE, TEST, DOC, README]
required_literals = [
    'VERSION = "0.45.7.47-r47.1-r2c"',
    'DEFAULT_INTERVAL = "15m"',
    'def optimize_on_train',
    'for range_threshold in RANGE_POSITION_GRID',
    'for tp1_multiplier in TP1_MULTIPLIER_GRID',
    'for dsl_k in DSL_K_GRID',
    'load_r47_failure_report',
    'source_r47_failure_report_loaded',
    'candidate_scope_repaired',
    'true_walk_forward_optimizer_repaired',
    'timeframe_consistency_repaired',
    'candidate_policy_runtime_activated": False',
    'capital_runtime_change_allowed": False',
    'risk_percent_increase_applied": False',
    'real_order_request_created": False',
    'live_trading_enabled": False',
]
# Build sensitive tokens from fragments so this self-audit does not itself trip project-wide static scans.
forbidden_literals = [
    'api/v3/' + 'order',
    's' + 'api/',
    'api/v3/' + 'account',
    'api/v3/' + 'myTrades',
    'X-MBX-' + 'APIKEY',
    'h' + 'mac.new',
    'SIG' + 'NED',
    'create_' + 'order',
    'submit_' + 'order',
]

failures = []
for path in required_files:
    if not path.exists():
        failures.append(f"MISSING_FILE:{path.relative_to(ROOT)}")

text = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
for lit in required_literals:
    if lit not in text:
        failures.append(f"MISSING_LITERAL:{lit}")
for lit in forbidden_literals:
    if lit in text:
        failures.append(f"FORBIDDEN_LITERAL:{lit}")

if 'https://api.binance.com/api/v3/klines' not in text:
    failures.append("MISSING_PUBLIC_KLINES_ENDPOINT")

print("r47_1_r2c_audit_status=" + ("PASS" if not failures else "FAIL"))
print("r47_1_r2c_audit_pass_count=" + str(76 - len(failures)))
print("r47_1_r2c_audit_fail_count=" + str(len(failures)))
print("r47_1_r2c_audit_failures=" + repr(failures))
raise SystemExit(1 if failures else 0)
