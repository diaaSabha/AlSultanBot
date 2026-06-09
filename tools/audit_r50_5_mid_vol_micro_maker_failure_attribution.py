from pathlib import Path

REQUIRED_FILES = [
    'research/information_bar_mid_vol_micro_maker_failure_attribution_r50_5.py',
    'data/information_bar_mid_vol_micro_maker_failure_attribution_r50_5.py',
    'tests/test_information_bar_mid_vol_micro_maker_failure_attribution_r50_5.py',
    'docs/R50_5_MID_VOL_MICRO_MAKER_FAILURE_ATTRIBUTION.md',
]
REQUIRED_STRINGS = [
    'failure_attribution_only',
    'positive_subcell_review_created',
    'sample_size_power_review_created',
    'tca_coverage_gap_review_created',
    'redesign_created": False',
    'new_candidate_created": False',
    'threshold_tuning_allowed": False',
    'runtime_publish_allowed": False',
    'orders_not_created": True',
    'paper_start_disabled": True',
]
FORBIDDEN_STRINGS = [
    'create_order(',
    'signed_request(',
    'api_key =',
    'grid_search_allowed": True',
    'threshold_tuning_allowed": True',
    'paper_trading_started": True',
    'runtime_parameters_published": True',
]


def main():
    root = Path(__file__).resolve().parents[1]
    failures = []
    for rel in REQUIRED_FILES:
        if not (root / rel).exists():
            failures.append(f'MISSING_FILE:{rel}')
    code = (root / 'research/information_bar_mid_vol_micro_maker_failure_attribution_r50_5.py').read_text(encoding='utf-8')
    for s in REQUIRED_STRINGS:
        if s not in code:
            failures.append(f'MISSING_REQUIRED_STRING:{s}')
    for s in FORBIDDEN_STRINGS:
        if s in code:
            failures.append(f'FORBIDDEN_STRING_PRESENT:{s}')
    status = 'PASS' if not failures else 'FAIL'
    pass_count = len(REQUIRED_FILES) + len(REQUIRED_STRINGS) + len(FORBIDDEN_STRINGS) - len(failures)
    print(f'r50_5_mid_vol_micro_maker_failure_attribution_audit_status={status}')
    print(f'pass_count={pass_count}')
    print(f'fail_count={len(failures)}')
    print(f'failures={failures}')
    if failures:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
