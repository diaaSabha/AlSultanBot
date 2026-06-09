from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

TARGET = Path("data/institutional_entry_refinement_r60_4_r2.py")
REPORT_PATH = Path("memory/institutional_runner_v2/r60_18_hf9b_soft_variable_fix_report.json")
BAD_LINE = 'entry_soft_block_codes.append("TRUE_EMA_STACK_NOT_BULLISH_SOFT_WARNING")'
GOOD_LINE = 'soft.append("TRUE_EMA_STACK_NOT_BULLISH_SOFT_WARNING")'
MARKER = "HF9B_TRUE_EMA_STACK_SOFT_VARIABLE_FIX_APPLIED = True"


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def apply_patch() -> dict:
    if not TARGET.exists():
        raise FileNotFoundError(str(TARGET))

    text = TARGET.read_text(encoding="utf-8")
    backup = TARGET.with_suffix(".py.r60_18_hf9b_backup")
    if not backup.exists():
        backup.write_text(text, encoding="utf-8")

    replacement_count = text.count(BAD_LINE)
    if replacement_count:
        text = text.replace(BAD_LINE, GOOD_LINE)

    if MARKER not in text:
        text += f"\n\n# r60.18-HF9b marker: TRUE_EMA_STACK soft warning uses the existing r60.4-r2 soft list.\n{MARKER}\n"

    TARGET.write_text(text, encoding="utf-8")

    report = {
        "patch_name": "r60.18-HF9b Soft Variable Fix",
        "timestamp_utc": utc_now(),
        "target": str(TARGET),
        "backup": str(backup),
        "replacement_count": replacement_count,
        "bad_line_remaining": BAD_LINE in text,
        "good_line_present": GOOD_LINE in text,
        "marker_present": MARKER in text,
        "decision": "HF9B_PATCH_APPLIED_RESTART_RUNNER_REQUIRED" if replacement_count else "HF9B_NO_BAD_LINE_FOUND_VERIFY_ALREADY_FIXED",
        "paper_only": True,
        "real_order_submitted": False,
        "live_trading": False,
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report


def main() -> None:
    report = apply_patch()
    print(f"hf9b_patch_decision={report['decision']}")
    print(f"replacement_count={report['replacement_count']}")
    print(f"bad_line_remaining={report['bad_line_remaining']}")
    print(f"good_line_present={report['good_line_present']}")


if __name__ == "__main__":
    main()
