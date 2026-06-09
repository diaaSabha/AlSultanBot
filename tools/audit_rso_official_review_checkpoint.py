"""Static audit for CleanFull v0.45.6.11-r9-r11."""
from __future__ import annotations

from pathlib import Path

REQUIRED_FILES = [
    "research/rso_official_review_checkpoint_constants.py",
    "research/rso_official_review_checkpoint_engine.py",
    "tools/audit_rso_official_review_checkpoint.py",
    "tests/test_rso_official_review_checkpoint_static.py",
    "docs/RSO_OFFICIAL_REVIEW_CHECKPOINT.md",
    "requirements-rso-official-review-checkpoint.txt",
    "RUN_CLEANFULL_v0.45.6.11-r9-r11.ps1",
]

REQUIRED_ENGINE_TOKENS = [
    "RSO_OFFICIAL_REVIEW_CHECKPOINT_READY_FOR_REVIEW",
    "RULE_SELECTION_OBJECTIVE_CMAB_FULL_LITERAL_READY_FOR_MULTI_SYMBOL_ROBUSTNESS_REVIEW",
    "RSO_FINAL_INTEGRITY_LEAKAGE_TIME_AUDIT_READY_FOR_REVIEW",
    "artifact_manifest_created",
    "frozen_artifact_copy_integrity_passed",
    "governance_freeze_report_created",
    "no_real_money_execution",
    "real_order_request_created",
    "live_trading_enabled",
    "network_used",
]

FORBIDDEN_TOKENS = [
    "send_order(",
    "create_order(",
    "submit_order(",
    "signed_request",
    "api_key_input_allowed = True",
    "live_trading_enabled = True",
]


def main() -> None:
    root = Path.cwd()
    failures = []
    passes = []
    for rel in REQUIRED_FILES:
        if (root / rel).exists():
            passes.append(f"FILE_PRESENT:{rel}")
        else:
            failures.append(f"FILE_MISSING:{rel}")
    engine_path = root / "research/rso_official_review_checkpoint_engine.py"
    text = engine_path.read_text(encoding="utf-8") if engine_path.exists() else ""
    for token in REQUIRED_ENGINE_TOKENS:
        if token in text:
            passes.append(f"TOKEN_PRESENT:{token}")
        else:
            failures.append(f"TOKEN_MISSING:{token}")
    combined = ""
    for rel in REQUIRED_FILES:
        p = root / rel
        if p.exists() and p.is_file():
            combined += p.read_text(encoding="utf-8", errors="ignore") + "\n"
    for token in FORBIDDEN_TOKENS:
        if token in combined:
            failures.append(f"FORBIDDEN_TOKEN:{token}")
        else:
            passes.append(f"FORBIDDEN_ABSENT:{token}")
    print(f"overall_status={'PASS' if not failures else 'FAIL'}")
    print(f"pass_count={len(passes)}")
    print(f"fail_count={len(failures)}")
    for item in failures:
        print(item)
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
