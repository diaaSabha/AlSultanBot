from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

VERSION = "0.45.7.60-r60.18-hf10"
STEP_NAME = "r60.18-HF10 Continuous Strict Runner Supervisor / Public Only / No Orders"

ROOT = Path(".")
MEMORY_DIR = ROOT / "memory" / "institutional_runner_v2"
LOG_DIR = ROOT / "memory" / "logs"
STATUS_PATH = MEMORY_DIR / "r60_18_hf10_continuous_supervisor_status.json"
LOCK_PATH = MEMORY_DIR / "r60_18_hf10_continuous_supervisor.lock"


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




def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(dt: datetime) -> str:
    return dt.isoformat()


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        if os.name == "nt":
            result = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            return str(pid) in result.stdout
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def acquire_lock(force: bool = False) -> None:
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    if LOCK_PATH.exists() and not force:
        data = read_json(LOCK_PATH)
        pid = int(data.get("pid") or 0)
        if pid and pid_alive(pid):
            raise RuntimeError(f"HF10 supervisor already running with PID {pid}. Use --force-lock only after verifying it is stale.")
    write_json(
        LOCK_PATH,
        {
            "pid": os.getpid(),
            "created_utc": iso(utc_now()),
            "version": VERSION,
            "step_name": STEP_NAME,
        },
    )


def release_lock() -> None:
    try:
        data = read_json(LOCK_PATH)
        if int(data.get("pid") or 0) == os.getpid():
            LOCK_PATH.unlink(missing_ok=True)
    except Exception:
        pass


def stop_existing_virtual_runners() -> dict[str, Any]:
    """Best-effort Windows cleanup of duplicate virtual runner processes, excluding this process."""
    stopped: list[dict[str, Any]] = []
    errors: list[str] = []
    if os.name != "nt":
        return {"stopped": stopped, "errors": errors, "platform": os.name}

    ps = (
        "Get-CimInstance Win32_Process -Filter \"name='python.exe'\" | "
        "Where-Object { $_.CommandLine -match 'virtual_paper_observation_runner_r60_18' } | "
        "Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True,
            text=True,
            timeout=20,
        )
        raw = result.stdout.strip()
        if not raw:
            return {"stopped": stopped, "errors": errors, "platform": os.name}
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            parsed = [parsed]
        for proc in parsed:
            pid = int(proc.get("ProcessId") or 0)
            cmd = str(proc.get("CommandLine") or "")
            if pid and pid != os.getpid():
                subprocess.run(["powershell", "-NoProfile", "-Command", f"Stop-Process -Id {pid} -Force"], timeout=10)
                stopped.append({"pid": pid, "command_line": cmd})
    except Exception as exc:
        errors.append(repr(exc))
    return {"stopped": stopped, "errors": errors, "platform": os.name}


def build_child_args(args: argparse.Namespace, cycle_run_hours: float) -> list[str]:
    return [
        sys.executable,
        "-u",
        "-m",
        "data.virtual_paper_observation_runner_r60_18",
        "--allow-public-network",
        "--run-hours",
        str(cycle_run_hours),
        "--strict-only",
        "--allocation-usd",
        str(args.allocation_usd),
        "--progress",
    ]


def run_child_cycle(cycle_index: int, args: argparse.Namespace, deadline: datetime) -> dict[str, Any]:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    cycle_started = utc_now()
    remaining_seconds = max(1.0, (deadline - cycle_started).total_seconds())
    cycle_run_hours = min(float(args.cycle_run_hours), remaining_seconds / 3600.0)

    out_path = LOG_DIR / f"r60_18_hf10_cycle_{cycle_index:04d}.out.log"
    err_path = LOG_DIR / f"r60_18_hf10_cycle_{cycle_index:04d}.err.log"

    cmd = build_child_args(args, cycle_run_hours)
    timeout = max(60, int(cycle_run_hours * 3600 + args.child_timeout_buffer_seconds))

    if args.progress:
        print(f"[{iso(cycle_started)}] HF10 starting child cycle={cycle_index} cycle_run_hours={cycle_run_hours:.4f}", flush=True)

    with out_path.open("w", encoding="utf-8", errors="replace") as out_f, err_path.open("w", encoding="utf-8", errors="replace") as err_f:
        proc = subprocess.run(
            cmd,
            stdout=out_f,
            stderr=err_f,
            text=True,
            timeout=timeout,
            cwd=str(ROOT.resolve()),
        )

    cycle_finished = utc_now()
    latest = read_json(MEMORY_DIR / "r60_18_latest_runtime_status.json")
    state = read_json(MEMORY_DIR / "r60_18_runner_state.json")

    result = {
        "cycle_index": cycle_index,
        "started_utc": iso(cycle_started),
        "finished_utc": iso(cycle_finished),
        "return_code": proc.returncode,
        "cycle_run_hours": cycle_run_hours,
        "stdout_log": str(out_path),
        "stderr_log": str(err_path),
        "strict_pipeline_check_count": latest.get("strict_pipeline_check_count", state.get("strict_pipeline_check_count", 0)),
        "strict_pipeline_approval_count": latest.get("strict_pipeline_approval_count", state.get("strict_pipeline_approval_count", 0)),
        "strict_entry_count": latest.get("strict_entry_count", state.get("strict_entry_count", 0)),
        "position_open": latest.get("position_open", state.get("position_open", False)),
        "position_symbol": latest.get("position_symbol", state.get("position_symbol")),
        "last_regime": latest.get("last_regime", state.get("last_regime")),
        "last_rejection_reasons": latest.get("last_rejection_reasons", state.get("last_rejection_reasons", "")),
    }

    if args.progress:
        print(
            f"[{iso(cycle_finished)}] HF10 cycle={cycle_index} rc={proc.returncode} "
            f"checks={result['strict_pipeline_check_count']} approvals={result['strict_pipeline_approval_count']} "
            f"entries={result['strict_entry_count']} open={result['position_open']} symbol={result['position_symbol']}",
            flush=True,
        )

    return result


def run_supervisor(args: argparse.Namespace) -> dict[str, Any]:
    acquire_lock(force=args.force_lock)

    cleanup = {"stopped": [], "errors": [], "platform": os.name}
    if args.stop_existing_runners:
        cleanup = stop_existing_virtual_runners()

    started = utc_now()
    deadline = started + timedelta(hours=float(args.run_hours))
    cycle_results: list[dict[str, Any]] = []

    final: dict[str, Any] = {}
    status_base = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "supervisor_status": "ACTIVE",
        "started_utc": iso(started),
        "deadline_utc": iso(deadline),
        "run_hours": float(args.run_hours),
        "cycle_run_hours": float(args.cycle_run_hours),
        "allocation_usd": float(args.allocation_usd),
        "strict_only": True,
        "paper_only": True,
        "public_data_only": True,
        "api_key_required": False,
        "api_key_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "cleanup": cleanup,
    }

    try:
        cycle_index = 0
        while utc_now() < deadline:
            cycle_index += 1
            result = run_child_cycle(cycle_index, args, deadline)
            cycle_results.append(result)

            latest = read_json(MEMORY_DIR / "r60_18_latest_runtime_status.json")
            final = {
                **status_base,
                "supervisor_status": "ACTIVE",
                "last_update_utc": iso(utc_now()),
                "cycle_count": len(cycle_results),
                "last_cycle": result,
                "latest_runner_status": latest.get("runner_status"),
                "latest_position_open": latest.get("position_open"),
                "latest_position_symbol": latest.get("position_symbol"),
                "latest_strict_pipeline_check_count": latest.get("strict_pipeline_check_count"),
                "latest_strict_pipeline_approval_count": latest.get("strict_pipeline_approval_count"),
                "latest_strict_entry_count": latest.get("strict_entry_count"),
                "cycle_results_tail": cycle_results[-10:],
            }
            write_json(STATUS_PATH, final)

            if result["return_code"] != 0:
                final["supervisor_status"] = "HALTED_CHILD_RETURN_CODE"
                final["halt_reason"] = f"CHILD_RETURN_CODE_{result['return_code']}"
                write_json(STATUS_PATH, final)
                return final

            if args.stop_after_entry and result.get("position_open"):
                final["supervisor_status"] = "STOPPED_AFTER_ENTRY"
                final["halt_reason"] = "POSITION_OPENED"
                write_json(STATUS_PATH, final)
                return final

            remaining = (deadline - utc_now()).total_seconds()
            if remaining <= 0:
                break
            sleep_seconds = min(float(args.sleep_seconds), remaining)
            if args.progress:
                print(f"[{iso(utc_now())}] HF10 sleeping {sleep_seconds:.1f}s before next child cycle", flush=True)
            time.sleep(max(0.0, sleep_seconds))

        final = {
            **status_base,
            "supervisor_status": "COMPLETED",
            "finished_utc": iso(utc_now()),
            "cycle_count": len(cycle_results),
            "cycle_results_tail": cycle_results[-10:],
        }
        write_json(STATUS_PATH, final)
        return final
    finally:
        release_lock()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--run-hours", type=float, default=24.0)
    parser.add_argument("--cycle-run-hours", type=float, default=0.04)
    parser.add_argument("--sleep-seconds", type=float, default=30.0)
    parser.add_argument("--allocation-usd", type=float, default=29.4)
    parser.add_argument("--child-timeout-buffer-seconds", type=float, default=180.0)
    parser.add_argument("--stop-existing-runners", action="store_true")
    parser.add_argument("--stop-after-entry", action="store_true")
    parser.add_argument("--force-lock", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    report = run_supervisor(args)
    print(f"r60_18_hf10_supervisor_status={report.get('supervisor_status')}")
    print(f"cycle_count={report.get('cycle_count')}")
    print(f"status_path={STATUS_PATH}")


if __name__ == "__main__":
    main()
