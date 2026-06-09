"""Static audit for r48.9-r10 Information-Bar Candidate Replay Validation."""

from __future__ import annotations

from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    ROOT / "research" / "information_bar_candidate_replay_validation_r48.py",
    ROOT / "data" / "information_bar_candidate_replay_validation_r48.py",
    ROOT / "tests" / "test_information_bar_candidate_replay_validation_r48.py",
    ROOT / "docs" / "R48_9_R10_INFORMATION_BAR_CANDIDATE_REPLAY_VALIDATION.md",
]

REQUIRED_PATTERNS = [
    "EXPECTED_CANDIDATE_COUNT = 5",
    "FIXED_REPLAY_HORIZON_BARS",
    "CANDIDATE_COUNT_MUST_EQUAL_",
    "causal_next_bar_entry",
    "tca_adjusted_cost_r_review_only",
    "AMBIGUOUS_STOP_FIRST",
    "parameter_tuning_used",
    "entry_logic_changed",
    "exit_logic_changed",
    "INFORMATION_BAR_CANDIDATE_REPLAY_FAILED_EDGE_NOT_PROVEN_NO_RUNTIME_CHANGE",
    "r48_9_r10_candidate_replay_trades.csv",
    "r48_9_r10_candidate_replay_summary.csv",
]

BANNED_PATTERNS = [
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "api_key =",
    "create_order",
    "submit_order",
    "paper_trading_started = True",
    "runtime_parameters_published = True",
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
        "r48_9_r10_replay_audit_status": "PASS" if not failures else "FAIL",
        "pass_count": len(REQUIRED_PATTERNS) + len(BANNED_PATTERNS) + len(FILES) - len(failures),
        "fail_count": len(failures),
        "failures": failures,
    }
    print(f"r48_9_r10_replay_audit_status={result['r48_9_r10_replay_audit_status']}")
    print(f"pass_count={result['pass_count']}")
    print(f"fail_count={result['fail_count']}")
    print("failures=" + json.dumps(failures))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
