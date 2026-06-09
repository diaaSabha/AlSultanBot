from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

TARGET = Path("data/r60_18_hf10_continuous_supervisor.py")
REPORT = Path("memory/institutional_runner_v2/r60_18_hf10c_system_python_kill_switch_report.json")
MARKER = "HF10C_SYSTEM_PYTHON_KILL_SWITCH_APPLIED = True"

KILL_SWITCH = """
# r60.18-HF10c: refuse system Python immediately. Supervisor must run only from project .venv.
EXPECTED_PROJECT_VENV_PYTHON = (ROOT / ".venv" / "Scripts" / "python.exe").resolve()
CURRENT_PYTHON_EXECUTABLE = Path(sys.executable).resolve()
if str(CURRENT_PYTHON_EXECUTABLE).lower() != str(EXPECTED_PROJECT_VENV_PYTHON).lower():
    print(
        "HF10C_REFUSED_SYSTEM_PYTHON: "
        f"current={CURRENT_PYTHON_EXECUTABLE} expected={EXPECTED_PROJECT_VENV_PYTHON}",
        flush=True,
    )
    sys.exit(88)

HF10C_SYSTEM_PYTHON_KILL_SWITCH_APPLIED = True
"""

def utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

def apply_patch() -> dict:
    if not TARGET.exists():
        raise FileNotFoundError(str(TARGET))

    text = TARGET.read_text(encoding="utf-8")
    backup = TARGET.with_suffix(".py.r60_18_hf10c_backup")
    if not backup.exists():
        backup.write_text(text, encoding="utf-8")

    changes = []
    if MARKER not in text:
        anchor = 'LOCK_PATH = MEMORY_DIR / "r60_18_hf10_continuous_supervisor.lock"\n'
        if anchor not in text:
            raise RuntimeError("HF10C anchor not found in supervisor")
        text = text.replace(anchor, anchor + "\n" + KILL_SWITCH + "\n", 1)
        changes.append("added system-python kill switch")

    TARGET.write_text(text, encoding="utf-8")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "patch_name": "r60.18-HF10c System Python Kill Switch",
        "timestamp_utc": utc(),
        "target": str(TARGET),
        "backup": str(backup),
        "changes": changes,
        "decision": "HF10C_PATCH_APPLIED",
        "system_python_refused_exit_code": 88,
        "paper_only": True,
        "real_order_submitted": False,
        "live_trading": False,
    }
    REPORT.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report

def main() -> None:
    report = apply_patch()
    print(f"hf10c_patch_decision={report['decision']}")
    print(f"changes={report['changes']}")
    print(f"system_python_refused_exit_code={report['system_python_refused_exit_code']}")

if __name__ == "__main__":
    main()
