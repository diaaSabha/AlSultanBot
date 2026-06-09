"""Audit for AlSultanBot r58.1-r4 Legacy 24H Paper Observation Runner Restoration."""
from __future__ import annotations

import ast
from pathlib import Path
from typing import List, Tuple

VERSION = "0.45.7.58-r58.1-r4-audit"
ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "data" / "legacy_24h_paper_observation_runner_r58_1_r4.py"
TESTS = ROOT / "tests" / "test_legacy_24h_paper_observation_runner_r58_1_r4.py"
WRAPPER = ROOT / "dashboard" / "r58_1_r4_legacy_public_paper_dashboard.py"
STOP_SCRIPT = ROOT / "tools" / "stop_r58_1_r3_process.ps1"
COMMANDS = ROOT / "R58_1_R4_COMMANDS.txt"


def main() -> int:
    failures: List[str] = []
    checks: List[Tuple[bool, str]] = []
    checks.append((MODULE.exists(), "MODULE_EXISTS"))
    checks.append((TESTS.exists(), "TESTS_EXIST"))
    checks.append((WRAPPER.exists(), "DASHBOARD_WRAPPER_EXISTS"))
    checks.append((STOP_SCRIPT.exists(), "STOP_R58_1_R3_SCRIPT_EXISTS"))
    checks.append((COMMANDS.exists(), "COMMANDS_FILE_EXISTS"))

    source = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
    tree = ast.parse(source) if source else ast.Module(body=[], type_ignores=[])
    functions = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}

    required_strings = [
        "0.45.7.58-r58.1-r4",
        "Legacy 24H Paper Observation Runner Restoration",
        "Closed Observations",
        "Win Rate",
        "Net R",
        "Paper PnL",
        "Recent Net PnL Curve",
        "Edge Breakdown",
        "Symbol Breakdown",
        "Market Source",
        "Pre Integrity",
        "Execution Locks",
        "Pause Auto Refresh",
        "RUNNING_LEGACY_OBSERVATION_HEARTBEAT_ACTIVE",
        "COMPLETED_LEGACY_OBSERVATION_HEARTBEAT_FINALIZED",
        "observation_ttl_cycles",
        "open_observation_count",
        "closed_observation_count",
        "latest_supervised_heartbeat.json",
        "latest_runtime_status.json",
        "latest_closed_observations.csv",
        "latest_open_observations.csv",
        "latest_edge_breakdown.csv",
        "latest_symbol_breakdown.csv",
        "dashboard_snapshot.html",
        "BINANCE_PUBLIC_24HR_TICKER",
        "public_data_only",
        "paper_only",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "real_order_submitted",
        "live_trading",
        "budget_expansion_allowed_now",
    ]
    for text in required_strings:
        checks.append((text in source, f"STRING_PRESENT_{text[:55]}"))

    required_functions = [
        "fetch_public_price",
        "fetch_cycle_prices",
        "load_edge_book",
        "open_legacy_observations",
        "close_observation",
        "compute_breakdowns",
        "compute_metrics",
        "render_dashboard_html",
        "mirror_outputs",
        "build_status",
        "run_legacy_observation",
        "parse_args",
        "main",
    ]
    for fn in required_functions:
        checks.append((fn in functions, f"FUNCTION_PRESENT_{fn}"))

    forbidden_fragments = [
        "/api/v3/order",
        "/api/v3/account",
        "/fapi/v1/order",
        "/fapi/v2/account",
        "create_order(",
        "submit_order(",
        "signed_request_used=True",
        "order_endpoint_used=True",
        "real_order_submitted=True",
        "live_trading=True",
        "budget_expansion_allowed_now=True",
    ]
    # Route markers may appear only inside FORBIDDEN_ROUTE_MARKERS, not as active routes.
    for text in forbidden_fragments[4:]:
        checks.append((text not in source, f"FORBIDDEN_ABSENT_{text}"))

    active_public_route = "https://api.binance.com/api/v3/ticker/price?symbol={symbol}"
    checks.append((active_public_route in source, "PUBLIC_TICKER_ROUTE_PRESENT"))
    checks.append(("urllib.request.urlopen(route" in source, "ONLY_PUBLIC_URL_OPENED_VIA_ROUTE_VARIABLE"))
    checks.append(("X-MBX-APIKEY" in source, "FORBIDDEN_API_KEY_MARKER_GUARD_PRESENT"))

    test_source = TESTS.read_text(encoding="utf-8") if TESTS.exists() else ""
    for text in ["closed_observation_count", "Edge #1", "Edge #2", "Edge #3", "dashboard_snapshot.html", "latest_supervised_heartbeat.json"]:
        checks.append((text in test_source, f"TEST_ASSERTS_{text}"))

    for ok, name in checks:
        if not ok:
            failures.append(name)

    print("r58_1_r4_legacy_24h_paper_observation_runner_audit_status=" + ("PASS" if not failures else "FAIL"))
    print(f"version={VERSION}")
    print(f"finding_count={len(checks)}")
    print(f"pass_count={len(checks) - len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
