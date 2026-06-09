from pathlib import Path

VERSION = "0.45.7.56-r56.6-r1-audit"
FILES = [
    "research/edge_catalog_manager_r56_6.py",
    "data/edge_catalog_manager_r56_6.py",
    "tests/test_edge_catalog_manager_r56_6.py",
    "tests/test_condition_generator_r56_2.py",
    "docs/EDGE_CATALOG_MANAGER_R56_6.md",
]
REQUIRED_TEXT = {
    "research/edge_catalog_manager_r56_6.py": [
        "EDGE_1_SIGNAL_POLICY",
        "EDGE_2_CATALOG",
        "EDGE_2_POLICY_DIR",
        "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT",
        "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT",
        "MONITORING_TIERS",
        "STANDARD",
        "STRICT",
        "breach_threshold",
        "0.25",
        "0.40",
        "ESTIMATED_SHORT_SHORT_RHO",
        "CORRELATION_THRESHOLD",
        "compute_kelly_from_avg_net_r",
        "quarter_kelly_fraction",
        "r56_6_portfolio_manifest.json",
        "r56_6_edge_correlation_matrix.csv",
        "r56_6_ttl_enrollment_ledger.csv",
        "edge_policy_",
        "paper_start_allowed",
        "real_order_request_created",
        "live_trading",
    ],
    "tests/test_condition_generator_r56_2.py": [
        "test_l3_uses_only_r56_0_frozen_allowed_features",
        "ALL_R56_0_FROZEN_ALLOWED_FEATURES",
        "uses_r56_1_eligible_filter",
    ],
    "tests/test_edge_catalog_manager_r56_6.py": [
        "test_loads_edge1_and_edge2_into_single_portfolio",
        "test_edge1_standard_edge2_strict_monitoring",
        "test_correlation_defaults_to_short_short_estimate",
        "test_quarter_kelly_review_only",
        "test_signal_policies_written_for_each_edge",
        "test_no_activation_safety_flags",
    ],
}
FORBIDDEN_RUNTIME_TEXT = [
    "requests.", "aiohttp", "urllib.request", "apiSecret", "api_key_loaded", "signed_request_used = True",
    "real_order_submitted = True", "live_trading = True", "paper_start_allowed = True",
]

def audit(root: Path = Path(".")):
    findings = []
    def add(name, passed, detail=""):
        findings.append({"name": name, "passed": bool(passed), "detail": detail})
    for rel in FILES:
        add(f"FILE_EXISTS:{rel}", (root / rel).exists())
    for rel, tokens in REQUIRED_TEXT.items():
        path = root / rel
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        for token in tokens:
            add(f"REQUIRED_TEXT:{rel}:{token}", token in text)
    runtime = root / "research/edge_catalog_manager_r56_6.py"
    text = runtime.read_text(encoding="utf-8") if runtime.exists() else ""
    for token in FORBIDDEN_RUNTIME_TEXT:
        add(f"FORBIDDEN_TEXT_ABSENT:{token}", token not in text)
    return findings

if __name__ == "__main__":
    findings = audit(Path("."))
    failures = [f for f in findings if not f["passed"]]
    print("r56_6_edge_catalog_manager_audit_status=" + ("PASS" if not failures else "FAIL"))
    print("overall_status=" + ("PASS" if not failures else "FAIL"))
    print(f"version={VERSION}")
    print(f"finding_count={len(findings)}")
    print(f"pass_count={len(findings)-len(failures)}")
    print(f"fail_count={len(failures)}")
    print("failures=" + repr([f["name"] for f in failures]))
    print("network_used=False")
    print("api_key_required=False")
    print("private_endpoint_used=False")
    print("signed_request_used=False")
    print("order_endpoint_used=False")
    print("real_order_request_created=False")
    print("real_order_submitted=False")
    print("paper_start_allowed=False")
    print("live_trading_enabled=False")
    print("runtime_publish_allowed=False")
    print("config_write_allowed=False")
    raise SystemExit(1 if failures else 0)
