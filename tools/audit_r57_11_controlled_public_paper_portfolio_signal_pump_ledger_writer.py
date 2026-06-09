"""Static audit for r57.11 Controlled Public Paper Portfolio Signal Pump + Ledger Writer."""
from __future__ import annotations

import json
from pathlib import Path

VERSION = "0.45.7.57-r57.11-audit"
REQUIRED_FILES = [
    "data/autoedge_controlled_public_paper_portfolio_signal_pump_ledger_writer_r57_11.py",
    "tools/audit_r57_11_controlled_public_paper_portfolio_signal_pump_ledger_writer.py",
    "tests/test_autoedge_controlled_public_paper_portfolio_signal_pump_ledger_writer_r57_11.py",
    "docs/R57_11_CONTROLLED_PUBLIC_PAPER_PORTFOLIO_SIGNAL_PUMP_LEDGER_WRITER.md",
    "README_R57_11.txt",
]
REQUIRED_TOKENS = [
    "CONTROLLED_PUBLIC_PAPER_PORTFOLIO_SIGNAL_PUMP_LEDGER_WRITER_NO_REAL_ORDERS",
    "SOURCE_R57_10_REPORT",
    "SOURCE_R57_10_MONITOR_SNAPSHOT",
    "SOURCE_R57_9_RUNTIME_STATE",
    "BINANCE_PUBLIC_24HR_TICKER",
    "LOCAL_PUBLIC_SNAPSHOT_FALLBACK",
    "normalized_price_source_field",
    "lastPrice",
    "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT",
    "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT",
    "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90",
    "market_breadth_positive_share_percent",
    "accepted_signal_count_this_cycle",
    "ledger_rows_appended_this_cycle",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading",
    "runtime_activation_created",
    "risk_engine_final_authority",
]
FORBIDDEN_TOKENS = [
    "requests.post",
    "requests.put",
    "requests.delete",
    "fapiPrivate",
    "/api/v3/order",
    "/fapi/v1/order",
    "/sapi/",
    "api_secret",
    "SIGNED",
    "signed_request",
    "create_order",
    "real_order_submitted=True",
    "real_order_request_created=True",
    "paper_order_request_created=True",
    "live_trading=True",
]


def audit(root: Path | None = None) -> dict:
    root = Path.cwd() if root is None else Path(root)
    findings = []

    for rel in REQUIRED_FILES:
        findings.append({"check": f"file_exists:{rel}", "passed": (root / rel).exists()})

    module_path = root / "data/autoedge_controlled_public_paper_portfolio_signal_pump_ledger_writer_r57_11.py"
    module_text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""

    for token in REQUIRED_TOKENS:
        findings.append({"check": f"required_token:{token}", "passed": token in module_text})

    for token in FORBIDDEN_TOKENS:
        findings.append({"check": f"forbidden_token_absent:{token}", "passed": token not in module_text})

    findings.append({"check": "reads_r57_10_monitor", "passed": "r57_10_controlled_paper_portfolio_runtime_monitor_report.json" in module_text})
    findings.append({"check": "uses_position_cap_5", "passed": "DEFAULT_MAX_PAPER_POSITIONS = 5" in module_text})
    findings.append({"check": "writes_ledger_csv", "passed": "r57_11_paper_portfolio_ledger.csv" in module_text})
    findings.append({"check": "next_step_is_24h_observation", "passed": "R57_12_24H_CONTROLLED_PAPER_PORTFOLIO_OBSERVATION_NO_REAL_ORDERS" in module_text})
    findings.append({"check": "no_private_endpoints", "passed": "apiKey" not in module_text and "signature" not in module_text})

    failures = [f for f in findings if not f["passed"]]
    return {
        "r57_11_audit_status": "PASS" if not failures else "FAIL",
        "overall_status": "PASS" if not failures else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": len(findings) - len(failures),
        "fail_count": len(failures),
        "failures": failures,
    }


def main() -> int:
    result = audit()
    print(f"r57_11_audit_status={result['r57_11_audit_status']}")
    print(f"overall_status={result['overall_status']}")
    print(f"version={result['version']}")
    print(f"finding_count={result['finding_count']}")
    print(f"pass_count={result['pass_count']}")
    print(f"fail_count={result['fail_count']}")
    print(f"failures={json.dumps(result['failures'], ensure_ascii=False)}")
    return 0 if result["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
