"""Static and import audit for r53.0 label-first signal-quality rebuild."""
from __future__ import annotations

from pathlib import Path
import ast
import importlib
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

REQUIRED_FILES = [
    "research/label_first_signal_quality_rebuild_r53.py",
    "data/label_first_signal_quality_rebuild_r53.py",
    "tests/test_label_first_signal_quality_rebuild_r53.py",
    "docs/LABEL_FIRST_SIGNAL_QUALITY_REBUILD_R53.md",
]

FORBIDDEN_RUNTIME_TOKENS = [
    "/api/v3/order",
    "/api/v3/account",
    "apiKey",
    "X-MBX-APIKEY",
    "SIGNED",
    "create_order",
    "send_order",
    "paper_trading_started = True",
    "paper_order_created = True",
    "real_order_created = True",
    "live_trading = True",
]

REQUIRED_SOURCE_TOKENS = [
    "VERSION = \"0.45.7.53-r53.0\"",
    "DEFAULT_INTERVAL = \"1h\"",
    "DEFAULT_TARGET_KLINES_PER_SYMBOL = 10_000",
    "PUBLIC_KLINES_PATH = \"/api/v3/klines\"",
    "LABEL_HORIZON_BARS = 12",
    "TARGET_REWARD_R = 1.35",
    "label_first_dataset_only",
    "information_bars_used",
    "price_extension_signal_used",
    "build_feature_label_rows",
    "_simulate_triple_barrier_label",
]


def main() -> int:
    root = Path.cwd()
    failures: list[str] = []
    for rel in REQUIRED_FILES:
        if not (root / rel).exists():
            failures.append(f"MISSING_FILE:{rel}")
    source_path = root / "research/label_first_signal_quality_rebuild_r53.py"
    source = source_path.read_text(encoding="utf-8") if source_path.exists() else ""
    if source:
        try:
            ast.parse(source)
        except SyntaxError as exc:
            failures.append(f"SYNTAX_ERROR:{source_path}:{exc}")
        for token in REQUIRED_SOURCE_TOKENS:
            if token not in source:
                failures.append(f"REQUIRED_TOKEN_MISSING:{token}")
        for token in FORBIDDEN_RUNTIME_TOKENS:
            if token in source:
                failures.append(f"FORBIDDEN_RUNTIME_TOKEN:{token}")
    try:
        module = importlib.import_module("research.label_first_signal_quality_rebuild_r53")
        if module.VERSION != "0.45.7.53-r53.0":
            failures.append("VERSION_MISMATCH")
        if module.DEFAULT_INTERVAL != "1h":
            failures.append("INTERVAL_NOT_LOCKED_TO_1H")
        if module.FORBIDDEN_BOUNDARIES.get("information_bars_used") is not False:
            failures.append("INFORMATION_BAR_BOUNDARY_NOT_FALSE")
        if module.FORBIDDEN_BOUNDARIES.get("paper_trading_started") is not False:
            failures.append("PAPER_START_BOUNDARY_NOT_FALSE")
        if module.FORBIDDEN_BOUNDARIES.get("order_endpoint_used") is not False:
            failures.append("ORDER_ENDPOINT_BOUNDARY_NOT_FALSE")
        fixture = module.generate_fixture_candles("BTCUSDT", 320)
        rows = module.build_feature_label_rows(fixture)
        if not rows:
            failures.append("FIXTURE_FEATURE_ROWS_NOT_CREATED")
        else:
            first = rows[0]
            if first.entry_open_time_ms <= first.close_time_ms:
                failures.append("ENTRY_NOT_NEXT_BAR_OPEN_AFTER_LABEL_CLOSE")
            if first.long_exit_reason not in {"TARGET", "STOP", "TIME_LIMIT", "INVALID"}:
                failures.append("LONG_LABEL_EXIT_REASON_INVALID")
            if first.short_exit_reason not in {"TARGET", "STOP", "TIME_LIMIT", "INVALID"}:
                failures.append("SHORT_LABEL_EXIT_REASON_INVALID")
    except Exception as exc:
        failures.append(f"IMPORT_OR_FIXTURE_FAILURE:{type(exc).__name__}:{exc}")

    pass_count = 0
    pass_count += len(REQUIRED_FILES)
    pass_count += len(REQUIRED_SOURCE_TOKENS)
    pass_count += len(FORBIDDEN_RUNTIME_TOKENS)
    pass_count += 10
    if failures:
        print("r53_label_first_signal_quality_rebuild_audit_status=FAIL")
    else:
        print("r53_label_first_signal_quality_rebuild_audit_status=PASS")
    print(f"pass_count={pass_count - len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
