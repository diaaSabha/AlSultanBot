
from pathlib import Path

required = [
    Path("data/persistent_dark_logo_dashboard_r58_1_r6d.py"),
    Path("tools/audit_r58_1_r6d_persistent_dark_logo_dashboard.py"),
    Path("tests/test_persistent_dark_logo_dashboard_r58_1_r6d.py"),
    Path("assets/alsultan_trading_logo.png"),
    Path("R58_1_R6D_COMMANDS.txt"),
]

failures = [str(p) for p in required if not p.exists()]
print("r58_1_r6d_persistent_dark_logo_dashboard_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.58-r58.1-r6d-audit")
print(f"finding_count={len(required)}")
print(f"pass_count={len(required)-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
