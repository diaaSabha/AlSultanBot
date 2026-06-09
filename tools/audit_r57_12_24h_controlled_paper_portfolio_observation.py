"""Static audit for r57.12 24H controlled paper portfolio observation package."""
from __future__ import annotations

from pathlib import Path

VERSION = "0.45.7.57-r57.12-audit"
ROOT = Path.cwd()
MODULE = ROOT / "data" / "autoedge_24h_controlled_paper_portfolio_observation_r57_12.py"
TEST = ROOT / "tests" / "test_autoedge_24h_controlled_paper_portfolio_observation_r57_12.py"
DOC = ROOT / "docs" / "R57_12_24H_CONTROLLED_PAPER_PORTFOLIO_OBSERVATION.md"

REQUIRED_STRINGS = [
    "SOURCE_R57_11_REPORT",
    "SOURCE_R57_11_OPEN_POSITIONS",
    "CONTROLLED_24H_PUBLIC_PAPER_PORTFOLIO_OBSERVATION_NO_REAL_ORDERS",
    "BINANCE_PUBLIC_24HR_TICKER",
    "NORMALIZED_PRICE_SOURCE_FIELD = \"lastPrice\"",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading",
    "public_network_requests_executed",
    "kill_switch_triggered",
    "risk_engine_final_authority",
    "CONTINUE_R57_12_24H_OBSERVATION_THEN_R57_13_OBSERVATION_REVIEW_NO_REAL_ORDERS",
]

FORBIDDEN_STRINGS = [
    "api_key =",
    "API_KEY",
    "signed_request=True",
    "private_endpoint_used=True",
    "real_order_submitted=True",
    "live_trading=True",
    "/api/v3/order",
    "/sapi/",
    "/fapi/v1/order",
]


def main() -> int:
    failures = []
    findings = []
    for path in [MODULE, TEST, DOC]:
        ok = path.exists()
        findings.append((f"FILE_EXISTS:{path.as_posix()}", ok))
        if not ok:
            failures.append(f"MISSING_FILE:{path.as_posix()}")
    text = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
    for token in REQUIRED_STRINGS:
        ok = token in text
        findings.append((f"REQUIRED_TOKEN:{token}", ok))
        if not ok:
            failures.append(f"MISSING_REQUIRED_TOKEN:{token}")
    for token in FORBIDDEN_STRINGS:
        ok = token not in text
        findings.append((f"FORBIDDEN_TOKEN_ABSENT:{token}", ok))
        if not ok:
            failures.append(f"FORBIDDEN_TOKEN_PRESENT:{token}")
    # Explicit audit for no order endpoint usage except public ticker URL.
    public_only = "https://api.binance.com/api/v3/ticker/24hr" in text and "/api/v3/order" not in text
    findings.append(("PUBLIC_TICKER_ONLY_NO_ORDER_ENDPOINT", public_only))
    if not public_only:
        failures.append("PUBLIC_TICKER_ONLY_NO_ORDER_ENDPOINT_FAILED")
    pass_count = sum(1 for _, ok in findings if ok)
    fail_count = sum(1 for _, ok in findings if not ok)
    status = "PASS" if not failures else "FAIL"
    print(f"r57_12_audit_status={status}")
    print(f"overall_status={status}")
    print(f"version={VERSION}")
    print(f"finding_count={len(findings)}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={fail_count}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
