"""Static audit for r53.2 Fixed Signal Candidate Construction."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
MODULES = [
    ROOT / "research" / "fixed_signal_candidate_construction_r53_2.py",
    ROOT / "data" / "fixed_signal_candidate_construction_r53_2.py",
    ROOT / "tests" / "test_fixed_signal_candidate_construction_r53_2.py",
    ROOT / "docs" / "FIXED_SIGNAL_CANDIDATE_CONSTRUCTION_R53_2.md",
]
REQUIRED_TOKENS = {
    "research/fixed_signal_candidate_construction_r53_2.py": [
        "VERSION = \"0.45.7.53-r53.2\"",
        "train_only_candidate_construction",
        "holdout_metrics_calculated",
        "oos_validation_used",
        "walk_forward_validation_used",
        "parameter_tuning_on_oos",
        "information_bars_used",
        "price_extension_signal_used",
        "r50_r51_signal_used",
        "paper_start_allowed",
        "real_order_created",
        "runtime_parameters_published",
        "R53_3_WALK_FORWARD_OOS_VALIDATION_NO_ACTIVATION",
        "R53_2A_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION",
        "split == \"TRAIN\"",
        "split == \"HOLDOUT\"",
        "construct_candidate_rows",
        "candidate_specs",
        "ADX_VOLUME_MTF_ALIGNMENT",
        "COMPOSITE_INSTITUTIONAL_FILTER",
    ],
    "data/fixed_signal_candidate_construction_r53_2.py": [
        "research.fixed_signal_candidate_construction_r53_2",
        "main",
    ],
    "tests/test_fixed_signal_candidate_construction_r53_2.py": [
        "test_r53_2_constructs_candidates_from_train_only",
        "test_r53_2_blocks_bad_source_contract",
        "holdout_metrics_calculated",
    ],
    "docs/FIXED_SIGNAL_CANDIDATE_CONSTRUCTION_R53_2.md": [
        "Train Only",
        "No Activation",
        "HOLDOUT",
        "r53.3",
    ],
}
FORBIDDEN_TOKENS = [
    "send_order", "create_order", "order/test", "api_key =", "API_SECRET", "SIGNED",
    "paper_trading_started=True", "live_trading=True", "runtime_parameters_published=True",
]


def main() -> int:
    failures: list[str] = []
    pass_count = 0
    for path in MODULES:
        if path.exists():
            pass_count += 1
        else:
            failures.append(f"MISSING_FILE:{path.relative_to(ROOT)}")
    for rel, tokens in REQUIRED_TOKENS.items():
        path = ROOT / rel
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        for token in tokens:
            if token in text:
                pass_count += 1
            else:
                failures.append(f"MISSING_TOKEN:{rel}:{token}")
    combined = "\n".join(path.read_text(encoding="utf-8") for path in MODULES if path.exists())
    for token in FORBIDDEN_TOKENS:
        if token in combined:
            failures.append(f"FORBIDDEN_TOKEN:{token}")
        else:
            pass_count += 1
    status = "PASS" if not failures else "FAIL"
    print(f"r53_2_fixed_signal_candidate_construction_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
