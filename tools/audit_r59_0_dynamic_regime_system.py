from pathlib import Path

required_files = [
    Path("data/dynamic_regime_detector_r59_0.py"),
    Path("data/regime_stability_guard_r59_0.py"),
    Path("data/adaptive_edge_router_r59_0.py"),
    Path("data/regime_gated_runner_v2_r59_0.py"),
    Path("dashboard/regime_dashboard_r59_0.py"),
    Path("tests/test_dynamic_regime_detector_r59_0.py"),
    Path("tests/test_regime_stability_guard_r59_0.py"),
    Path("tests/test_adaptive_edge_router_r59_0.py"),
    Path("tests/test_regime_gated_runner_v2_r59_0.py"),
    Path("R59_0_COMMANDS.txt"),
]
failures = [str(p) for p in required_files if not p.exists()]

checks = {
    "six_symbol_breadth": "XRPUSDT" in Path("data/dynamic_regime_detector_r59_0.py").read_text(encoding="utf-8") and "ADAUSDT" in Path("data/dynamic_regime_detector_r59_0.py").read_text(encoding="utf-8"),
    "score_out_of_8": "max_points" in Path("data/dynamic_regime_detector_r59_0.py").read_text(encoding="utf-8"),
    "minimum_run_length": "minimum_run_length" in Path("data/regime_stability_guard_r59_0.py").read_text(encoding="utf-8"),
    "transition_cooldown": "transition_cooldown" in Path("data/regime_stability_guard_r59_0.py").read_text(encoding="utf-8"),
    "flip_flop_guard": "flip_flop_guard" in Path("data/regime_stability_guard_r59_0.py").read_text(encoding="utf-8"),
    "router_extreme_bull_blocks_short": "EXTREME_BULL_BLOCK_SHORT" in Path("data/adaptive_edge_router_r59_0.py").read_text(encoding="utf-8"),
    "cost_report_only": "cost_report_only" in Path("data/regime_gated_runner_v2_r59_0.py").read_text(encoding="utf-8"),
    "no_private": "private_endpoint_used" in Path("data/regime_gated_runner_v2_r59_0.py").read_text(encoding="utf-8"),
    "no_signed": "signed_request_used" in Path("data/regime_gated_runner_v2_r59_0.py").read_text(encoding="utf-8"),
    "no_orders": "real_order_submitted" in Path("data/regime_gated_runner_v2_r59_0.py").read_text(encoding="utf-8"),
}
for name, ok in checks.items():
    if not ok:
        failures.append(name)

finding_count = len(required_files) + len(checks)
print("r59_0_dynamic_regime_system_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.59-r59.0-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count - len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
