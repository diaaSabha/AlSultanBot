"""Static audit for r48.9-r9-r1 package."""

from __future__ import annotations

from pathlib import Path
import ast

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    ROOT / "data" / "institutional_atr_extended_information_bar_geometry_r48_diagnostic.py",
    ROOT / "tests" / "test_institutional_atr_extended_information_bar_geometry_r48.py",
    ROOT / "docs" / "R48_9_R9_R1_INSTITUTIONAL_ATR_EXTENDED_INFORMATION_BAR_GEOMETRY.md",
]
REQUIRED_TEXT = {
    "0.45.7.48-r48.9-r9-r1-hotfix": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "memory/institutional_event_tape_extended_imbalance_public": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "r48_9_r8_r3_extended_imbalance_coverage_report.json": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "r48_9_r8_r3_extended_information_bars.csv": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "r9_r1_atr_geometry_allowed_for_review": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "coverage_failure_count": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "r9_readiness_failure_count": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "replay_validation_executed": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "runtime_parameters_published": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "paper_trading_started": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "fixed_timeframe_klines_used": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "BANNED_KLINE_COLUMNS": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "event_true_range": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "causal_capped_true_range": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "tca_adjusted_cost_r_review_only": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "zero_duration_bar_count": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "NEGATIVE_DURATION_MS_VALUES_PRESENT": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
    "SOURCE_TRADE_LEVEL_AGGTRADES_EVIDENCE_MISSING": ROOT / "research" / "institutional_atr_geometry_on_extended_information_bars.py",
}
FORBIDDEN_TEXT = [
    "create_order",
    "submit_order",
    "api_key_secret",
    "SIGNED",
    "paper_start_allowed=True",
    "live_trading=True",
    "runtime_parameters_published=True",
    "replay_validation_executed=True",
    "information_bar_parameters_tuned=True",
]


def main() -> None:
    failures = []
    pass_count = 0
    for file in FILES:
        if file.exists():
            pass_count += 1
        else:
            failures.append(f"MISSING_FILE:{file.relative_to(ROOT)}")
            continue
        try:
            ast.parse(file.read_text(encoding="utf-8")) if file.suffix == ".py" else None
            pass_count += 1
        except SyntaxError as exc:
            failures.append(f"SYNTAX_ERROR:{file.relative_to(ROOT)}:{exc}")
    for needle, file in REQUIRED_TEXT.items():
        text = file.read_text(encoding="utf-8") if file.exists() else ""
        if needle in text:
            pass_count += 1
        else:
            failures.append(f"REQUIRED_TEXT_MISSING:{needle}:{file.relative_to(ROOT)}")
    combined = "\n".join(file.read_text(encoding="utf-8", errors="ignore") for file in FILES if file.exists())
    for needle in FORBIDDEN_TEXT:
        if needle in combined:
            failures.append(f"FORBIDDEN_TEXT_FOUND:{needle}")
        else:
            pass_count += 1
    status = "PASS" if not failures else "FAIL"
    print(f"r48_9_r9_r1_hotfix_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
