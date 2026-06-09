from pathlib import Path
required = [
    Path("data/regime_gated_runner_v2_r59_0_r4.py"),
    Path("data/dynamic_regime_detector_r59_0.py"),
    Path("data/regime_stability_guard_r59_0.py"),
    Path("data/adaptive_edge_router_r59_0.py"),
    Path("tests/test_cost_aware_observation_exit_gate_r59_0_r4.py"),
    Path("tools/audit_r59_0_r4_cost_aware_exit_gate.py"),
    Path("R59_0_R4_COMMANDS.txt"),
]
failures = [str(p) for p in required if not p.exists()]
text = Path("data/regime_gated_runner_v2_r59_0_r4.py").read_text(encoding="utf-8") if Path("data/regime_gated_runner_v2_r59_0_r4.py").exists() else ""
tokens = ["cost_aware_exit_gate_enabled","COST_NOT_COVERED_HOLD","CLOSED_NET_PROFIT_TARGET","CLOSED_MAX_TTL_COST_NOT_COVERED","CLOSED_REGIME_INVALIDATION","gross_unrealized_pnl_usd","net_unrealized_after_costs_usd","estimated_round_trip_cost_usd","private_endpoint_used","signed_request_used","order_endpoint_used","real_order_submitted","live_trading"]
for token in tokens:
    if token not in text:
        failures.append(f"missing token: {token}")
finding_count = len(required) + len(tokens)
print("r59_0_r4_cost_aware_exit_gate_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.59-r59.0-r4-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
