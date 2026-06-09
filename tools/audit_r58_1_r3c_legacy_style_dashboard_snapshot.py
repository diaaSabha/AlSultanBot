"""Audit for AlSultanBot r58.1-r3c Legacy-Style Dashboard Snapshot / Watch Hotfix."""
from __future__ import annotations

import ast
from pathlib import Path
from typing import List, Tuple

VERSION = "0.45.7.58-r58.1-r3c-audit"
ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "data" / "legacy_style_dashboard_snapshot_r58_1_r3c.py"
DASHBOARD_WRAPPER = ROOT / "dashboard" / "r58_1_r3c_legacy_style_public_paper_dashboard.py"
TESTS = ROOT / "tests" / "test_legacy_style_dashboard_snapshot_r58_1_r3c.py"


def main() -> int:
    failures: List[str] = []
    checks: List[Tuple[bool, str]] = []
    checks.append((MODULE.exists(), "MODULE_EXISTS"))
    checks.append((DASHBOARD_WRAPPER.exists(), "DASHBOARD_WRAPPER_EXISTS"))
    checks.append((TESTS.exists(), "TESTS_EXIST"))

    source = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
    tree = ast.parse(source) if source else ast.Module(body=[], type_ignores=[])
    functions = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    imports = {getattr(alias, "name", "") for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom)) for alias in getattr(node, "names", [])}

    required_strings = [
        "0.45.7.58-r58.1-r3c",
        "Legacy-Style Dashboard Snapshot / Watch Hotfix",
        "Closed Observations",
        "Win Rate",
        "Recent Net PnL Curve",
        "Edge Breakdown",
        "Symbol Breakdown",
        "Market Source",
        "Execution Locks",
        "Pause Auto Refresh",
        "dashboard_snapshot.html",
        "legacy_style_dashboard_snapshot.html",
        "latest_portfolio_pnl_timeseries.csv",
        "latest_closed_paper_positions.csv",
        "latest_supervised_heartbeat.json",
        "dashboard_network_used",
        "runner_logic_changed",
        "strategy_logic_changed",
        "order_endpoint_used",
        "real_order_submitted",
        "live_trading",
        "local files only",
    ]
    for text in required_strings:
        checks.append((text in source, f"STRING_PRESENT_{text[:45]}"))

    required_functions = [
        "load_latest_bundle",
        "compute_metrics",
        "render_legacy_style_html",
        "render_once",
        "group_rows",
        "build_curve_points",
        "table_html",
        "main",
    ]
    for name in required_functions:
        checks.append((name in functions, f"FUNCTION_PRESENT_{name}"))

    forbidden_fragments = [
        "urllib.request",
        "requests.",
        "/api/v3/order",
        "/api/v3/account",
        "api_key",
        "secret_key",
        "send_order",
        "create_order",
        "submit_order",
        "live_trading=True",
    ]
    for text in forbidden_fragments:
        checks.append((text not in source, f"FORBIDDEN_ABSENT_{text}"))

    checks.append(("streamlit" not in imports and "pandas" not in imports, "NO_STREAMLIT_OR_PANDAS_DEPENDENCY"))
    checks.append(("time.sleep" in source and "--watch" in source, "WATCH_MODE_PRESENT"))
    checks.append(("meta http-equiv=\"refresh\"" in source, "HTML_AUTO_REFRESH_PRESENT"))
    checks.append(("--overwrite" in source, "OVERWRITE_DASHBOARD_SNAPSHOT_FLAG_PRESENT"))

    for passed, name in checks:
        if not passed:
            failures.append(name)

    print(f"r58_1_r3c_legacy_style_dashboard_snapshot_audit_status={'PASS' if not failures else 'FAIL'}")
    print(f"version={VERSION}")
    print(f"finding_count={len(checks)}")
    print(f"pass_count={len(checks) - len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
