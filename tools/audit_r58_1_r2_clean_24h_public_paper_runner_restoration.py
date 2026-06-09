"""Static audit for r58.1-r2 clean 24h public paper runner restoration."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "data" / "clean_24h_public_paper_runner_restoration_r58_1_r2.py"
TEST = ROOT / "tests" / "test_clean_24h_public_paper_runner_restoration_r58_1_r2.py"
VERSION = "0.45.7.58-r58.1-r2"


def finding(name: str, passed: bool, details: str = "") -> dict:
    return {"name": name, "passed": bool(passed), "details": details}


def main() -> int:
    findings = []
    source = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
    test_source = TEST.read_text(encoding="utf-8") if TEST.exists() else ""

    findings.append(finding("module_exists", MODULE.exists(), str(MODULE)))
    findings.append(finding("test_exists", TEST.exists(), str(TEST)))
    findings.append(finding("version_present", VERSION in source))
    findings.append(finding("paper_only_reported", '"paper_only"' in source and 'True' in source))
    findings.append(finding("public_data_only_reported", '"public_data_only"' in source and 'True' in source))
    findings.append(finding("binance_public_ticker_only", '"/api/v3/ticker/price"' in source))
    findings.append(finding("forbidden_order_routes_listed", "/api/v3/order" in source and "/fapi/v1/order" in source))
    findings.append(finding("route_guard_present", "assert_public_route_only" in source))
    findings.append(finding("no_order_request_created_flags_false", '"paper_order_request_created": False' in source and '"real_order_request_created": False' in source))
    findings.append(finding("no_private_endpoint_flags_false", '"private_endpoint_used": False' in source and '"signed_request_used": False' in source))
    findings.append(finding("accounting_invariant_function_present", "validate_accounting_row" in source))
    findings.append(finding("open_pnl_zero_when_no_open_positions", "open_pnl must be 0 when open_position_count is 0" in source))
    findings.append(finding("total_equals_open_plus_closed", "total_pnl must equal open_pnl + closed_pnl" in source))
    findings.append(finding("ttl5_shape_blocked", "TTL5 smoke shape cannot be used" in source))
    findings.append(finding("short_run_diagnostic_only_gate", "SHORT_RUN_DIAGNOSTIC_ONLY_NOT_24H_EVIDENCE" in source))
    findings.append(finding("minimum_approval_hours_24", "MIN_APPROVAL_HOURS = 24.0" in source))
    findings.append(finding("minimum_approval_cycles_present", "MIN_APPROVAL_CYCLES = 120" in source))
    findings.append(finding("offline_fixture_is_not_approval", '"offline_fixture_used"' in source and "network_used" in source and "approval_ready" in source))
    findings.append(finding("reentry_counter_present", "reentry_event_count" in source))
    findings.append(finding("close_before_accounting_comment", "final close is executed before final accounting row" in source))
    findings.append(finding("closed_positions_csv_created", "r58_1_r2_closed_paper_positions.csv" in source))
    findings.append(finding("open_positions_csv_created", "r58_1_r2_open_paper_positions.csv" in source))
    findings.append(finding("pnl_timeseries_csv_created", "r58_1_r2_portfolio_pnl_timeseries.csv" in source))
    findings.append(finding("fetch_manifest_created", "r58_1_r2_public_fetch_manifest.csv" in source))
    findings.append(finding("runtime_contract_created", "r58_1_r2_runtime_contract.json" in source))
    findings.append(finding("unit_tests_cover_no_double_count", "test_close_cycle_does_not_double_count_pnl" in test_source))
    findings.append(finding("unit_tests_cover_short_smoke_hold", "test_short_smoke_is_diagnostic_only_not_approval_ready" in test_source))
    findings.append(finding("unit_tests_cover_reentry", "test_reentry_after_controlled_close" in test_source))
    findings.append(finding("no_real_order_send_function", "send_order" not in source and "create_order" not in source))
    findings.append(finding("no_api_key_required_true", '"api_key_required": False' in source and '"api_key_used": False' in source))

    fail = [f for f in findings if not f["passed"]]
    report = {
        "audit_status": "PASS" if not fail else "FAIL",
        "version": f"{VERSION}-audit",
        "finding_count": len(findings),
        "pass_count": len(findings) - len(fail),
        "fail_count": len(fail),
        "failures": fail,
        "findings": findings,
    }
    out = ROOT / "memory" / "auto_edge_discovery_engine_r56" / "r58_1_r2_clean_24h_public_paper_runner_restoration_audit.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(f"r58_1_r2_clean_24h_public_paper_runner_restoration_audit_status={report['audit_status']}")
    print(f"version={report['version']}")
    print(f"finding_count={report['finding_count']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={report['failures']}")
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
