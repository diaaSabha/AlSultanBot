
from __future__ import annotations

from pathlib import Path

REQUIRED_FILES = [
    "research/institutional_atr_risk_geometry_integration.py",
    "data/institutional_atr_risk_geometry_integration_r48_diagnostic.py",
    "tests/test_institutional_atr_risk_geometry_integration_r48.py",
    "docs/R48_9_R7_INSTITUTIONAL_ATR_RISK_GEOMETRY_INTEGRATION_DIAGNOSTIC.md",
]

FORBIDDEN_ENDPOINTS = [
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "fapi/v1/order",
    "urlopen(",
    "requests.",
    "create_order",
    "submit_order",
    "send_order",
]

REQUIRED_SNIPPETS = {
    "research/institutional_atr_risk_geometry_integration.py": [
        "VERSION = \"0.45.7.48-r48.9-r7\"",
        "runtime_parameters_published\": False",
        "paper_trading_started\": False",
        "entry_logic_changed\": False",
        "exit_logic_changed\": False",
        "xgb_retrained\": False",
        "sizing_modified\": False",
        "symbol_filtering_changed\": False",
        "compute_institutional_atr_rows",
        "compute_legacy_simple_high_low_atr",
        "cost_r_recalculated",
        "break_even_win_rate_recalculated",
    ],
    "data/institutional_atr_risk_geometry_integration_r48_diagnostic.py": [
        "network_fetch_disabled=True",
        "runtime_publish_disabled=True",
        "paper_start_disabled=True",
    ],
}


def main() -> None:
    root = Path.cwd()
    pass_count = 0
    failures = []

    for rel in REQUIRED_FILES:
        path = root / rel
        if path.exists():
            pass_count += 1
        else:
            failures.append(f"MISSING_FILE:{rel}")

    for rel, snippets in REQUIRED_SNIPPETS.items():
        path = root / rel
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        for snippet in snippets:
            if snippet in text:
                pass_count += 1
            else:
                failures.append(f"MISSING_SNIPPET:{rel}:{snippet}")

    scan_files = [root / "research/institutional_atr_risk_geometry_integration.py", root / "data/institutional_atr_risk_geometry_integration_r48_diagnostic.py"]
    for path in scan_files:
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        for forbidden in FORBIDDEN_ENDPOINTS:
            if forbidden in text:
                failures.append(f"FORBIDDEN_PATTERN:{path.relative_to(root)}:{forbidden}")
            else:
                pass_count += 1

    status = "PASS" if not failures else "FAIL"
    print(f"r48_9_r7_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
