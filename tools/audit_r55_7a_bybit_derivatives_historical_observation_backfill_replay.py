
from pathlib import Path

REQUIRED_FILES = [
    "research/bybit_derivatives_historical_observation_backfill_replay_r55_7a.py",
    "data/bybit_derivatives_historical_observation_backfill_replay_r55_7a.py",
    "tests/test_bybit_derivatives_historical_observation_backfill_replay_r55_7a.py",
    "docs/BYBIT_DERIVATIVES_HISTORICAL_OBSERVATION_BACKFILL_REPLAY_R55_7A.md",
]

REQUIRED_STRINGS = [
    "VERSION = \"0.45.7.55-r55.7A-r1\"",
    "historical_backfill_replay_used\": True",
    "live_observation_replaced\": False",
    "live_ledger_modified\": False",
    "r55_4_signal_only\": True",
    "candidate_rules_modified\": False",
    "new_signal_search_started\": False",
    "fixed_rule_broadening_started\": False",
    "candidate_selection_on_oos\": False",
    "parameter_tuning_on_oos\": False",
    "public_network_requests_executed\": False",
    "paper_broker_endpoint_used\": False",
    "paper_order_created\": False",
    "real_order_created\": False",
    "runtime_parameters_published\": False",
    "R55_8A_HISTORICAL_BACKFILL_500_OBSERVATION_STATISTICAL_REVIEW_NO_REAL_ORDERS",
]


def main() -> None:
    failures = []
    for rel in REQUIRED_FILES:
        if not Path(rel).exists():
            failures.append(f"MISSING_FILE:{rel}")
    src_path = Path("research/bybit_derivatives_historical_observation_backfill_replay_r55_7a.py")
    src = src_path.read_text(encoding="utf-8") if src_path.exists() else ""
    for needle in REQUIRED_STRINGS:
        if needle not in src:
            failures.append(f"MISSING_REQUIRED_STRING:{needle}")
    status = "PASS" if not failures else "FAIL"
    print(f"r55_7a_bybit_derivatives_historical_observation_backfill_replay_audit_status={status}")
    print(f"pass_count={len(REQUIRED_FILES) + len(REQUIRED_STRINGS) - len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
