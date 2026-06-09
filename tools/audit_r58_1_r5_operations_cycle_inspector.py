"""Audit for AlSultanBot r58.1-r5 Operations Cycle Inspector."""
from __future__ import annotations

import ast
from pathlib import Path

MODULE_PATH = Path("data/operations_cycle_inspector_r58_1_r5.py")
TEST_PATH = Path("tests/test_operations_cycle_inspector_r58_1_r5.py")

REQUIRED_STRINGS = [
    "Operations Cycle Inspector",
    "Read-Only Runtime Forensics",
    "network_used_by_inspector",
    "runner_logic_changed",
    "latest_supervised_heartbeat.json",
    "latest_runtime_status.json",
    "latest_closed_observations.csv",
    "r58_1_r5_selected_cycle_summary.csv",
    "r58_1_r5_selected_events.csv",
    "operations_inspection_dashboard.html",
    "FORBIDDEN_TRUE_FLAGS",
    "compute_accounting_checks",
    "compute_heartbeat_checks",
    "compute_lock_checks",
    "build_cycle_summary",
    "build_event_log",
    "--last-cycles",
    "--from-cycle",
    "--to-cycle",
    "--watch",
]

FORBIDDEN_STRINGS = [
    "urllib.request",
    "requests.",
    "api/v3/order",
    "signature=",
    "X-MBX-APIKEY",
    "subprocess.Popen",
    "Stop-Process",
    "send_order",
    "create_order",
    "place_order",
]


def main() -> None:
    findings = []
    failures = []

    def check(name: str, passed: bool, detail: str = "") -> None:
        findings.append((name, passed, detail))
        if not passed:
            failures.append({"finding": name, "detail": detail})

    check("module_exists", MODULE_PATH.exists(), str(MODULE_PATH))
    check("test_exists", TEST_PATH.exists(), str(TEST_PATH))

    source = MODULE_PATH.read_text(encoding="utf-8") if MODULE_PATH.exists() else ""
    try:
        ast.parse(source)
        syntax_ok = True
    except SyntaxError as exc:
        syntax_ok = False
        failures.append({"finding": "module_syntax_valid", "detail": str(exc)})
    check("module_syntax_valid", syntax_ok)

    for text in REQUIRED_STRINGS:
        check(f"required_text_present::{text}", text in source)
    for text in FORBIDDEN_STRINGS:
        check(f"forbidden_text_absent::{text}", text not in source)

    check("read_only_claim_present", "No Network / No Runner Logic Change / No Orders" in source)
    check("local_file_defaults_present", "r58_1_dashboard_latest" in source and "r58_1_r4_legacy_24h_paper_observation_runner" in source)
    check("html_output_present", "render_html" in source and "meta http-equiv" in source)
    check("snapshot_support_present", "snapshot_label" in source and "snapshots" in source)
    check("watch_support_present", "while True" in source and "interval_seconds" in source)
    check("cycle_filter_support_present", "row_in_cycle_range" in source and "infer_cycle_range" in source)
    check("execution_locks_checked", "locks_clean" in source and "EXECUTION_LOCK_VIOLATION" in source)
    check("accounting_invariant_checked", "ACCOUNTING_INVARIANT_FAILED" in source and "bad_accounting_cycles" in source)

    pass_count = sum(1 for _, passed, _ in findings if passed)
    fail_count = len(findings) - pass_count
    status = "PASS" if fail_count == 0 and not failures else "FAIL"
    print(f"r58_1_r5_operations_cycle_inspector_audit_status={status}")
    print("version=0.45.7.58-r58.1-r5-audit")
    print(f"finding_count={len(findings)}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={fail_count}")
    print(f"failures={failures}")
    if status != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
