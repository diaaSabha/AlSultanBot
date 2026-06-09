
from pathlib import Path
import sys

REQUIRED_FILES = [
    "research/bybit_derivatives_controlled_public_paper_observation_runner_r55_7.py",
    "data/bybit_derivatives_controlled_public_paper_observation_runner_r55_7.py",
    "tests/test_bybit_derivatives_controlled_public_paper_observation_runner_r55_7.py",
    "tools/audit_r55_7_bybit_derivatives_controlled_public_paper_observation_runner.py",
    "docs/BYBIT_DERIVATIVES_CONTROLLED_PUBLIC_PAPER_OBSERVATION_RUNNER_R55_7.md",
]
REQUIRED_STRINGS = [
    "VERSION = \"0.45.7.55-r55.7\"",
    "VOLATILE_TRANSITION + FUNDING_EXTREME -> SHORT",
    "uses_r55_4_signal_only",
    "\"signal_rule_modified\": False",
    "\"new_signal_search_started\": False",
    "\"candidate_selection_on_live_data\": False",
    "\"parameter_tuning_on_live_data\": False",
    "\"api_key_required\": False",
    "\"private_endpoint_used\": False",
    "\"signed_request_used\": False",
    "\"order_endpoint_used\": False",
    "\"paper_broker_endpoint_used\": False",
    "\"paper_order_created\": False",
    "\"real_order_created\": False",
    "\"runtime_parameters_published\": False",
    "\"live_trading\": False",
    "KLINE_ENDPOINT = \"/v5/market/kline\"",
    "OPEN_INTEREST_ENDPOINT = \"/v5/market/open-interest\"",
    "ACCOUNT_RATIO_ENDPOINT = \"/v5/market/account-ratio\"",
    "FUNDING_ENDPOINT = \"/v5/market/funding/history\"",
]

def main() -> int:
    root = Path.cwd()
    failures = []
    for rel in REQUIRED_FILES:
        if not (root / rel).exists():
            failures.append(f"missing:{rel}")
    research = root / REQUIRED_FILES[0]
    text = research.read_text(encoding="utf-8") if research.exists() else ""
    for s in REQUIRED_STRINGS:
        if s not in text:
            failures.append(f"missing_string:{s}")
    status = "PASS" if not failures else "FAIL"
    print(f"r55_7_bybit_derivatives_controlled_public_paper_observation_runner_audit_status={status}")
    print(f"pass_count={len(REQUIRED_FILES) + len(REQUIRED_STRINGS) - len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1

if __name__ == "__main__":
    raise SystemExit(main())
