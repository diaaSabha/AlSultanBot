from pathlib import Path

REQUIRED_FILES = [
    Path("research/public_derivatives_history_coverage_remediation_r54_0a.py"),
    Path("data/public_derivatives_history_coverage_remediation_r54_0a.py"),
    Path("tests/test_public_derivatives_history_coverage_remediation_r54_0a.py"),
    Path("docs/PUBLIC_DERIVATIVES_HISTORY_COVERAGE_REMEDIATION_R54_0A.md"),
]
REQUIRED_TOKENS = [
    "0.45.7.54-r54.0A",
    "recent_derivatives_window_mode",
    "full_10000h_derivative_coverage_required",
    "chunked_derivative_pagination_used",
    "fetch_derivative_points_chunked_by_time",
    "FUNDING_RATE_PATH",
    "OPEN_INTEREST_HIST_PATH",
    "GLOBAL_LONG_SHORT_RATIO_PATH",
    "TAKER_LONG_SHORT_RATIO_PATH",
    "triple_barrier_labels_preserved=True",
    "information_bars_used=False",
    "price_extension_signal_used=False",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "paper_start_allowed=False",
    "runtime_parameters_published=False",
]
FORBIDDEN_TOKENS = [
    "apiKey",
    "X-MBX-APIKEY",
    "/fapi/v1/order",
    "/api/v3/order",
    "create_order",
    "place_order",
]

def main() -> int:
    failures = []
    for path in REQUIRED_FILES:
        if not path.exists():
            failures.append(f"MISSING_FILE:{path}")
    research_path = Path("research/public_derivatives_history_coverage_remediation_r54_0a.py")
    text = research_path.read_text(encoding="utf-8") if research_path.exists() else ""
    for token in REQUIRED_TOKENS:
        if token not in text:
            failures.append(f"MISSING_TOKEN:{token}")
    for token in FORBIDDEN_TOKENS:
        if token in text:
            failures.append(f"FORBIDDEN_TOKEN:{token}")
    status = "PASS" if not failures else "FAIL"
    print(f"r54_0a_public_derivatives_history_coverage_remediation_audit_status={status}")
    print(f"pass_count={len(REQUIRED_FILES) + len(REQUIRED_TOKENS) - len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1

if __name__ == "__main__":
    raise SystemExit(main())
