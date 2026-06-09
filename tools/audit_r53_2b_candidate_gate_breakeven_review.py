from pathlib import Path

REQUIRED_FILES = [
    "research/candidate_gate_breakeven_review_r53_2b.py",
    "data/candidate_gate_breakeven_review_r53_2b.py",
    "tests/test_candidate_gate_breakeven_review_r53_2b.py",
    "docs/CANDIDATE_GATE_BREAKEVEN_REVIEW_R53_2B.md",
]
REQUIRED_SNIPPETS = {
    "research/candidate_gate_breakeven_review_r53_2b.py": [
        "FIXED_R53_2_WIN_RATE_GATE = 0.506",
        "DEFAULT_DYNAMIC_BREAKEVEN_REVIEW_GATE = 0.482",
        '"holdout_metrics_calculated": False',
        '"oos_validation_used": False',
        '"paper_start_allowed": False',
        '"real_order_created": False',
        '"runtime_parameters_published": False',
        "R54_0_PUBLIC_DERIVATIVES_FEATURE_EXPANSION_NO_ACTIVATION",
        "R53_2C_DYNAMIC_BREAKEVEN_GATE_RECALIBRATION_NO_ACTIVATION",
    ],
}

def main() -> None:
    failures = []
    pass_count = 0
    for rel in REQUIRED_FILES:
        if Path(rel).exists():
            pass_count += 1
        else:
            failures.append(f"MISSING_FILE:{rel}")
    for rel, snippets in REQUIRED_SNIPPETS.items():
        text = Path(rel).read_text(encoding="utf-8") if Path(rel).exists() else ""
        for snippet in snippets:
            expected = snippet if isinstance(snippet, str) else repr(snippet)
            if expected in text:
                pass_count += 1
            else:
                failures.append(f"MISSING_SNIPPET:{rel}:{expected}")
    status = "PASS" if not failures else "FAIL"
    print(f"r53_2b_candidate_gate_breakeven_review_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
