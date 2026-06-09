"""Static audit for r49.2 Institutional TCA Cost Model Builder."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "research" / "institutional_tca_cost_model_builder_r49.py"
DATA = ROOT / "data" / "institutional_tca_cost_model_builder_r49.py"
TESTS = ROOT / "tests" / "test_institutional_tca_cost_model_builder_r49.py"
DOC = ROOT / "docs" / "R49_2_INSTITUTIONAL_TCA_COST_MODEL_BUILDER.md"

REQUIRED_FILES = [MODULE, DATA, TESTS, DOC]
REQUIRED_PATTERNS = [
    "Pre-trade predictive TCA",
    "Post-trade implementation-shortfall decomposition",
    "Adaptive calibration learning loop",
    "square_root_market_impact_bps",
    "implementation_shortfall_long_bps",
    "delay_cost_long_bps",
    "execution_slippage_long_bps",
    "v_adv_usd_public_tape_estimate",
    "expected_slippage_bps",
    "r49_tca_cost_model.csv",
    "no proxy",
    "private_endpoint_used",
    "order_endpoint_used",
    "runtime_parameters_published",
]
FORBIDDEN_PATTERNS = [
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "X-MBX-APIKEY",
    "signature=",
    "create_order",
    "send_order",
    "place_order",
    "paper_trading_started = True",
    "live_trading = True",
]


def main() -> int:
    failures = []
    pass_count = 0
    for path in REQUIRED_FILES:
        if path.exists():
            pass_count += 1
        else:
            failures.append(f"MISSING_FILE:{path}")
    text = "\n".join(path.read_text(encoding="utf-8") for path in REQUIRED_FILES if path.exists())
    lowered = text.lower()
    for pattern in REQUIRED_PATTERNS:
        if pattern.lower() in lowered:
            pass_count += 1
        else:
            failures.append(f"MISSING_REQUIRED_PATTERN:{pattern}")
    for pattern in FORBIDDEN_PATTERNS:
        if pattern.lower() in lowered:
            failures.append(f"FORBIDDEN_PATTERN_PRESENT:{pattern}")
        else:
            pass_count += 1
    status = "PASS" if not failures else "FAIL"
    print(f"r49_2_institutional_tca_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
