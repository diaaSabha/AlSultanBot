from pathlib import Path

required = [
    Path("dashboard/legacy_branded_dashboard_r59_0_r4b.py"),
    Path("tools/audit_r59_0_r4b_legacy_branded_dashboard.py"),
    Path("tests/test_legacy_branded_dashboard_r59_0_r4b.py"),
    Path("R59_0_R4B_COMMANDS.txt"),
]
failures = [str(p) for p in required if not p.exists()]
text = Path("dashboard/legacy_branded_dashboard_r59_0_r4b.py").read_text(encoding="utf-8") if Path("dashboard/legacy_branded_dashboard_r59_0_r4b.py").exists() else ""

tokens = [
    "LOGO_DATA_URI",
    "r59_0_r4b_legacy_branded_dashboard.html",
    "r59_0_r4_open_observations.csv",
    "r59_0_r4_closed_observations.csv",
    "r59_0_r4_cost_hold_ledger.csv",
    "r59_0_r4_portfolio_pnl_timeseries.csv",
    "r59_0_r4_regime_transition_ledger.csv",
    "r59_0_r4_edge_permission_ledger.csv",
    "Closed Observations",
    "Win Rate",
    "Net R",
    "Paper PnL",
    "Execution Locks",
    "runner_logic_changed",
    "restart_required",
    "real_order_submitted",
    "live_trading",
]
for token in tokens:
    if token not in text:
        failures.append(f"missing token: {token}")

finding_count = len(required) + len(tokens)
print("r59_0_r4b_legacy_branded_dashboard_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.59-r59.0-r4b-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
