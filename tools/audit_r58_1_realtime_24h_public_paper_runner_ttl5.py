"""Audit for r58.1 real-time 24h public paper TTL5 runner."""
from __future__ import annotations
from pathlib import Path

VERSION = "0.45.7.58-r58.1-audit"
MODULE = Path("data/realtime_24h_public_paper_runner_ttl5_r58_1.py")
TEST = Path("tests/test_realtime_24h_public_paper_runner_ttl5_r58_1.py")

REQUIRED_STRINGS = [
    "VERSION = \"0.45.7.58-r58.1\"",
    "position_ttl_cycles",
    "sleep-seconds",
    "PUBLIC_TICKER_ROUTE = \"/api/v3/ticker/price\"",
    "BINANCE_PUBLIC_BASE_URL = \"https://api.binance.com\"",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "live_trading",
    "budget_expansion_allowed_now",
    "CLOSE_PAPER_OBSERVATION_TTL",
    "R58_1_REALTIME_24H_PUBLIC_PAPER_RUNNER_TTL5_COMPLETED",
]

FORBIDDEN_STRINGS = [
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "apiKey",
    "signature=",
    "create_order",
    "submit_order",
]

def main() -> int:
    failures = []
    findings = []
    for path in [MODULE, TEST]:
        ok = path.exists()
        findings.append((f"exists:{path}", ok))
        if not ok:
            failures.append(f"MISSING:{path}")
    text = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
    for s in REQUIRED_STRINGS:
        ok = s in text
        findings.append((f"required:{s}", ok))
        if not ok:
            failures.append(f"MISSING_REQUIRED_STRING:{s}")
    for s in FORBIDDEN_STRINGS:
        ok = s not in text
        findings.append((f"forbidden_absent:{s}", ok))
        if not ok:
            failures.append(f"FORBIDDEN_STRING_PRESENT:{s}")
    status = "PASS" if not failures else "FAIL"
    print(f"r58_1_realtime_24h_public_paper_runner_ttl5_audit_status={status}")
    print(f"overall_status={status}")
    print(f"version={VERSION}")
    print(f"finding_count={len(findings)}")
    print(f"pass_count={sum(1 for _, ok in findings if ok)}")
    print(f"fail_count={sum(1 for _, ok in findings if not ok)}")
    print(f"failures={failures}")
    return 0 if not failures else 1

if __name__ == "__main__":
    raise SystemExit(main())
