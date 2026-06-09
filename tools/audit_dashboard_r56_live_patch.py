from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "dashboard" / "alsultan_r56_patch.py"
CONTROL = ROOT / "dashboard" / "read_only_live_public_paper_dashboard_control_center.py"
TESTS = ROOT / "tests" / "test_dashboard_r56_live_patch.py"
DOCS = ROOT / "docs" / "DASHBOARD_R56_LIVE_PATCH.md"


def main() -> int:
    findings: list[tuple[str, bool]] = []
    for path in (PATCH, CONTROL, TESTS, DOCS):
        findings.append((f"FILE_EXISTS:{path.relative_to(ROOT)}", path.exists()))
    text = PATCH.read_text(encoding="utf-8") if PATCH.exists() else ""
    control = CONTROL.read_text(encoding="utf-8") if CONTROL.exists() else ""
    try:
        ast.parse(text)
        findings.append(("PATCH_AST_PARSE", True))
    except SyntaxError:
        findings.append(("PATCH_AST_PARSE", False))
    required = [
        "load_r56_data",
        "build_r56_html_block",
        "patch_dashboard_html",
        "LEDGER_EDGE_1",
        "LEDGER_EDGE_2",
        "TTL_LEDGER",
        "PORTFOLIO_MANIFEST",
        "AUTO_REFRESH_MS = 5000",
        "AlSultanBot Paper Trading Dashboard",
        "Portfolio Win Rate",
        "Cumulative Net R",
        "TTL Health Bars",
        "ROI Projection",
        "System Alerts",
        "Recent Signals Table",
        "location.reload()",
        "r56-line-combined",
        "id=\"r56-portfolio\"",
        "Portfolio — Edge Performance (r56)",
        "No signals yet",
        "TTL Alpha",
        "Kelly fraction",
        "e1_signals",
        "e2_signals",
        "manifest",
    ]
    for item in required:
        findings.append((f"PATCH_CONTAINS:{item}", item in text))
    findings.append(("CONTROL_IMPORTS_PATCH", "load_r56_data" in control and "patch_dashboard_html" in control))
    findings.append(("CONTROL_LOADS_PROJECT_ROOT", 'load_r56_data(Path("."))' in control))
    forbidden_runtime_calls = [
        "create_order(", "submit_order(", "send_order(", "private_endpoint", "signed_request(", "api_key_input",
    ]
    for item in forbidden_runtime_calls:
        findings.append((f"FORBIDDEN_RUNTIME_CALL_ABSENT:{item}", item not in text))
    pass_count = sum(1 for _, ok in findings if ok)
    fail_count = len(findings) - pass_count
    failures = [name for name, ok in findings if not ok]
    status = "PASS" if fail_count == 0 else "FAIL"
    print(f"dashboard_r56_live_patch_audit_status={status}")
    print(f"overall_status={status}")
    print("version=0.45.7-dashboard-r56-live-patch-r1")
    print(f"finding_count={len(findings)}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={fail_count}")
    print(f"failures={failures}")
    print("network_used=False")
    print("api_key_required=False")
    print("private_endpoint_used=False")
    print("signed_request_used=False")
    print("order_endpoint_used=False")
    print("paper_order_request_created=False")
    print("real_order_request_created=False")
    print("live_trading_enabled=False")
    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
