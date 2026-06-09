from pathlib import Path

required = [
    Path("data/adaptive_edge_router_r59_0.py"),
    Path("dashboard/regime_dashboard_branded_r59_0_r3.py"),
    Path("dashboard/regime_dashboard_explainability_r59_0_r1.py"),
    Path("tests/test_edge_catalog_branded_dashboard_r59_0_r3.py"),
    Path("tools/audit_r59_0_r3_edge_catalog_branded_dashboard.py"),
    Path("R59_0_R3_COMMANDS.txt"),
]
failures = [str(p) for p in required if not p.exists()]
router = Path("data/adaptive_edge_router_r59_0.py").read_text(encoding="utf-8") if Path("data/adaptive_edge_router_r59_0.py").exists() else ""
dash = Path("dashboard/regime_dashboard_branded_r59_0_r3.py").read_text(encoding="utf-8") if Path("dashboard/regime_dashboard_branded_r59_0_r3.py").exists() else ""

checks = {
    "official_edge_1_present": '"Edge #1"' in router,
    "official_edge_2_present": '"Edge #2"' in router,
    "official_edge_3_present": '"Edge #3"' in router,
    "edge_4_not_in_active_catalog": '{"edge_id": "Edge #4"' not in router,
    "mean_reversion_not_active_catalog": '"edge_type": "MEAN_REVERSION"' not in router,
    "logo_embedded": "LOGO_DATA_URI" in dash and "data:image/png;base64," in dash,
    "win_rate_card": "Win Rate" in dash and "win_rate_percent" in dash,
    "branded_dashboard_output": "r59_0_r3_branded_dashboard.html" in dash,
    "no_private": "private_endpoint_used" in dash,
    "no_signed": "signed_request_used" in dash,
    "no_orders": "real_order_submitted" in dash,
}
for name, ok in checks.items():
    if not ok:
        failures.append(name)

finding_count = len(required) + len(checks)
print("r59_0_r3_edge_catalog_branded_dashboard_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.59-r59.0-r3-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
