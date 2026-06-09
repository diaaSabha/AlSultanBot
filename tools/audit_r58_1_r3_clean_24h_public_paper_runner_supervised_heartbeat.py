"""Audit for AlSultanBot r58.1-r3 Clean 24H Public Paper Runner + Supervised Heartbeat Restoration."""
from __future__ import annotations

import ast
from pathlib import Path
from typing import List, Tuple

VERSION = "0.45.7.58-r58.1-r3-audit"
ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "data" / "clean_24h_public_paper_runner_supervised_heartbeat_r58_1_r3.py"
R2_MODULE = ROOT / "data" / "clean_24h_public_paper_runner_restoration_r58_1_r2.py"
DASHBOARD = ROOT / "dashboard" / "r58_1_r3_public_paper_heartbeat_dashboard.py"
TESTS = ROOT / "tests" / "test_clean_24h_public_paper_runner_supervised_heartbeat_r58_1_r3.py"


def check(condition: bool, name: str, failures: List[str]) -> None:
    if not condition:
        failures.append(name)


def main() -> int:
    failures: List[str] = []
    checks: List[Tuple[bool, str]] = []

    checks.append((MODULE.exists(), "MODULE_EXISTS"))
    checks.append((R2_MODULE.exists(), "R2_CLEAN_RUNNER_BASE_INCLUDED"))
    checks.append((DASHBOARD.exists(), "DASHBOARD_EXISTS"))
    checks.append((TESTS.exists(), "TESTS_EXIST"))

    source = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
    dashboard_source = DASHBOARD.read_text(encoding="utf-8") if DASHBOARD.exists() else ""
    tree = ast.parse(source) if source else ast.Module(body=[], type_ignores=[])
    functions = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}

    required_strings = [
        "0.45.7.58-r58.1-r3",
        "Clean 24H Public Paper Runner + Supervised Heartbeat Restoration",
        "r58_1_r3_clean_24h_public_paper_runner_supervised_heartbeat",
        "r58_1_r3_supervised_heartbeat.json",
        "r58_1_r3_runtime_status.json",
        "r58_1_r3_heartbeat_history.csv",
        "dashboard_snapshot.html",
        "latest_supervised_heartbeat.json",
        "latest_runtime_status.json",
        "r58_1_realtime_24h_public_paper_runner_ttl5",
        "supervised_heartbeat_active",
        "strategy_logic_change_from_r58_1_r2",
        "paper_only",
        "public_data_only",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "real_order_submitted",
        "live_trading",
        "ttl5_smoke_runner_used",
        "accounting_invariant_passed",
        "KeyboardInterrupt",
    ]
    for text in required_strings:
        checks.append((str(text) in source, f"STRING_PRESENT_{str(text)[:48]}"))

    required_functions = [
        "run_supervised_runner",
        "build_config_from_args",
        "build_heartbeat_row",
        "build_runtime_status",
        "build_dashboard_status",
        "render_dashboard_snapshot",
        "write_live_artifacts",
        "build_final_report",
        "main",
    ]
    for name in required_functions:
        checks.append((name in functions, f"FUNCTION_PRESENT_{name}"))

    checks.append(("urllib.request" not in source, "R3_DOES_NOT_ADD_NEW_NETWORK_CLIENT"))
    checks.append(("/api/v3/order" not in source, "R3_SOURCE_DOES_NOT_CALL_ORDER_ROUTE"))
    checks.append(("signed" in source.lower(), "SIGNED_REQUEST_FLAG_PRESENT"))
    checks.append(("api_key_required" in source, "API_KEY_REQUIRED_FALSE_PRESENT"))
    checks.append(("no_real_orders" in source, "NO_REAL_ORDERS_CONTRACT_PRESENT"))
    checks.append(("no_budget_expansion" in source, "NO_BUDGET_EXPANSION_CONTRACT_PRESENT"))
    checks.append(("streamlit" in dashboard_source, "STREAMLIT_DASHBOARD_INCLUDED"))
    checks.append(("latest_supervised_heartbeat.json" in dashboard_source, "DASHBOARD_READS_HEARTBEAT"))
    checks.append(("no network calls" in dashboard_source.lower(), "DASHBOARD_NO_NETWORK_DECLARATION"))

    for condition, name in checks:
        check(condition, name, failures)

    print("r58_1_r3_clean_24h_public_paper_runner_supervised_heartbeat_audit_status=" + ("PASS" if not failures else "FAIL"))
    print(f"version={VERSION}")
    print(f"finding_count={len(checks)}")
    print(f"pass_count={len(checks) - len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
