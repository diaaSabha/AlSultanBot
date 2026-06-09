from __future__ import annotations

from pathlib import Path

VERSION = "0.45.7.57-r57.12-r1-audit"
TARGET = Path("data/autoedge_24h_controlled_paper_portfolio_observation_lifecycle_ttl_repair_r57_12_r1.py")
TEST = Path("tests/test_autoedge_24h_controlled_paper_portfolio_observation_lifecycle_ttl_repair_r57_12_r1.py")
DOC = Path("docs/R57_12_R1_LIFECYCLE_TTL_REPAIR.md")

REQUIRED_SNIPPETS = [
    "POSITION_TTL_CYCLES = 5",
    "MIN_CLOSE_AGE_CYCLES = 2",
    "continuous_pump_refill_enabled",
    "legacy_r57_12_long_position_ttl_abandoned",
    "MAX_OBSERVATION_AGE_REACHED".replace("MAX_OBSERVATION_AGE_REACHED", "TTL_EXPIRED_NORMALIZED_LAST_PRICE"),
    "BINANCE_PUBLIC_24HR_TICKER",
    "NORMALIZED_PRICE_SOURCE_FIELD = \"lastPrice\"",
    "paper_order_request_created\": False",
    "real_order_request_created\": False",
    "real_order_submitted\": False",
    "live_trading\": False",
]
FORBIDDEN_SNIPPETS = [
    "apiKey",
    "X-MBX-APIKEY",
    "/api/v3/order",
    "/sapi/",
    "signed_request",
    "create_order",
    "real_order_submitted\": True",
    "live_trading\": True",
    "max_age_cycles: int = 1440",
]


def main() -> int:
    failures = []
    for p in [TARGET, TEST, DOC]:
        if not p.exists():
            failures.append(f"MISSING_FILE:{p}")
    text = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
    for s in REQUIRED_SNIPPETS:
        if s not in text:
            failures.append(f"MISSING_REQUIRED_SNIPPET:{s}")
    for s in FORBIDDEN_SNIPPETS:
        if s in text:
            failures.append(f"FORBIDDEN_SNIPPET_PRESENT:{s}")
    pass_count = len(REQUIRED_SNIPPETS) + len(FORBIDDEN_SNIPPETS) + 3 - len(failures)
    print("r57_12_r1_audit_status=" + ("PASS" if not failures else "FAIL"))
    print("overall_status=" + ("PASS" if not failures else "FAIL"))
    print(f"version={VERSION}")
    print(f"finding_count={len(REQUIRED_SNIPPETS) + len(FORBIDDEN_SNIPPETS) + 3}")
    print(f"pass_count={max(0, pass_count)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
