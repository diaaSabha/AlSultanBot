
from pathlib import Path

TARGETS = [
    Path("research/bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6.py"),
    Path("data/bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6.py"),
    Path("tests/test_bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6.py"),
    Path("docs/BYBIT_DERIVATIVES_OPERATOR_SIGNOFF_CONTROLLED_PAPER_OBSERVATION_R55_6.md"),
]

REQUIRED_SNIPPETS = {
    "version": "VERSION = \"0.45.7.55-r55.6\"",
    "source_r55_4": "SOURCE_R55_4_DIR",
    "source_r55_3a": "SOURCE_R55_3A_DIR",
    "uses_r55_4_only": "uses_r55_4_signal_only",
    "rare_edge_mode": "rare_edge_observation_mode",
    "no_new_signal": "new_signal_search_started=False",
    "no_broadening": "fixed_rule_broadening_started=False",
    "no_rule_mod": "candidate_rules_modified=False",
    "no_oos_selection": "candidate_selection_on_oos=False",
    "no_oos_tuning": "parameter_tuning_on_oos=False",
    "no_runtime_publish": "runtime_parameters_published=False",
    "no_network": "public_network_requests_executed=False",
    "no_api_key": "api_key_required=False",
    "no_private": "private_endpoint_used=False",
    "no_signed": "signed_request_used=False",
    "no_account": "account_endpoint_used=False",
    "no_order_endpoint": "order_endpoint_used=False",
    "no_paper_broker": "paper_broker_endpoint_used=False",
    "no_paper_order": "paper_order_created=False",
    "no_real_order": "real_order_created=False",
    "no_live": "live_trading=False",
    "operator_required": "operator_signoff_required=True",
    "approved_next": "R55_7_R55_4_SIGNAL_CONTROLLED_PUBLIC_PAPER_OBSERVATION_RUNNER_NO_REAL_ORDERS",
    "output_report": "r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation_report.json",
}


def main() -> None:
    failures = []
    for target in TARGETS:
        if not target.exists():
            failures.append(f"MISSING_FILE:{target}")
    text = "\n".join(p.read_text(encoding="utf-8") for p in TARGETS if p.exists())
    for name, snippet in REQUIRED_SNIPPETS.items():
        if snippet not in text:
            failures.append(f"MISSING_SNIPPET:{name}:{snippet}")
    status = "PASS" if not failures else "FAIL"
    print(f"r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation_audit_status={status}")
    print(f"pass_count={len(REQUIRED_SNIPPETS) + len(TARGETS) - len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
