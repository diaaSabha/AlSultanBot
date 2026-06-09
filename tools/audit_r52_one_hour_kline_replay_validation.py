from __future__ import annotations

from pathlib import Path

REQUIRED_FILES = [
    "research/one_hour_kline_replay_validation_r52.py",
    "data/one_hour_kline_replay_validation_r52.py",
    "tests/test_one_hour_kline_replay_validation_r52.py",
    "docs/ONE_HOUR_KLINE_REPLAY_VALIDATION_R52.md",
]
REQUIRED_TOKENS = {
    "research/one_hour_kline_replay_validation_r52.py": [
        'VERSION = "0.45.7.52-r52.0"',
        'DEFAULT_INTERVAL = "1h"',
        'original_r48_9_signal_preserved=True',
        'only_interval_changed_to_1h=True',
        '"information_bars_used": False',
        '"price_extension_signal_used": False',
        'edge_evidence_approved_for_activation=False',
        'paper_start_allowed=False',
        'real_order_created',
        'runtime_parameters_published',
        'run_replay_for_symbol',
        'gross_edge_candidate_found',
        'net_edge_candidate_found',
    ],
    "data/one_hour_kline_replay_validation_r52.py": [
        "from research.one_hour_kline_replay_validation_r52 import main",
    ],
    "tests/test_one_hour_kline_replay_validation_r52.py": [
        "test_r52_preserves_original_signal_and_uses_1h",
        "test_r52_can_detect_gross_edge_without_activation",
    ],
}


def main() -> int:
    failures = []
    for rel in REQUIRED_FILES:
        if not Path(rel).exists():
            failures.append(f"MISSING_FILE:{rel}")
    for rel, tokens in REQUIRED_TOKENS.items():
        path = Path(rel)
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        for token in tokens:
            if token not in text:
                failures.append(f"MISSING_TOKEN:{rel}:{token}")
    status = "PASS" if not failures else "FAIL"
    print(f"r52_one_hour_kline_replay_validation_audit_status={status}")
    print(f"pass_count={len(REQUIRED_FILES) + sum(len(v) for v in REQUIRED_TOKENS.values()) - len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
