from __future__ import annotations

from pathlib import Path

TARGET = Path("research/expanded_telemetry_component_calibration_rerun.py")
MARKER = "path.parent.mkdir(parents=True, exist_ok=True)"


def main() -> int:
    if not TARGET.exists():
        print("expanded_telemetry_write_csv_hotfix_status=SKIPPED")
        print(f"target_missing={TARGET}")
        return 0
    text = TARGET.read_text(encoding="utf-8")
    if MARKER in text:
        print("expanded_telemetry_write_csv_hotfix_status=PASS")
        print("already_applied=True")
        return 0
    needle = 'with path.open("w", encoding="utf-8", newline="") as handle:'
    if needle not in text:
        print("expanded_telemetry_write_csv_hotfix_status=FAIL")
        print("reason=WRITE_CSV_OPEN_PATTERN_NOT_FOUND")
        return 1
    text = text.replace(needle, MARKER + "\n    " + needle, 1)
    TARGET.write_text(text, encoding="utf-8")
    print("expanded_telemetry_write_csv_hotfix_status=PASS")
    print("applied=True")
    print("runtime_logic_changed=False")
    print("output_directory_creation_added=True")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
