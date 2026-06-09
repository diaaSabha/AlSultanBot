from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

TARGET = Path("data/r60_18_hf10_continuous_supervisor.py")
REPORT = Path("memory/institutional_runner_v2/r60_18_hf10d_child_launch_repair_report.json")
MARKER = "HF10D_CHILD_LAUNCH_REPAIR_APPLIED = True"

PATCH_BLOCK = r'''
# r60.18-HF10d: child launch repair.
# The supervisor must never spawn system Python and must never spawn itself as a child cycle.
HF10D_CHILD_RUNNER_MODULE = "data.virtual_paper_observation_runner_r60_18"

_HF10D_ORIGINAL_SUBPROCESS_RUN = subprocess.run
_HF10D_ORIGINAL_SUBPROCESS_POPEN = subprocess.Popen

def _hf10d_rewrite_child_command(cmd):
    try:
        if not isinstance(cmd, (list, tuple)) or not cmd:
            return cmd
        parts = [str(x) for x in cmd]
        first = parts[0].lower().replace("/", "\\")
        is_python = first.endswith("\\python.exe") or first == "python" or first.endswith("\\python")
        if not is_python:
            return cmd

        # Force project venv Python for every child Python process.
        parts[0] = str(EXPECTED_PROJECT_VENV_PYTHON)

        # Prevent supervisor recursion: child cycle must run the virtual paper runner, not HF10 supervisor.
        for i, value in enumerate(parts):
            if value == "data.r60_18_hf10_continuous_supervisor":
                parts[i] = HF10D_CHILD_RUNNER_MODULE

        return parts
    except Exception:
        return cmd

def _hf10d_subprocess_run(*args, **kwargs):
    if args:
        args = (_hf10d_rewrite_child_command(args[0]),) + args[1:]
    elif "args" in kwargs:
        kwargs["args"] = _hf10d_rewrite_child_command(kwargs["args"])
    return _HF10D_ORIGINAL_SUBPROCESS_RUN(*args, **kwargs)

def _hf10d_subprocess_popen(*args, **kwargs):
    if args:
        args = (_hf10d_rewrite_child_command(args[0]),) + args[1:]
    elif "args" in kwargs:
        kwargs["args"] = _hf10d_rewrite_child_command(kwargs["args"])
    return _HF10D_ORIGINAL_SUBPROCESS_POPEN(*args, **kwargs)

subprocess.run = _hf10d_subprocess_run
subprocess.Popen = _hf10d_subprocess_popen

HF10D_CHILD_LAUNCH_REPAIR_APPLIED = True
'''

def utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

def apply_patch() -> dict:
    if not TARGET.exists():
        raise FileNotFoundError(str(TARGET))

    text = TARGET.read_text(encoding="utf-8")
    backup = TARGET.with_suffix(".py.r60_18_hf10d_backup")
    if not backup.exists():
        backup.write_text(text, encoding="utf-8")

    changes = []
    if MARKER not in text:
        if "HF10C_SYSTEM_PYTHON_KILL_SWITCH_APPLIED = True" in text:
            anchor = "HF10C_SYSTEM_PYTHON_KILL_SWITCH_APPLIED = True\n"
            text = text.replace(anchor, anchor + "\n" + PATCH_BLOCK + "\n", 1)
        else:
            anchor = 'LOCK_PATH = MEMORY_DIR / "r60_18_hf10_continuous_supervisor.lock"\n'
            if anchor not in text:
                raise RuntimeError("HF10d anchor not found")
            text = text.replace(anchor, anchor + "\n" + PATCH_BLOCK + "\n", 1)
        changes.append("added child launch rewrite guard")

    TARGET.write_text(text, encoding="utf-8")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "patch_name": "r60.18-HF10d Child Launch Repair",
        "timestamp_utc": utc(),
        "target": str(TARGET),
        "backup": str(backup),
        "changes": changes,
        "decision": "HF10D_PATCH_APPLIED",
        "forced_child_python": ".venv/Scripts/python.exe",
        "forced_child_module": "data.virtual_paper_observation_runner_r60_18",
        "paper_only": True,
        "real_order_submitted": False,
        "live_trading": False,
    }
    REPORT.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report

def main() -> None:
    report = apply_patch()
    print(f"hf10d_patch_decision={report['decision']}")
    print(f"changes={report['changes']}")
    print(f"forced_child_module={report['forced_child_module']}")

if __name__ == "__main__":
    main()
