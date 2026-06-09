from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PATCH_NAME = "r60.18-HF9 TRUE EMA Stack Soft Gate Repair"
PATCH_VERSION = "0.45.7.60-r60.18-hf9"
TARGET_CODE = "TRUE_EMA_STACK_NOT_BULLISH"
SOFT_CODE = "TRUE_EMA_STACK_NOT_BULLISH_SOFT_WARNING"
REPORT_PATH = Path("memory/institutional_runner_v2/r60_18_hf9_ema_stack_soft_gate_repair_report.json")


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def find_candidate_files(root: Path = Path(".")) -> list[Path]:
    candidates: list[Path] = []
    for path in (root / "data").rglob("*.py"):
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if TARGET_CODE in text and ("entry_hard_block_codes" in text or "hard_block" in text or "hard_blocks" in text):
            candidates.append(path)
    return candidates


def choose_soft_container(text: str) -> str:
    if "entry_soft_block_codes" in text:
        return "entry_soft_block_codes"
    if "soft_block_codes" in text:
        return "soft_block_codes"
    if "entry_soft_blocks" in text:
        return "entry_soft_blocks"
    if "soft_blocks" in text:
        return "soft_blocks"
    return "entry_soft_block_codes"


def patch_text(text: str) -> tuple[str, int, list[str]]:
    soft_container = choose_soft_container(text)
    replacements: list[str] = []
    changed = 0
    lines = text.splitlines(keepends=True)
    new_lines: list[str] = []

    append_regex = re.compile(
        r'^(?P<indent>\s*)(?P<container>[A-Za-z_][A-Za-z0-9_]*)\.append\((?P<quote>[\'"])TRUE_EMA_STACK_NOT_BULLISH(?P=quote)\)(?P<tail>.*)$'
    )

    for line in lines:
        match = append_regex.match(line.rstrip("\n\r"))
        if match:
            container = match.group("container")
            indent = match.group("indent")
            tail = "\n" if line.endswith("\n") else ""
            # Only move hard-block containers. If it is already a soft container, leave it.
            if "hard" in container.lower():
                new_lines.append(f'{indent}{soft_container}.append("{SOFT_CODE}"){tail}')
                changed += 1
                replacements.append(f"{container}.append({TARGET_CODE}) -> {soft_container}.append({SOFT_CODE})")
                continue

        # Common direct string in hard-code list literals; keep report-only if not safely movable.
        new_lines.append(line)

    patched = "".join(new_lines)

    # If code builds hard block with list append through a helper function or direct constants,
    # replace hard-code string with soft code only in obvious hard block assignment contexts.
    direct_patterns = [
        f'"{TARGET_CODE}"',
        f"'{TARGET_CODE}'",
    ]

    if changed == 0:
        # Conservative fallback: rename the code so it no longer becomes the hard blocker
        # and add a module marker. This avoids changing unrelated checks.
        for pattern in direct_patterns:
            if pattern in patched:
                patched = patched.replace(pattern, f'"{SOFT_CODE}"')
                changed += 1
                replacements.append(f"{pattern} -> {SOFT_CODE}")
                break

    marker = "\n\n# r60.18-HF9 marker: 5m TRUE_EMA_STACK_NOT_BULLISH moved out of hard-entry blocker.\nHF9_TRUE_EMA_STACK_5M_SOFT_GATE_REPAIR_APPLIED = True\n"
    if "HF9_TRUE_EMA_STACK_5M_SOFT_GATE_REPAIR_APPLIED" not in patched:
        patched += marker

    return patched, changed, replacements


def apply_patch(root: Path = Path(".")) -> dict[str, Any]:
    files = find_candidate_files(root)
    patched_files: list[dict[str, Any]] = []
    failures: list[str] = []

    for path in files:
        text = path.read_text(encoding="utf-8", errors="ignore")
        patched, changed, replacements = patch_text(text)
        if changed <= 0:
            failures.append(f"NO_REPLACEMENT:{path}")
            continue
        backup = path.with_suffix(path.suffix + ".r60_18_hf9_backup")
        if not backup.exists():
            backup.write_text(text, encoding="utf-8")
        path.write_text(patched, encoding="utf-8")
        patched_files.append(
            {
                "path": str(path),
                "backup": str(backup),
                "replacement_count": changed,
                "replacements": replacements,
            }
        )

    report = {
        "patch_name": PATCH_NAME,
        "version": PATCH_VERSION,
        "timestamp_utc": utc_now(),
        "candidate_file_count": len(files),
        "patched_file_count": len(patched_files),
        "patched_files": patched_files,
        "failures": failures,
        "decision": "PATCH_APPLIED_RESTART_RUNNER_REQUIRED" if patched_files else "PATCH_NOT_APPLIED_NO_MATCH",
        "strict_runtime_must_restart": True,
        "paper_only": True,
        "real_order_submitted": False,
        "live_trading": False,
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report


def main() -> None:
    report = apply_patch()
    print(f"hf9_patch_decision={report['decision']}")
    print(f"candidate_file_count={report['candidate_file_count']}")
    print(f"patched_file_count={report['patched_file_count']}")
    print("patched_files=" + json.dumps(report["patched_files"], indent=2))
    print("failures=" + json.dumps(report["failures"], indent=2))


if __name__ == "__main__":
    main()
