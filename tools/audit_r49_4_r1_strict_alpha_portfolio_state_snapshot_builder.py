from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    ROOT / "research" / "strict_alpha_portfolio_state_snapshot_builder_r49_r1.py",
    ROOT / "data" / "alpha_portfolio_state_snapshot_builder_r49_r1.py",
    ROOT / "tests" / "test_strict_alpha_portfolio_state_snapshot_builder_r49_r1.py",
    ROOT / "docs" / "R49_4_R1_STRICT_ALPHA_PORTFOLIO_STATE_SNAPSHOT_COMPLETION.md",
]
FORBIDDEN = ["send_order", "create_order", "private_endpoint_used=True", "paper_trading_started=True", "runtime_parameters_published=True"]
REQUIRED_SNIPPETS = [
    "FORBIDDEN_WEIGHT_SOURCES",
    "full_l2_depth_snapshot",
    "ttl_delta_ms_actual",
    "portfolio_beta_computed",
    "StrictAlphaTriggerPayload",
    "StrictPortfolioStatePayload",
    "dynamic_sizing_calculated",
]

def main():
    failures = []
    pass_count = 0
    for path in FILES:
        if path.exists():
            pass_count += 1
        else:
            failures.append(f"missing file: {path.relative_to(ROOT)}")
    combined = "\n".join(p.read_text(encoding="utf-8") for p in FILES if p.exists())
    for token in REQUIRED_SNIPPETS:
        if token in combined:
            pass_count += 1
        else:
            failures.append(f"missing required snippet: {token}")
    lower = combined.lower()
    for token in FORBIDDEN:
        if token.lower() in lower:
            failures.append(f"forbidden token present: {token}")
        else:
            pass_count += 1
    status = "PASS" if not failures else "FAIL"
    print(f"r49_4_r1_strict_alpha_portfolio_snapshot_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1

if __name__ == "__main__":
    raise SystemExit(main())
