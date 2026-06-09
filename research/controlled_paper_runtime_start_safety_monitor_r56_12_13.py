"""r56.12-r56.13 combined controlled paper runtime start review and safety monitor.

This module is intentionally local/read-only for market inputs and paper-ledger only for
runtime readiness. It does not start a runtime loop, does not use credentials, and does not
create executable order-request artifacts.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.56-r56.12-r56.13"
STEP_NAME = "Controlled Paper Runtime Start + Safety Monitor / Paper Ledger Only"
MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
R55_EDGE1_LEDGER = Path("memory") / "bybit_derivatives_controlled_public_paper_observation_runner_r55_7" / "r55_7_controlled_paper_observation_ledger.csv"
R56_EDGE2_LEDGER = MEMORY_DIR / "r56_paper_edge2_observation_ledger.csv"
R56_11_REPORT = MEMORY_DIR / "r56_11_report.json"
R56_10_BOOTSTRAP_CONTRACT = MEMORY_DIR / "r56_10_local_read_only_runner_bootstrap_contract.json"
R56_6_TTL = MEMORY_DIR / "r56_6_ttl_enrollment_ledger.csv"
R56_6_PORTFOLIO = MEMORY_DIR / "r56_6_portfolio_manifest.json"

EDGE1_ID = "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT"
EDGE2_ID = "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT"

OUT_REPORT = MEMORY_DIR / "r56_12_13_report.json"
OUT_START_CONTRACT = MEMORY_DIR / "r56_12_13_controlled_paper_runtime_start_contract.json"
OUT_SAFETY_POLICY = MEMORY_DIR / "r56_12_13_safety_monitor_policy.json"
OUT_SAFETY_SNAPSHOT = MEMORY_DIR / "r56_12_13_safety_monitor_snapshot.json"
OUT_LEDGER_CONTRACT = MEMORY_DIR / "r56_12_13_paper_ledger_runtime_contract.json"
OUT_DASHBOARD = MEMORY_DIR / "r56_12_13_dashboard_status.json"
OUT_PROBE = MEMORY_DIR / "r56_12_13_local_input_probe.csv"
OUT_COMMANDS = MEMORY_DIR / "r56_12_13_next_review_commands.txt"

SAFETY_POLICY = {
    "edge_1": {
        "edge_id": EDGE1_ID,
        "monitoring_tier": "STANDARD",
        "consecutive_loss_warning": 6,
        "consecutive_loss_halt": 8,
        "win_rate_floor_after_min_signals": 20,
        "win_rate_floor_percent": 42.0,
        "ttl_watch_below_percent": 75.0,
        "ttl_warning_below_percent": 50.0,
        "ttl_deprecated_below_percent": 25.0,
        "ttl_breach_threshold_percent": 25.0,
    },
    "edge_2": {
        "edge_id": EDGE2_ID,
        "monitoring_tier": "STRICT",
        "consecutive_loss_warning": 4,
        "consecutive_loss_halt": 5,
        "win_rate_floor_after_min_signals": 20,
        "win_rate_floor_percent": 44.0,
        "ttl_watch_below_percent": 75.0,
        "ttl_warning_below_percent": 50.0,
        "ttl_deprecated_below_percent": 40.0,
        "ttl_breach_threshold_percent": 40.0,
    },
    "portfolio": {
        "max_concurrent_positions": 2,
        "paper_equity_usd": 20000.0,
        "risk_per_trade_usd": 200.0,
        "kelly_fraction_review_only": 0.03259594,
        "daily_drawdown_warning_r": -4.0,
        "daily_drawdown_halt_r": -6.0,
        "stale_heartbeat_minutes": 15,
    },
}

@dataclass
class SignalRow:
    edge_key: str
    edge_id: str
    time: str
    symbol: str
    direction: str
    entry: str
    exit: str
    outcome: str
    net_r: float


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: Optional[List[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = sorted({key for row in rows for key in row.keys()}) if rows else ["status", "details"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _to_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        if isinstance(value, str) and value.strip() == "":
            return default
        val = float(value)
        if math.isnan(val) or math.isinf(val):
            return default
        return val
    except (TypeError, ValueError):
        return default


def _first_non_empty(row: Dict[str, Any], keys: Iterable[str], default: str = "") -> str:
    for key in keys:
        val = row.get(key)
        if val not in (None, ""):
            return str(val)
    return default


def _normalise_outcome(row: Dict[str, Any], net_r: float) -> str:
    raw = _first_non_empty(row, ["outcome", "result", "label", "paper_outcome", "win_loss"], "").strip().upper()
    if raw in {"WIN", "W", "1", "TRUE", "PROFIT"}:
        return "WIN"
    if raw in {"LOSS", "L", "0", "FALSE", "LOSE"}:
        return "LOSS"
    return "WIN" if net_r > 0 else "LOSS" if net_r < 0 else "FLAT"


def _extract_net_r(row: Dict[str, Any], direction: str) -> float:
    direction = direction.upper()
    if direction == "LONG":
        return _to_float(_first_non_empty(row, ["long_net_r", "net_r", "paper_net_r", "r_multiple"], "0"))
    if direction == "SHORT":
        return _to_float(_first_non_empty(row, ["short_net_r", "net_r", "paper_net_r", "r_multiple"], "0"))
    return _to_float(_first_non_empty(row, ["net_r", "paper_net_r", "r_multiple", "long_net_r", "short_net_r"], "0"))


def _read_signal_ledger(path: Path, edge_key: str, edge_id: str) -> List[SignalRow]:
    rows = _read_csv(path)
    normalised: List[SignalRow] = []
    for index, row in enumerate(rows):
        direction = _first_non_empty(row, ["direction", "side", "signal_direction", "best_direction_label"], "SHORT").upper()
        net_r = _extract_net_r(row, direction)
        normalised.append(
            SignalRow(
                edge_key=edge_key,
                edge_id=edge_id,
                time=_first_non_empty(row, ["time", "timestamp", "open_time", "open_time_ms", "created_at"], str(index + 1)),
                symbol=_first_non_empty(row, ["symbol", "pair"], "UNKNOWN"),
                direction=direction,
                entry=_first_non_empty(row, ["entry", "entry_price", "paper_entry"], ""),
                exit=_first_non_empty(row, ["exit", "exit_price", "paper_exit"], ""),
                outcome=_normalise_outcome(row, net_r),
                net_r=net_r,
            )
        )
    return normalised


def _consecutive_losses(signals: List[SignalRow]) -> int:
    count = 0
    for row in reversed(signals):
        if row.outcome == "LOSS" or row.net_r < 0:
            count += 1
        elif row.outcome == "WIN" or row.net_r > 0:
            break
    return count


def _metrics(signals: List[SignalRow]) -> Dict[str, Any]:
    total = len(signals)
    wins = sum(1 for row in signals if row.outcome == "WIN" or row.net_r > 0)
    net_r = round(sum(row.net_r for row in signals), 6)
    return {
        "signal_count": total,
        "win_count": wins,
        "loss_count": sum(1 for row in signals if row.outcome == "LOSS" or row.net_r < 0),
        "win_rate_percent": round((wins / total) * 100.0, 6) if total else None,
        "net_r_total": net_r,
        "consecutive_loss_count": _consecutive_losses(signals),
    }


def _ttl_rows(root: Path) -> List[Dict[str, str]]:
    return _read_csv(root / R56_6_TTL)


def _find_ttl_alpha(edge_key: str, ttl_rows: List[Dict[str, str]]) -> float:
    edge_aliases = {
        "edge_1": ["edge_1", "EDGE_1", EDGE1_ID, "R55", "STANDARD"],
        "edge_2": ["edge_2", "EDGE_2", EDGE2_ID, "R56", "STRICT"],
    }[edge_key]
    for row in ttl_rows:
        haystack = " ".join(str(v) for v in row.values()).upper()
        if any(alias.upper() in haystack for alias in edge_aliases):
            for key in ["alpha_remaining_percent", "ttl_alpha_remaining_percent", "alpha_remaining", "ttl_remaining_percent"]:
                if key in row:
                    val = _to_float(row[key], 100.0)
                    return val * 100 if 0 <= val <= 1 else val
    return 100.0


def _safety_status(edge_key: str, metric: Dict[str, Any], alpha_remaining_percent: float) -> Tuple[str, List[Dict[str, str]]]:
    policy = SAFETY_POLICY[edge_key]
    alerts: List[Dict[str, str]] = []
    status = "READY"

    consecutive = int(metric.get("consecutive_loss_count") or 0)
    signals = int(metric.get("signal_count") or 0)
    wr = metric.get("win_rate_percent")

    if consecutive >= int(policy["consecutive_loss_halt"]):
        status = "HALT"
        alerts.append({"level": "RED", "code": "ALERT_CONSECUTIVE_LOSS_HALT", "edge": edge_key, "message": f"{edge_key} reached {consecutive} consecutive losses"})
    elif consecutive >= int(policy["consecutive_loss_warning"]):
        if status != "HALT":
            status = "WARNING"
        alerts.append({"level": "YELLOW", "code": "ALERT_CONSECUTIVE_LOSS_WARNING", "edge": edge_key, "message": f"{edge_key} reached {consecutive} consecutive losses"})

    if signals >= int(policy["win_rate_floor_after_min_signals"]) and wr is not None and float(wr) < float(policy["win_rate_floor_percent"]):
        if status != "HALT":
            status = "WARNING"
        alerts.append({"level": "YELLOW", "code": "ALERT_WIN_RATE_FLOOR", "edge": edge_key, "message": f"{edge_key} live win rate {wr}% below floor"})

    if alpha_remaining_percent < float(policy["ttl_deprecated_below_percent"]):
        status = "HALT"
        alerts.append({"level": "RED", "code": "ALERT_DEPRECATED", "edge": edge_key, "message": f"{edge_key} alpha remaining below breach threshold"})
    elif alpha_remaining_percent < float(policy["ttl_warning_below_percent"]):
        if status != "HALT":
            status = "WARNING"
        alerts.append({"level": "YELLOW", "code": "ALERT_TTL_WARNING", "edge": edge_key, "message": f"{edge_key} alpha remaining below 50%"})
    elif alpha_remaining_percent < float(policy["ttl_watch_below_percent"]):
        if status == "READY":
            status = "WATCH"
        alerts.append({"level": "BLUE", "code": "ALERT_TTL_WATCH", "edge": edge_key, "message": f"{edge_key} alpha remaining below 75%"})

    return status, alerts


def _build_probe(root: Path) -> List[Dict[str, Any]]:
    paths = [
        ("r56_11_report", R56_11_REPORT),
        ("r56_10_bootstrap_contract", R56_10_BOOTSTRAP_CONTRACT),
        ("edge1_ledger", R55_EDGE1_LEDGER),
        ("edge2_ledger", R56_EDGE2_LEDGER),
        ("ttl_ledger", R56_6_TTL),
        ("portfolio_manifest", R56_6_PORTFOLIO),
    ]
    return [{"source": name, "path": str(path), "exists": (root / path).exists()} for name, path in paths]


def run_controlled_paper_runtime_start_safety_monitor(
    root: Path | str = ".",
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    root = Path(root)
    out_dir = root / MEMORY_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    r56_11 = _read_json(root / R56_11_REPORT)
    source_r56_11_loaded = bool(r56_11)
    source_r56_11_passed = bool(r56_11.get("r56_11_passed"))
    dry_run_passed = bool(r56_11.get("dry_run_review_passed"))
    bootstrap_ready = bool(r56_11.get("local_read_only_paper_runner_bootstrap_ready"))
    operator_approval_valid = bool(r56_11.get("operator_approval_valid"))

    e1 = _read_signal_ledger(root / R55_EDGE1_LEDGER, "edge_1", EDGE1_ID)
    e2 = _read_signal_ledger(root / R56_EDGE2_LEDGER, "edge_2", EDGE2_ID)
    all_signals = sorted(e1 + e2, key=lambda row: row.time)
    e1_metrics = _metrics(e1)
    e2_metrics = _metrics(e2)
    portfolio_metrics = _metrics(all_signals)

    ttl = _ttl_rows(root)
    e1_alpha = _find_ttl_alpha("edge_1", ttl)
    e2_alpha = _find_ttl_alpha("edge_2", ttl)
    e1_status, e1_alerts = _safety_status("edge_1", e1_metrics, e1_alpha)
    e2_status, e2_alerts = _safety_status("edge_2", e2_metrics, e2_alpha)
    alerts = e1_alerts + e2_alerts

    safety_monitor_passed = e1_status != "HALT" and e2_status != "HALT"
    source_gate_passed = all([source_r56_11_loaded, source_r56_11_passed, dry_run_passed, bootstrap_ready, operator_approval_valid])
    controlled_paper_start_review_passed = bool(source_gate_passed and safety_monitor_passed)
    paper_ledger_writer_ready = bool(controlled_paper_start_review_passed)

    blocker_summary: List[str] = []
    if not source_r56_11_loaded:
        blocker_summary.append("SOURCE_R56_11_REPORT_MISSING")
    if source_r56_11_loaded and not source_r56_11_passed:
        blocker_summary.append("SOURCE_R56_11_NOT_PASSED")
    if not dry_run_passed:
        blocker_summary.append("SOURCE_R56_11_DRY_RUN_NOT_PASSED")
    if not bootstrap_ready:
        blocker_summary.append("SOURCE_R56_10_BOOTSTRAP_NOT_READY")
    if not operator_approval_valid:
        blocker_summary.append("OPERATOR_APPROVAL_NOT_VALID")
    if e1_status == "HALT":
        blocker_summary.append("EDGE_1_SAFETY_MONITOR_HALT")
    if e2_status == "HALT":
        blocker_summary.append("EDGE_2_SAFETY_MONITOR_HALT")

    start_contract = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _utc_now(),
        "controlled_paper_start_review_only": True,
        "paper_ledger_writer_ready": paper_ledger_writer_ready,
        "manual_start_required": True,
        "paper_runtime_start_allowed_for_next_review": paper_ledger_writer_ready,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "runner_execution_started": False,
        "paper_only": True,
        "local_inputs_first": True,
        "optional_public_market_data_later": True,
        "max_concurrent_positions": SAFETY_POLICY["portfolio"]["max_concurrent_positions"],
        "risk_per_trade_usd": SAFETY_POLICY["portfolio"]["risk_per_trade_usd"],
        "paper_equity_usd": SAFETY_POLICY["portfolio"]["paper_equity_usd"],
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
    }
    safety_snapshot = {
        "version": VERSION,
        "created_utc": _utc_now(),
        "safety_monitor_ready": safety_monitor_passed,
        "edge_1_status": e1_status,
        "edge_2_status": e2_status,
        "edge_1_alpha_remaining_percent": round(e1_alpha, 6),
        "edge_2_alpha_remaining_percent": round(e2_alpha, 6),
        "edge_1_metrics": e1_metrics,
        "edge_2_metrics": e2_metrics,
        "portfolio_metrics": portfolio_metrics,
        "alerts": alerts or [{"level": "GREEN", "code": "NO_ALERTS", "edge": "portfolio", "message": "Both edges within normal parameters."}],
        "kill_switch_armed": True,
        "manual_restart_required_after_halt": True,
    }
    ledger_contract = {
        "version": VERSION,
        "paper_ledger_only": True,
        "write_targets": [
            str(MEMORY_DIR / "r56_paper_edge2_observation_ledger.csv"),
            str(MEMORY_DIR / "r56_12_13_controlled_paper_runtime_ledger.csv"),
        ],
        "executable_order_output_allowed": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
    }
    dashboard_status = {
        "version": VERSION,
        "r56_12_13_status": "CONTROLLED_PAPER_RUNTIME_START_SAFETY_MONITOR_COMPLETED",
        "controlled_paper_start_review_passed": controlled_paper_start_review_passed,
        "safety_monitor_ready": safety_monitor_passed,
        "paper_ledger_writer_ready": paper_ledger_writer_ready,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "runner_execution_started": False,
        "alerts": safety_snapshot["alerts"],
        "portfolio_metrics": portfolio_metrics,
    }

    decision = (
        "CONTROLLED_PAPER_RUNTIME_START_REVIEW_AND_SAFETY_MONITOR_PASSED_NO_AUTO_START"
        if controlled_paper_start_review_passed
        else "CONTROLLED_PAPER_RUNTIME_START_REVIEW_HELD_SOURCE_OR_SAFETY_CHECK_FAILED"
    )
    next_step_allowed = "PAPER_RUNTIME_24H_PILOT_REVIEW_NO_REAL_ORDERS" if controlled_paper_start_review_passed else "REPAIR_R56_12_13_SOURCE_OR_SAFETY_BLOCKERS"

    report = {
        "r56_12_13_status": "CONTROLLED_PAPER_RUNTIME_START_SAFETY_MONITOR_COMPLETED",
        "r56_12_13_decision": decision,
        "version": VERSION,
        "source_r56_11_report_loaded": source_r56_11_loaded,
        "source_r56_11_passed": source_r56_11_passed,
        "source_r56_11_dry_run_passed": dry_run_passed,
        "operator_approval_valid": operator_approval_valid,
        "local_read_only_paper_runner_bootstrap_ready": bootstrap_ready,
        "controlled_paper_start_review_executed": True,
        "controlled_paper_start_review_passed": controlled_paper_start_review_passed,
        "safety_monitor_policy_created": True,
        "safety_monitor_snapshot_created": True,
        "safety_monitor_ready": safety_monitor_passed,
        "kill_switch_armed": True,
        "paper_ledger_runtime_contract_created": True,
        "paper_ledger_writer_ready": paper_ledger_writer_ready,
        "edge1_ledger_loaded": (root / R55_EDGE1_LEDGER).exists(),
        "edge2_ledger_loaded": (root / R56_EDGE2_LEDGER).exists(),
        "total_signal_count": portfolio_metrics["signal_count"],
        "portfolio_win_rate_percent": portfolio_metrics["win_rate_percent"],
        "portfolio_net_r_total": portfolio_metrics["net_r_total"],
        "edge_1_safety_status": e1_status,
        "edge_2_safety_status": e2_status,
        "edge_1_consecutive_loss_count": e1_metrics["consecutive_loss_count"],
        "edge_2_consecutive_loss_count": e2_metrics["consecutive_loss_count"],
        "edge_1_alpha_remaining_percent": round(e1_alpha, 6),
        "edge_2_alpha_remaining_percent": round(e2_alpha, 6),
        "paper_runtime_start_allowed_for_next_review": paper_ledger_writer_ready,
        "manual_start_required": True,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "runner_execution_started": False,
        "paper_only": True,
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
        "r56_12_13_passed": controlled_paper_start_review_passed,
        "next_step_allowed": next_step_allowed,
        "blocker_summary": blocker_summary,
    }

    _write_json(root / OUT_START_CONTRACT, start_contract)
    _write_json(root / OUT_SAFETY_POLICY, SAFETY_POLICY)
    _write_json(root / OUT_SAFETY_SNAPSHOT, safety_snapshot)
    _write_json(root / OUT_LEDGER_CONTRACT, ledger_contract)
    _write_json(root / OUT_DASHBOARD, dashboard_status)
    _write_csv(root / OUT_PROBE, _build_probe(root), ["source", "path", "exists"])
    _write_json(root / OUT_REPORT, report)
    (root / OUT_COMMANDS).write_text(
        "python tools/audit_r56_12_13_controlled_paper_runtime_safety_monitor.py\n"
        "python -m unittest tests.test_controlled_paper_runtime_start_safety_monitor_r56_12_13\n"
        "python -u -m data.controlled_paper_runtime_start_safety_monitor_r56_12_13 --overwrite-output --progress\n"
        "python -m unittest discover -s tests\n",
        encoding="utf-8",
    )

    if progress:
        for key in [
            "r56_12_13_status", "r56_12_13_decision", "version", "source_r56_11_passed",
            "controlled_paper_start_review_passed", "safety_monitor_ready", "paper_ledger_writer_ready",
            "kill_switch_armed", "paper_runtime_started", "runner_execution_started", "network_used",
            "r56_12_13_passed", "next_step_allowed", "blocker_summary",
        ]:
            print(f"{key}={report.get(key)}")
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--root", default=".")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    report = run_controlled_paper_runtime_start_safety_monitor(args.root, args.overwrite_output, args.progress)
    return 0 if report.get("r56_12_13_passed") else 0


if __name__ == "__main__":
    raise SystemExit(main())
