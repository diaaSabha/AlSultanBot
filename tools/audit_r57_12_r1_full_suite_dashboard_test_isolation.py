from pathlib import Path

VERSION = "0.45.7.57-r57.12-r1-dashboard-test-isolation-audit"

ROOT = Path.cwd()
REQUIRED_FILES = [
    Path("tests/test_r57_12_dashboard_visual_parity_patch.py"),
    Path("tests/test_r57_12_dashboard_pnl_formula_patch.py"),
    Path("tests/test_r57_12_dashboard_complete_portfolio_view_patch.py"),
    Path("data/autoedge_24h_controlled_paper_portfolio_observation_lifecycle_ttl_repair_r57_12_r1.py"),
]
FORBIDDEN_TEST_FRAGMENTS = [
    'R57_12_READ_ONLY_DASHBOARD_READY_COMPLETE_PORTFOLIO_VIEW',
    'realized closed + open unrealized',
]
REQUIRED_TEST_FRAGMENT = "Compatibility guard"


def main():
    findings = []

    for rel in REQUIRED_FILES:
        exists = (ROOT / rel).exists()
        findings.append((f"required_file_exists:{rel.as_posix()}", exists))

    test_files = [
        ROOT / "tests/test_r57_12_dashboard_visual_parity_patch.py",
        ROOT / "tests/test_r57_12_dashboard_pnl_formula_patch.py",
        ROOT / "tests/test_r57_12_dashboard_complete_portfolio_view_patch.py",
    ]
    for path in test_files:
        if path.exists():
            text = path.read_text(encoding="utf-8")
            findings.append((f"compatibility_marker_present:{path.name}", REQUIRED_TEST_FRAGMENT in text))
            for frag in FORBIDDEN_TEST_FRAGMENTS:
                findings.append((f"stale_assertion_removed:{path.name}:{frag}", frag not in text))
        else:
            findings.append((f"compatibility_marker_present:{path.name}", False))

    r1_path = ROOT / "data/autoedge_24h_controlled_paper_portfolio_observation_lifecycle_ttl_repair_r57_12_r1.py"
    if r1_path.exists():
        text = r1_path.read_text(encoding="utf-8")
        findings.append(("r57_12_r1_mentions_ttl_cycles", "position_ttl_cycles" in text or "POSITION_TTL" in text or "ttl" in text.lower()))
        findings.append(("r57_12_r1_mentions_no_real_orders", "real_order" in text))
        findings.append(("r57_12_r1_mentions_live_trading_lock", "live_trading" in text))
    else:
        findings.extend([
            ("r57_12_r1_mentions_ttl_cycles", False),
            ("r57_12_r1_mentions_no_real_orders", False),
            ("r57_12_r1_mentions_live_trading_lock", False),
        ])

    failures = [name for name, ok in findings if not ok]
    status = "PASS" if not failures else "FAIL"
    print(f"r57_12_r1_dashboard_test_isolation_audit_status={status}")
    print(f"overall_status={status}")
    print(f"version={VERSION}")
    print(f"finding_count={len(findings)}")
    print(f"pass_count={len(findings)-len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")


if __name__ == "__main__":
    main()
