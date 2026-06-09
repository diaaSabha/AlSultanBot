
from pathlib import Path

required = [
    Path("dashboard/regime_dashboard_explainability_r59_0_r1.py"),
    Path("tools/audit_r59_0_r1_ledger_dashboard_explainability.py"),
    Path("tests/test_ledger_dashboard_explainability_r59_0_r1.py"),
    Path("R59_0_R1_COMMANDS.txt"),
]
failures = [str(p) for p in required if not p.exists()]
text = required[0].read_text(encoding="utf-8") if required[0].exists() else ""
tokens = [
    "runner_logic_changed", "detector_logic_changed", "router_logic_changed",
    "allowed_edge_count", "reduced_edge_count", "blocked_edge_count",
    "blocked_short_count", "reason_for_block", "private_endpoint_used",
    "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading",
]
for token in tokens:
    if token not in text:
        failures.append(f"missing token: {token}")
finding_count = len(required) + len(tokens)
print("r59_0_r1_ledger_dashboard_explainability_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.59-r59.0-r1-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count - len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
