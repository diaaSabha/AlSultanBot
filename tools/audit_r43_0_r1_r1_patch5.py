from pathlib import Path

REQUIRED_FILES = [
    "research/paper_runtime_shadow_validation_controlled_micro_sizing_candidate.py",
    "tests/test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate.py",
    "tests/test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate_r1_r1_patch5.py",
]
REQUIRED_TOKENS = [
    "VERSION = \"0.43.0-r1-r1-patch5\"",
    "real_order_request_created\": False",
    "real_order_submitted\": False",
    "live_trading_enabled\": False",
    "private_endpoint_used\": False",
    "signed_request_used\": False",
    "order_endpoint_used\": False",
    "next_candidate_activation_allowed\": False",
    "runtime_publish_allowed\": False",
]


def main() -> int:
    fails = []
    root = Path.cwd()
    for rel in REQUIRED_FILES:
        if not (root / rel).exists():
            fails.append(f"MISSING_FILE:{rel}")
    runtime = root / "research/paper_runtime_shadow_validation_controlled_micro_sizing_candidate.py"
    text = runtime.read_text(encoding="utf-8") if runtime.exists() else ""
    for token in REQUIRED_TOKENS:
        if token not in text:
            fails.append(f"MISSING_TOKEN:{token}")
    print(f"audit_status={'PASS' if not fails else 'FAIL'}")
    print(f"pass_count={len(REQUIRED_FILES) + len(REQUIRED_TOKENS) - len(fails)}")
    print(f"fail_count={len(fails)}")
    for fail in fails:
        print(fail)
    return 0 if not fails else 1

if __name__ == "__main__":
    raise SystemExit(main())
