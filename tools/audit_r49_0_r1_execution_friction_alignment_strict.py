"""Static audit for r49.0-r1 strict execution friction alignment package."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/institutional_cost_drag_engine_r49_strict.py",
    "research/institutional_execution_state_machine_r49_strict.py",
    "data/execution_friction_alignment_r49_strict_diagnostic.py",
    "tests/test_execution_friction_alignment_r49_strict.py",
    "docs/R49_0_R1_EXECUTION_FRICTION_ALIGNMENT_STRICT_COMPLETION.md",
    "README_R49_0_R1_EXECUTION_FRICTION_ALIGNMENT_STRICT.txt",
]
REQUIRED_TOKENS = {
    "research/institutional_cost_drag_engine_r49_strict.py": [
        "total_friction_bps",
        "fee_round_trip_bps",
        "expected_slippage_bps",
        "market_impact_bps",
        "funding_time_decay_bps",
        "rho_cost",
        "net_r_multiple",
        "GREEN_LIGHT_REVIEW_ONLY",
        "RED_LIGHT_MARGINAL_EDGE",
        "proxy_used",
        "REQUIRED_L2_OFI_COLUMNS",
        "REQUIRED_TCA_COLUMNS",
        "REQUIRED_SIZING_COLUMNS",
    ],
    "research/institutional_execution_state_machine_r49_strict.py": [
        "PARTIALLY_FILLED_REVIEW_ONLY",
        "CANCEL_REST_REVIEW_ONLY",
        "RECONCILE_REVIEW_ONLY",
        "RISK_REDUCE_REVIEW_ONLY",
        "build_rate_limit_priority_contract",
        "build_margin_funding_health_contract",
        "order_created",
    ],
    "data/execution_friction_alignment_r49_strict_diagnostic.py": [
        "EXECUTION_FRICTION_ALIGNMENT_BLOCKED_REQUIRED_SOURCE_ARTIFACTS_NO_PROXY_PASS",
        "l2_ofi_required",
        "tca_required",
        "dynamic_sizing_required",
        "no_proxy_pass_allowed",
        "replay_validation_executed",
        "runtime_parameters_published",
        "paper_order_created",
        "real_order_created",
    ],
}
BANNED_SUBSTRINGS = [
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "fapi/v1/order",
    "fapi/v2/account",
    "create_order(",
    "send_order(",
    "place_order(",
    "requests.post",
    "requests.delete",
    "assert ",
]


def main() -> None:
    failures: list[str] = []
    pass_count = 0
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        if path.exists():
            pass_count += 1
        else:
            failures.append(f"MISSING_REQUIRED_FILE::{rel}")

    for rel, tokens in REQUIRED_TOKENS.items():
        path = ROOT / rel
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        for token in tokens:
            if token in text:
                pass_count += 1
            else:
                failures.append(f"MISSING_REQUIRED_TOKEN::{rel}::{token}")

    for rel in REQUIRED_FILES[:3]:
        path = ROOT / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for banned in BANNED_SUBSTRINGS:
            if banned in text:
                failures.append(f"BANNED_SUBSTRING_PRESENT::{rel}::{banned}")
            else:
                pass_count += 1

    fail_count = len(failures)
    status = "PASS" if fail_count == 0 else "FAIL"
    print(f"r49_0_r1_execution_friction_alignment_strict_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={fail_count}")
    print(f"failures={failures}")
    if fail_count:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
