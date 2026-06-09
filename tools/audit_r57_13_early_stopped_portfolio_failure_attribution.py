"""Static audit for r57.13 failure attribution package."""
from __future__ import annotations

from pathlib import Path

FILES = [
    Path("data/early_stopped_portfolio_failure_attribution_review_r57_13.py"),
    Path("tests/test_early_stopped_portfolio_failure_attribution_review_r57_13.py"),
]
REQUIRED_STRINGS = [
    "position_ttl_cycles",
    "minimum_close_age_cycles",
    "continuous_pump_refill_enabled",
    "avg_short_upside_loss_usd_per_1pct_up",
    "recommended_min_additional_long_budget_usd",
    "regime_gate_required_for_short_entries",
    "dynamic_hedge_required",
    "R57_14_DYNAMIC_REGIME_SYMBOL_MATCHED_HEDGE_REPAIR_NO_ACTIVATION",
    "paper_order_request_created",
    "real_order_request_created",
    "live_trading",
]


def main() -> None:
    failures = []
    for p in FILES:
        if not p.exists():
            failures.append(f"MISSING_FILE:{p}")
    text = "\n".join(p.read_text(encoding="utf-8") for p in FILES if p.exists())
    for s in REQUIRED_STRINGS:
        if s not in text:
            failures.append(f"MISSING_REQUIRED_STRING:{s}")
    forbidden = ["requests.", "binance", "signed", "api_key", "create_order", "submit_order"]
    for s in forbidden:
        if s in text.lower():
            failures.append(f"FORBIDDEN_RUNTIME_PATTERN:{s}")
    print("r57_13_early_stopped_portfolio_failure_attribution_audit_status=" + ("PASS" if not failures else "FAIL"))
    print("overall_status=" + ("PASS" if not failures else "FAIL"))
    print("version=0.45.7.57-r57.13-r1-audit")
    print(f"finding_count={len(REQUIRED_STRINGS)+len(FILES)+len(forbidden)}")
    print(f"pass_count={len(REQUIRED_STRINGS)+len(FILES)+len(forbidden)-len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    raise SystemExit(1 if failures else 0)

if __name__ == "__main__":
    main()
