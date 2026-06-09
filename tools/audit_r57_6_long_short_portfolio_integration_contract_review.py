"""Static audit for r57.6 LONG/SHORT Portfolio Integration Contract Review."""
from __future__ import annotations

from pathlib import Path

VERSION = "0.45.7.57-r57.6-audit"
MODULE = Path("data/autoedge_long_short_portfolio_integration_contract_review_r57_6.py")
TEST = Path("tests/test_autoedge_long_short_portfolio_integration_contract_review_r57_6.py")
DOC = Path("docs/R57_6_LONG_SHORT_PORTFOLIO_INTEGRATION_CONTRACT_REVIEW.md")
README = Path("README_R57_6.txt")

REQUIRED_STRINGS = [
    "R57_6_LONG_SHORT_PORTFOLIO_INTEGRATION_CONTRACT_REVIEW_PASSED",
    "r57_5_long_short_shadow_portfolio_observation_report.json",
    "r57_6_portfolio_integration_contract.json",
    "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT",
    "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT",
    "MARKET_WIDE_UPSIDE_BREADTH",
    "SAME_SYMBOL_OPPOSING_DIRECTION_BLOCK",
    "RISK_ENGINE_FINAL_AUTHORITY",
    "HEDGED_DRAWDOWN_WORSE_THAN_SHORT_ONLY",
    "NET_R_PRESERVATION_BELOW_MINIMUM",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading",
    "network_used",
    "runtime_activation_created",
]

FORBIDDEN_PATTERNS = [
    "requests.",
    "urllib.request",
    "http.client",
    "websocket",
    "ccxt",
    "binance.client",
    "create_order(",
    "/api/v3/order",
    "/fapi/v1/order",
    "signed_request(",
    "api_secret",
    "apiKey",
]


def check_file_exists(path: Path):
    return path.exists(), f"FILE_EXISTS::{path}"


def main() -> int:
    findings = []
    for path in [MODULE, TEST, DOC, README]:
        passed, name = check_file_exists(path)
        findings.append((name, passed))

    text = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
    for required in REQUIRED_STRINGS:
        findings.append((f"REQUIRED_STRING::{required}", required in text))

    for forbidden in FORBIDDEN_PATTERNS:
        findings.append((f"FORBIDDEN_PATTERN_ABSENT::{forbidden}", forbidden not in text))

    findings.append(("NO_ASSERT_IN_PRODUCTION_MODULE", "assert " not in text))
    findings.append(("USES_STDLIB_ONLY_NO_PANDAS", "import pandas" not in text and "from pandas" not in text))
    findings.append(("CONTRACT_ONLY_NO_ACTIVATION_MARKER", "NO_ACTIVATION_CONTRACT_ONLY" in text))

    failures = [name for name, passed in findings if not passed]
    print(f"r57_6_audit_status={'PASS' if not failures else 'FAIL'}")
    print(f"overall_status={'PASS' if not failures else 'FAIL'}")
    print(f"version={VERSION}")
    print(f"finding_count={len(findings)}")
    print(f"pass_count={len(findings)-len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
