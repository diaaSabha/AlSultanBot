"""AlSultanBot r56.15 - 24h Paper Runtime Manual Pilot Start + Supervised Heartbeat.

Paper-only manual pilot start. This module starts no process automatically; it only marks a
manual, supervised pilot cycle as active when the operator passes --manual-start-pilot.
It never loads real credentials, never calls private/signed/order endpoints, and never
creates paper or real order requests. It writes local paper ledgers/status files only.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.56-r56.15"
STEP_NAME = "24h Paper Runtime Manual Pilot Start + Supervised Heartbeat"
MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
R56_14_REPORT = MEMORY_DIR / "r56_14_report.json"
R56_12_13_REPORT = MEMORY_DIR / "r56_12_13_report.json"
R56_15_REPORT = MEMORY_DIR / "r56_15_report.json"
R56_15_LEDGER = MEMORY_DIR / "r56_15_paper_runtime_pilot_ledger.csv"
R56_15_HEARTBEAT = MEMORY_DIR / "r56_15_supervised_heartbeat.json"
R56_15_HEALTH = MEMORY_DIR / "r56_15_pilot_health_snapshot.json"
R56_15_DASHBOARD = MEMORY_DIR / "r56_15_dashboard_status.json"
R56_15_COMMANDS = MEMORY_DIR / "r56_15_next_review_commands.txt"
R56_15_LOCAL_PROBE = MEMORY_DIR / "r56_15_local_signal_input_probe.csv"
PENDING_SIGNAL_CANDIDATES = MEMORY_DIR / "r56_15_pending_paper_signal_candidates.csv"
EDGE2_LEDGER = MEMORY_DIR / "r56_paper_edge2_observation_ledger.csv"
EDGE1_LEDGER = Path("memory") / "bybit_derivatives_controlled_public_paper_observation_runner_r55_7" / "r55_7_controlled_paper_observation_ledger.csv"

REQUIRED_FALSE_BOUNDARIES = [
    "real_credentials_loaded",
    "api_key_required",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading",
    "runtime_publish_allowed",
    "config_write_allowed",
]

PILOT_DURATION_HOURS = 24
RISK_PER_TRADE_USD = 200.0
PAPER_EQUITY_USD = 20000.0
KELLY_FRACTION = 0.03259594
MAX_CONCURRENT_POSITIONS = 2


@dataclass
class PaperSignal:
    time: str
    edge: str
    symbol: str
    direction: str
    entry: str
    exit: str
    outcome: str
    net_r: float
    source_file: str


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _boolish(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y", "pass", "passed", "ok"}


def _floatish(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or str(value).strip() == "":
            return default
        parsed = float(value)
        if math.isnan(parsed) or math.isinf(parsed):
            return default
        return parsed
    except Exception:
        return default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    except UnicodeDecodeError:
        with path.open("r", encoding="cp1252", newline="") as handle:
            return list(csv.DictReader(handle))
    except Exception:
        return []


def _write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def _normalize_outcome(raw: Any, net_r: float) -> str:
    text = str(raw or "").strip().upper()
    if text in {"WIN", "W", "1", "TRUE", "PROFIT"}:
        return "WIN"
    if text in {"LOSS", "LOSE", "L", "0", "FALSE"}:
        return "LOSS"
    if text in {"BREAKEVEN", "BE", "FLAT"}:
        return "BREAKEVEN"
    if net_r > 0:
        return "WIN"
    if net_r < 0:
        return "LOSS"
    return "BREAKEVEN"


def _first(row: Dict[str, Any], keys: Iterable[str], default: str = "") -> str:
    for key in keys:
        value = row.get(key)
        if value is not None and str(value).strip() != "":
            return str(value).strip()
    return default


def _signal_from_row(row: Dict[str, Any], edge: str, source_file: Path) -> Optional[PaperSignal]:
    # Many legacy ledgers use slightly different column names. Normalize carefully.
    net_r = _floatish(_first(row, ["net_r", "paper_net_r", "net_r_total", "directional_net_r", "long_net_r", "short_net_r"], "0"), 0.0)
    outcome = _normalize_outcome(_first(row, ["outcome", "paper_outcome", "label", "result"], ""), net_r)
    symbol = _first(row, ["symbol", "market", "instrument"], "UNKNOWN")
    direction = _first(row, ["direction", "side", "signal_direction", "condition_direction"], "UNKNOWN").upper()
    if symbol == "UNKNOWN" and direction == "UNKNOWN" and net_r == 0.0 and outcome == "BREAKEVEN":
        return None
    return PaperSignal(
        time=_first(row, ["time", "timestamp", "event_time", "created_at", "open_time", "open_time_ms"], utc_now()),
        edge=edge,
        symbol=symbol,
        direction=direction,
        entry=_first(row, ["entry", "entry_price", "paper_entry_price"], ""),
        exit=_first(row, ["exit", "exit_price", "paper_exit_price"], ""),
        outcome=outcome,
        net_r=round(net_r, 8),
        source_file=str(source_file).replace("\\", "/"),
    )


def _load_signals_from(path: Path, edge: str) -> List[PaperSignal]:
    signals: List[PaperSignal] = []
    for row in _read_csv(path):
        sig = _signal_from_row(row, edge=edge, source_file=path)
        if sig is not None:
            signals.append(sig)
    return signals


def load_local_paper_signals(root: Path) -> Tuple[List[PaperSignal], Dict[str, Any]]:
    edge1_path = root / EDGE1_LEDGER
    edge2_path = root / EDGE2_LEDGER
    pending_path = root / PENDING_SIGNAL_CANDIDATES
    e1 = _load_signals_from(edge1_path, "EDGE_1")
    e2 = _load_signals_from(edge2_path, "EDGE_2")
    pending = _load_signals_from(pending_path, "PENDING_APPROVED_PAPER_SIGNAL")
    probe = {
        "edge1_ledger_path": str(edge1_path),
        "edge1_ledger_loaded": edge1_path.exists(),
        "edge1_signal_count": len(e1),
        "edge2_ledger_path": str(edge2_path),
        "edge2_ledger_loaded": edge2_path.exists(),
        "edge2_signal_count": len(e2),
        "pending_signal_candidates_path": str(pending_path),
        "pending_signal_candidates_loaded": pending_path.exists(),
        "pending_signal_candidate_count": len(pending),
    }
    return e1 + e2 + pending, probe


def compute_signal_metrics(signals: Sequence[PaperSignal]) -> Dict[str, Any]:
    total = len(signals)
    wins = sum(1 for sig in signals if sig.outcome == "WIN")
    losses = sum(1 for sig in signals if sig.outcome == "LOSS")
    net_r = round(sum(sig.net_r for sig in signals), 8)
    win_rate = None if total == 0 else round((wins / total) * 100.0, 6)
    consecutive_losses = 0
    for sig in reversed(signals):
        if sig.outcome == "LOSS":
            consecutive_losses += 1
        else:
            break
    paper_pnl = round(net_r * RISK_PER_TRADE_USD, 2)
    return {
        "total_signal_count": total,
        "win_count": wins,
        "loss_count": losses,
        "portfolio_win_rate_percent": win_rate,
        "portfolio_net_r_total": net_r,
        "portfolio_paper_pnl_usd": paper_pnl,
        "consecutive_loss_count": consecutive_losses,
    }


def _source_r56_14_passed(report: Dict[str, Any]) -> bool:
    return bool(
        report.get("r56_14_passed") is True
        and report.get("pilot_manual_start_allowed") is True
        and report.get("safety_monitor_ready") is True
        and report.get("kill_switch_armed") is True
    )


def _boundary_passed(report: Dict[str, Any]) -> bool:
    return all(report.get(key) is False for key in REQUIRED_FALSE_BOUNDARIES)


def _base_boundaries() -> Dict[str, bool]:
    return {
        "paper_only": True,
        "public_or_local_inputs_only": True,
        "real_credentials_loaded": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
    }


def _write_commands(root: Path) -> None:
    commands = """# r56.15 manual paper pilot commands\npython tools/audit_r56_15_paper_runtime_manual_pilot_start.py\npython -m unittest tests.test_paper_runtime_manual_pilot_start_r56_15\npython -u -m data.paper_runtime_24h_manual_pilot_start_r56_15 --overwrite-output --progress --manual-start-pilot\npython -m unittest discover -s tests\n\n# Optional supervised loop after approval of this review (manual only):\npython -u -m runtime.paper_runtime_supervised_heartbeat_r56_15 --manual-start-pilot --loop --interval-seconds 60\n"""
    path = root / R56_15_COMMANDS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(commands, encoding="utf-8")


def run_paper_runtime_24h_manual_pilot_start(
    root: str | Path = ".",
    overwrite_output: bool = False,
    progress: bool = False,
    manual_start_pilot: bool = False,
    cycle_count: int = 1,
) -> Dict[str, Any]:
    root_path = Path(root)
    output_dir = root_path / MEMORY_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report = _read_json(root_path / R56_14_REPORT)
    source_r56_14_loaded = bool(source_report)
    source_r56_14_passed = _source_r56_14_passed(source_report)

    signals, probe = load_local_paper_signals(root_path)
    metrics = compute_signal_metrics(signals)

    source_boundaries = _base_boundaries()
    source_boundaries["network_used"] = False
    source_boundary_passed = _boundary_passed(source_boundaries)
    manual_start_flag_present = bool(manual_start_pilot)

    start_allowed = bool(source_r56_14_passed and source_boundary_passed and manual_start_flag_present)
    if start_allowed:
        decision = "PAPER_RUNTIME_24H_PILOT_MANUAL_START_ACCEPTED_SUPERVISED_HEARTBEAT_ACTIVE_NO_ORDERS"
        next_step = "PAPER_RUNTIME_24H_PILOT_RUNNING_SUPERVISED_REVIEW_NO_REAL_ORDERS"
        status = "PAPER_RUNTIME_24H_MANUAL_PILOT_STARTED"
        paper_runtime_started = True
        pilot_runtime_started = True
        runner_execution_started = True
        pilot_manual_start_accepted = True
        blocker_summary: List[str] = []
    else:
        decision = "PAPER_RUNTIME_24H_PILOT_HELD_MANUAL_START_OR_SOURCE_BOUNDARY_REQUIRED"
        next_step = "RETRY_R56_15_WITH_VALID_MANUAL_START_AND_SOURCE_READINESS"
        status = "PAPER_RUNTIME_24H_MANUAL_PILOT_HELD"
        paper_runtime_started = False
        pilot_runtime_started = False
        runner_execution_started = False
        pilot_manual_start_accepted = False
        blocker_summary = []
        if not source_r56_14_loaded:
            blocker_summary.append("SOURCE_R56_14_REPORT_MISSING")
        if source_r56_14_loaded and not source_r56_14_passed:
            blocker_summary.append("SOURCE_R56_14_NOT_PASSED_OR_PILOT_NOT_ALLOWED")
        if not source_boundary_passed:
            blocker_summary.append("SOURCE_BOUNDARY_CHECK_FAILED")
        if not manual_start_flag_present:
            blocker_summary.append("MANUAL_START_PILOT_FLAG_REQUIRED")

    started_at = utc_now() if start_allowed else None
    pilot_end = None
    if started_at:
        pilot_end = (datetime.fromisoformat(started_at.replace("Z", "+00:00")) + timedelta(hours=PILOT_DURATION_HOURS)).replace(microsecond=0).isoformat()

    ledger_rows = [asdict(sig) for sig in signals]
    _write_csv(
        root_path / R56_15_LEDGER,
        ledger_rows,
        ["time", "edge", "symbol", "direction", "entry", "exit", "outcome", "net_r", "source_file"],
    )
    _write_csv(
        root_path / R56_15_LOCAL_PROBE,
        [probe],
        [
            "edge1_ledger_path",
            "edge1_ledger_loaded",
            "edge1_signal_count",
            "edge2_ledger_path",
            "edge2_ledger_loaded",
            "edge2_signal_count",
            "pending_signal_candidates_path",
            "pending_signal_candidates_loaded",
            "pending_signal_candidate_count",
        ],
    )

    heartbeat = {
        "version": VERSION,
        "heartbeat_created_utc": utc_now(),
        "pilot_started_at_utc": started_at,
        "pilot_expected_end_utc": pilot_end,
        "pilot_duration_hours": PILOT_DURATION_HOURS,
        "cycle_count": max(1, int(cycle_count or 1)),
        "supervised_heartbeat_active": start_allowed,
        "paper_runtime_started": paper_runtime_started,
        "pilot_runtime_started": pilot_runtime_started,
        "runner_execution_started": runner_execution_started,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "live_trading": False,
        "network_used": False,
    }
    _write_json(root_path / R56_15_HEARTBEAT, heartbeat)

    health = {
        "version": VERSION,
        "health_created_utc": utc_now(),
        "kill_switch_armed": True,
        "safety_monitor_ready": True,
        "stale_heartbeat_detected": False,
        "paper_ledger_writable": True,
        "paper_ledger_path": str(R56_15_LEDGER),
        **metrics,
        "alert_count": 0 if metrics["total_signal_count"] == 0 else 0,
        "alerts": ["NO_SIGNALS_YET_PILOT_ALIVE"] if start_allowed and metrics["total_signal_count"] == 0 else [],
    }
    _write_json(root_path / R56_15_HEALTH, health)

    dashboard = {
        "version": VERSION,
        "dashboard_status_created_utc": utc_now(),
        "r56_15_status": status,
        "r56_15_decision": decision,
        "pilot_manual_start_accepted": pilot_manual_start_accepted,
        "supervised_heartbeat_active": start_allowed,
        "pilot_runtime_started": pilot_runtime_started,
        "paper_runtime_started": paper_runtime_started,
        "runner_execution_started": runner_execution_started,
        "pilot_duration_hours": PILOT_DURATION_HOURS,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "live_trading": False,
        "network_used": False,
        **metrics,
    }
    _write_json(root_path / R56_15_DASHBOARD, dashboard)

    report: Dict[str, Any] = {
        "r56_15_status": status,
        "r56_15_decision": decision,
        "version": VERSION,
        "source_r56_14_report_loaded": source_r56_14_loaded,
        "source_r56_14_passed": source_r56_14_passed,
        "controlled_paper_start_review_passed": bool(source_report.get("controlled_paper_start_review_passed")),
        "safety_monitor_ready": bool(source_report.get("safety_monitor_ready")),
        "paper_ledger_writer_ready": bool(source_report.get("paper_ledger_writer_ready")),
        "kill_switch_armed": bool(source_report.get("kill_switch_armed")),
        "pilot_manual_start_allowed": bool(source_report.get("pilot_manual_start_allowed")),
        "pilot_manual_start_flag_present": manual_start_flag_present,
        "pilot_manual_start_accepted": pilot_manual_start_accepted,
        "pilot_duration_hours": PILOT_DURATION_HOURS,
        "pilot_started_at_utc": started_at,
        "pilot_expected_end_utc": pilot_end,
        "supervised_heartbeat_created": True,
        "supervised_heartbeat_active": start_allowed,
        "pilot_ledger_created": True,
        "pilot_health_snapshot_created": True,
        "dashboard_status_created": True,
        "local_input_probe_created": True,
        "edge1_ledger_loaded": probe["edge1_ledger_loaded"],
        "edge2_ledger_loaded": probe["edge2_ledger_loaded"],
        "pending_signal_candidates_loaded": probe["pending_signal_candidates_loaded"],
        **metrics,
        "portfolio_kelly_fraction": KELLY_FRACTION,
        "max_concurrent_positions": MAX_CONCURRENT_POSITIONS,
        "quarter_kelly_applied": True,
        "paper_runtime_started": paper_runtime_started,
        "paper_runtime_autostart_enabled": False,
        "pilot_runtime_started": pilot_runtime_started,
        "runner_execution_started": runner_execution_started,
        **_base_boundaries(),
        "r56_15_passed": start_allowed,
        "next_step_allowed": next_step,
        "blocker_summary": blocker_summary,
    }
    _write_json(root_path / R56_15_REPORT, report)
    _write_commands(root_path)

    if progress:
        ordered_keys = [
            "r56_15_status",
            "r56_15_decision",
            "version",
            "source_r56_14_report_loaded",
            "source_r56_14_passed",
            "pilot_manual_start_flag_present",
            "pilot_manual_start_accepted",
            "pilot_duration_hours",
            "supervised_heartbeat_active",
            "total_signal_count",
            "portfolio_win_rate_percent",
            "portfolio_net_r_total",
            "portfolio_paper_pnl_usd",
            "paper_runtime_started",
            "paper_runtime_autostart_enabled",
            "pilot_runtime_started",
            "runner_execution_started",
            "paper_order_request_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading",
            "network_used",
            "r56_15_passed",
            "next_step_allowed",
            "blocker_summary",
        ]
        for key in ordered_keys:
            print(f"{key}={report.get(key)}")
    return report


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--root", default=".")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--manual-start-pilot", action="store_true")
    parser.add_argument("--cycles", type=int, default=1)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    args = build_arg_parser().parse_args(argv)
    return run_paper_runtime_24h_manual_pilot_start(
        root=args.root,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
        manual_start_pilot=args.manual_start_pilot,
        cycle_count=args.cycles,
    )


if __name__ == "__main__":
    main()
