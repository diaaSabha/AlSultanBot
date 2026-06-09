"""Static audit for r50.0 Institutional Event-Driven Information-Bar Replay."""
from __future__ import annotations

from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    ROOT / "research" / "information_bar_candidate_replay_validation_r50.py",
    ROOT / "data" / "information_bar_candidate_replay_validation_r50.py",
    ROOT / "tests" / "test_information_bar_candidate_replay_validation_r50.py",
    ROOT / "docs" / "R50_INFORMATION_BAR_CANDIDATE_REPLAY_VALIDATION.md",
]

REQUIRED_PATTERNS = [
    "VERSION = \"0.45.7.50-r50.0-r3\"",
    "EVENT_DRIVEN_ASYNC_INFORMATION_BARS",
    "EventDrivenAsyncBarIngestion",
    "async def ingest",
    "OESMMockSimulator",
    "ACTIVE_WITH_TCA_INTEGRATION",
    "decision_price",
    "execution_vwap",
    "expected_cost_ema_bps",
    "expected_slippage_bps",
    "grid_search_allowed: bool = False",
    "threshold_tuning_allowed: bool = False",
    "EXPECTED_CANDIDATE_COUNT = 5",
    "CANDIDATE_BAR_TYPE_ALIASES",
    "source_bar_type_aliases",
    "choose_event_bar_source",
    "DEFAULT_R9_GEOMETRY_ROWS_PATH",
    "source_lineage_resolver_used",
    "PNL_gross",
    "friction_total",
    "pnl_net_usd",
    "cost_drag_percent",
    "COST_DRAG_SURVIVAL_GATE_PERCENT = 20.0",
    "FAILED_KILLED_BY_FRICTION",
    "FAILED_MARGINAL_EDGE",
    "PASSED_ELIGIBLE",
    "STRICT_REPLAY_PASSED_READY_FOR_PAPER_BURN_IN",
    "paper_start_disabled_unless_passed",
    "r50_console_surgical_summary.txt",
    "network_used\": False",
    "orders_disabled\": True",
]

BANNED_PATTERNS = [
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "create_order",
    "submit_order",
    "paper_trading_started = True",
    "runtime_parameters_published = True",
    "grid_search_allowed=True",
    "threshold_tuning_allowed=True",
]


def main() -> None:
    failures = []
    combined = ""
    for path in FILES:
        if not path.exists():
            failures.append(f"MISSING_FILE:{path.relative_to(ROOT)}")
            continue
        combined += path.read_text(encoding="utf-8", errors="ignore") + "\n"
    for pattern in REQUIRED_PATTERNS:
        if pattern not in combined:
            failures.append(f"MISSING_REQUIRED_PATTERN:{pattern}")
    for pattern in BANNED_PATTERNS:
        if pattern in combined:
            failures.append(f"BANNED_PATTERN_PRESENT:{pattern}")
    result = {
        "r50_replay_audit_status": "PASS" if not failures else "FAIL",
        "pass_count": len(REQUIRED_PATTERNS) + len(BANNED_PATTERNS) + len(FILES) - len(failures),
        "fail_count": len(failures),
        "failures": failures,
    }
    print(f"r50_replay_audit_status={result['r50_replay_audit_status']}")
    print(f"pass_count={result['pass_count']}")
    print(f"fail_count={result['fail_count']}")
    print("failures=" + json.dumps(failures))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
