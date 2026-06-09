"""AlSultanBot r56.11 — Local Read-Only Paper Runner Dry-Run Review.

This step performs a deterministic one-shot dry-run review of the local read-only
paper runner boundary prepared by r56.10. It probes local input files, normalizes
available paper observation ledgers, writes read-only dashboard/status artifacts,
and never starts a runtime loop, never loads credentials, never calls private
endpoints, and never creates paper or real execution requests.
"""
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

VERSION = "0.45.7.56-r56.11"
STEP_NAME = "Local Read-Only Paper Runner Dry-Run Review"
DEFAULT_MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
DEFAULT_EDGE1_LEDGER = (
    Path("memory")
    / "bybit_derivatives_controlled_public_paper_observation_runner_r55_7"
    / "r55_7_controlled_paper_observation_ledger.csv"
)
DEFAULT_EDGE2_LEDGER = DEFAULT_MEMORY_DIR / "r56_paper_edge2_observation_ledger.csv"

R56_6_PORTFOLIO_MANIFEST = "r56_6_portfolio_manifest.json"
R56_6_TTL_LEDGER = "r56_6_ttl_enrollment_ledger.csv"
R56_10_REPORT = "r56_10_report.json"
R56_10_BOOTSTRAP_CONTRACT = "r56_10_local_read_only_runner_bootstrap_contract.json"
R56_10_BOOTSTRAP_MANIFEST = "r56_10_runner_bootstrap_manifest.json"
R56_10_DASHBOARD_STATUS = "r56_10_dashboard_status.json"

R56_11_REPORT = "r56_11_report.json"
R56_11_DASHBOARD_STATUS = "r56_11_dashboard_status.json"
R56_11_DRY_RUN_LEDGER = "r56_11_local_read_only_paper_runner_dry_run_ledger.csv"
R56_11_HEALTH_SNAPSHOT = "r56_11_runner_health_snapshot.json"
R56_11_INPUT_PROBE = "r56_11_local_input_probe.csv"
R56_11_HEARTBEAT = "r56_11_dry_run_heartbeat.json"
R56_11_NEXT_COMMANDS = "r56_11_next_review_commands.txt"

EDGE1_ID = "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT"
EDGE2_ID = "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT"


@dataclass(frozen=True)
class ReviewCheck:
    check_name: str
    passed: bool
    evidence: str


@dataclass(frozen=True)
class NormalizedSignal:
    signal_index: int
    time: str
    edge: str
    symbol: str
    direction: str
    entry: str
    exit: str
    outcome: str
    net_r: float
    source_file: str


@dataclass(frozen=True)
class EdgeMetrics:
    edge: str
    signal_count: int
    win_count: int
    loss_count: int
    win_rate_percent: Optional[float]
    net_r_total: float
    consecutive_loss_count: int


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _write_json(path: Path, payload: Mapping[str, Any], *, overwrite: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {path}")
    with path.open("w", encoding="utf-8") as handle:
        json.dump(dict(payload), handle, indent=2, sort_keys=True)


def _write_text(path: Path, text: str, *, overwrite: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {path}")
    path.write_text(text, encoding="utf-8")


def _write_csv(path: Path, rows: Iterable[Mapping[str, Any]], *, overwrite: bool, default_headers: Optional[Sequence[str]] = None) -> None:
    rows = [dict(row) for row in rows]
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {path}")
    headers = list(rows[0].keys()) if rows else list(default_headers or ["key", "value"])
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return [dict(row) for row in csv.DictReader(handle)]
    except (OSError, UnicodeDecodeError, csv.Error):
        return []


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "passed", "pass"}
    return bool(value)


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _first(row: Mapping[str, Any], names: Sequence[str], default: str = "") -> str:
    for name in names:
        value = row.get(name)
        if value not in (None, ""):
            return str(value)
    return default


def _edge_count_from_manifest(manifest: Mapping[str, Any], r56_10_report: Mapping[str, Any]) -> int:
    for source in (manifest, r56_10_report):
        for key in ("edge_count", "source_edge_count", "portfolio_edge_count"):
            value = _as_int(source.get(key), -1)
            if value >= 0:
                return value
    edges = manifest.get("edges") or manifest.get("portfolio_edges") or []
    if isinstance(edges, list):
        return len(edges)
    return 0


def _normalize_outcome(row: Mapping[str, Any], net_r: float) -> str:
    raw = _first(row, ["outcome", "result", "win_loss", "label", "paper_outcome", "signal_outcome"], "")
    value = raw.strip().upper()
    if value in {"WIN", "W", "1", "TRUE", "PROFIT", "TP"}:
        return "WIN"
    if value in {"LOSS", "L", "0", "FALSE", "STOP", "SL"}:
        return "LOSS"
    if net_r > 0:
        return "WIN"
    if net_r < 0:
        return "LOSS"
    return "FLAT"


def _net_r_for_row(row: Mapping[str, Any]) -> float:
    direction = _first(row, ["direction", "side", "signal_direction", "trade_direction"], "").upper()
    for key in ("net_r", "paper_net_r", "realized_net_r", "pnl_r", "best_net_r"):
        if row.get(key) not in (None, ""):
            return _as_float(row.get(key), 0.0)
    if direction == "LONG" and row.get("long_net_r") not in (None, ""):
        return _as_float(row.get("long_net_r"), 0.0)
    if direction == "SHORT" and row.get("short_net_r") not in (None, ""):
        return _as_float(row.get("short_net_r"), 0.0)
    return 0.0


def _normalize_signals(rows: Sequence[Mapping[str, Any]], *, edge_name: str, source_file: Path, start_index: int = 1) -> List[NormalizedSignal]:
    out: List[NormalizedSignal] = []
    for offset, row in enumerate(rows):
        net_r = _net_r_for_row(row)
        direction = _first(row, ["direction", "side", "signal_direction", "trade_direction"], "UNKNOWN").upper()
        out.append(
            NormalizedSignal(
                signal_index=start_index + offset,
                time=_first(row, ["time", "timestamp", "created_utc", "open_time", "open_time_ms", "signal_time"], ""),
                edge=edge_name,
                symbol=_first(row, ["symbol", "ticker", "market"], "UNKNOWN"),
                direction=direction,
                entry=_first(row, ["entry", "entry_price", "paper_entry_price", "open", "close"], ""),
                exit=_first(row, ["exit", "exit_price", "paper_exit_price", "close"], ""),
                outcome=_normalize_outcome(row, net_r),
                net_r=round(net_r, 8),
                source_file=str(source_file),
            )
        )
    return out


def _compute_edge_metrics(edge: str, signals: Sequence[NormalizedSignal]) -> EdgeMetrics:
    wins = sum(1 for signal in signals if signal.outcome == "WIN" or signal.net_r > 0)
    losses = sum(1 for signal in signals if signal.outcome == "LOSS" or signal.net_r < 0)
    signal_count = len(signals)
    win_rate = round((wins / signal_count) * 100.0, 6) if signal_count else None
    consecutive = 0
    for signal in reversed(signals):
        if signal.outcome == "LOSS" or signal.net_r < 0:
            consecutive += 1
        else:
            break
    return EdgeMetrics(
        edge=edge,
        signal_count=signal_count,
        win_count=wins,
        loss_count=losses,
        win_rate_percent=win_rate,
        net_r_total=round(sum(signal.net_r for signal in signals), 8),
        consecutive_loss_count=consecutive,
    )


def _blocker(name: str, blockers: List[str]) -> None:
    if name not in blockers:
        blockers.append(name)


def _build_checks(
    *,
    manifest: Mapping[str, Any],
    r56_10_report: Mapping[str, Any],
    bootstrap_contract: Mapping[str, Any],
    bootstrap_manifest: Mapping[str, Any],
    r56_10_dashboard_status: Mapping[str, Any],
) -> List[ReviewCheck]:
    edge_count = _edge_count_from_manifest(manifest, r56_10_report)
    return [
        ReviewCheck("SOURCE_R56_10_REPORT_LOADED", bool(r56_10_report), R56_10_REPORT),
        ReviewCheck("SOURCE_R56_10_PASSED", _as_bool(r56_10_report.get("r56_10_passed")), str(r56_10_report.get("r56_10_passed"))),
        ReviewCheck("SOURCE_R56_10_BOOTSTRAP_CONTRACT_LOADED", bool(bootstrap_contract), R56_10_BOOTSTRAP_CONTRACT),
        ReviewCheck("SOURCE_R56_10_BOOTSTRAP_MANIFEST_LOADED", bool(bootstrap_manifest), R56_10_BOOTSTRAP_MANIFEST),
        ReviewCheck("SOURCE_R56_10_DASHBOARD_STATUS_LOADED", bool(r56_10_dashboard_status), R56_10_DASHBOARD_STATUS),
        ReviewCheck("OPERATOR_APPROVAL_VALID", _as_bool(r56_10_report.get("operator_approval_valid")) or _as_bool(bootstrap_manifest.get("operator_approval_valid")), "operator approval inherited from r56.10"),
        ReviewCheck("MANUAL_START_ALLOWED", _as_bool(r56_10_report.get("paper_runtime_manual_start_allowed")) or _as_bool(bootstrap_contract.get("manual_start_required")), "manual start gate inherited from r56.10"),
        ReviewCheck("R56_10_BOOTSTRAP_READY", _as_bool(r56_10_report.get("local_read_only_paper_runner_bootstrap_ready")) or _as_bool(bootstrap_manifest.get("local_read_only_paper_runner_bootstrap_ready")), "bootstrap ready flag"),
        ReviewCheck("SOURCE_EDGE_COUNT_AT_LEAST_TWO", edge_count >= 2, f"source_edge_count={edge_count}"),
        ReviewCheck("NO_R56_10_AUTO_START", not _as_bool(r56_10_report.get("paper_runtime_autostart_enabled")), "paper_runtime_autostart_enabled must be False"),
        ReviewCheck("NO_R56_10_RUNTIME_STARTED", not _as_bool(r56_10_report.get("paper_runtime_started")), "paper_runtime_started must be False"),
        ReviewCheck("NO_R56_10_RUNNER_EXECUTION_STARTED", not _as_bool(r56_10_report.get("runner_execution_started")), "runner_execution_started must be False"),
        ReviewCheck("PAPER_ONLY_BOUNDARY", _as_bool(r56_10_report.get("paper_only", True)), "paper_only must remain True"),
        ReviewCheck("LOCAL_INPUT_MODE", _as_bool(bootstrap_contract.get("local_input_allowed", True)), "local input mode"),
        ReviewCheck("PUBLIC_INPUT_OPTIONAL_LATER", _as_bool(bootstrap_contract.get("public_input_allowed", True)), "public input optional later, not executed here"),
        ReviewCheck("NO_PUBLIC_NETWORK_EXECUTED", not _as_bool(bootstrap_contract.get("public_network_requests_executed")) and not _as_bool(r56_10_report.get("network_used")), "no network in r56.11 dry-run"),
        ReviewCheck("NO_REAL_CREDENTIALS", not _as_bool(r56_10_report.get("real_credentials_loaded")), "real credentials not loaded"),
        ReviewCheck("NO_API_KEY_REQUIRED", not _as_bool(r56_10_report.get("api_key_required")), "api keys not required"),
        ReviewCheck("NO_PRIVATE_ENDPOINTS", not _as_bool(r56_10_report.get("private_endpoint_used")), "private endpoints not used"),
        ReviewCheck("NO_SIGNED_REQUESTS", not _as_bool(r56_10_report.get("signed_request_used")), "signed requests not used"),
        ReviewCheck("NO_ORDER_ENDPOINT", not _as_bool(r56_10_report.get("order_endpoint_used")), "order endpoint not used"),
        ReviewCheck("NO_PAPER_EXECUTION_REQUEST", not _as_bool(r56_10_report.get("paper_order_request_created")), "no paper execution request"),
        ReviewCheck("NO_REAL_EXECUTION_REQUEST", not _as_bool(r56_10_report.get("real_order_request_created")), "no real execution request"),
        ReviewCheck("NO_REAL_EXECUTION_SUBMITTED", not _as_bool(r56_10_report.get("real_order_submitted")), "no real execution submitted"),
        ReviewCheck("NO_LIVE_TRADING", not _as_bool(r56_10_report.get("live_trading")), "live trading remains False"),
    ]


def _input_probe_rows(*, input_dir: Path, edge1_ledger: Path, edge2_ledger: Path, ttl_path: Path) -> List[Dict[str, Any]]:
    probes = [
        ("r56_10_report", input_dir / R56_10_REPORT),
        ("r56_10_bootstrap_contract", input_dir / R56_10_BOOTSTRAP_CONTRACT),
        ("r56_10_bootstrap_manifest", input_dir / R56_10_BOOTSTRAP_MANIFEST),
        ("r56_10_dashboard_status", input_dir / R56_10_DASHBOARD_STATUS),
        ("r56_6_portfolio_manifest", input_dir / R56_6_PORTFOLIO_MANIFEST),
        ("r56_6_ttl_ledger", ttl_path),
        ("edge1_observation_ledger", edge1_ledger),
        ("edge2_observation_ledger", edge2_ledger),
    ]
    return [
        {
            "source_name": name,
            "path": str(path),
            "exists": path.exists(),
            "size_bytes": path.stat().st_size if path.exists() else 0,
            "read_mode": "LOCAL_READ_ONLY",
            "required_for_pass": name.startswith("r56_10"),
        }
        for name, path in probes
    ]


def run_local_read_only_paper_runner_dry_run_review(
    *,
    input_dir: Path | str = DEFAULT_MEMORY_DIR,
    output_dir: Optional[Path | str] = None,
    edge1_ledger: Path | str = DEFAULT_EDGE1_LEDGER,
    edge2_ledger: Path | str = DEFAULT_EDGE2_LEDGER,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    input_dir = Path(input_dir)
    output_dir = Path(output_dir) if output_dir is not None else input_dir
    edge1_ledger = Path(edge1_ledger)
    edge2_ledger = Path(edge2_ledger)
    output_dir.mkdir(parents=True, exist_ok=True)

    manifest = _read_json(input_dir / R56_6_PORTFOLIO_MANIFEST)
    r56_10_report = _read_json(input_dir / R56_10_REPORT)
    bootstrap_contract = _read_json(input_dir / R56_10_BOOTSTRAP_CONTRACT)
    bootstrap_manifest = _read_json(input_dir / R56_10_BOOTSTRAP_MANIFEST)
    r56_10_dashboard_status = _read_json(input_dir / R56_10_DASHBOARD_STATUS)
    ttl_path = input_dir / R56_6_TTL_LEDGER
    ttl_rows = _read_csv(ttl_path)

    checks = _build_checks(
        manifest=manifest,
        r56_10_report=r56_10_report,
        bootstrap_contract=bootstrap_contract,
        bootstrap_manifest=bootstrap_manifest,
        r56_10_dashboard_status=r56_10_dashboard_status,
    )
    blockers: List[str] = []
    for check in checks:
        if not check.passed:
            _blocker(check.check_name, blockers)

    edge1_rows = _read_csv(edge1_ledger)
    edge1_signals = _normalize_signals(edge1_rows, edge_name="EDGE_1", source_file=edge1_ledger, start_index=1)
    edge2_rows = _read_csv(edge2_ledger)
    edge2_signals = _normalize_signals(edge2_rows, edge_name="EDGE_2", source_file=edge2_ledger, start_index=len(edge1_signals) + 1)
    all_signals = sorted(edge1_signals + edge2_signals, key=lambda item: (item.time, item.signal_index))

    edge1_metrics = _compute_edge_metrics("EDGE_1", edge1_signals)
    edge2_metrics = _compute_edge_metrics("EDGE_2", edge2_signals)
    total_signals = len(all_signals)
    total_wins = edge1_metrics.win_count + edge2_metrics.win_count
    portfolio_win_rate_percent = round((total_wins / total_signals) * 100.0, 6) if total_signals else None
    portfolio_net_r_total = round(edge1_metrics.net_r_total + edge2_metrics.net_r_total, 8)

    dry_run_passed = len(blockers) == 0
    decision = (
        "LOCAL_READ_ONLY_PAPER_RUNNER_DRY_RUN_REVIEW_PASSED_NO_ORDERS_NO_AUTO_START"
        if dry_run_passed
        else "LOCAL_READ_ONLY_PAPER_RUNNER_DRY_RUN_REVIEW_HELD_SOURCE_OR_BOUNDARY_CHECK_FAILED"
    )
    next_step = (
        "CONTROLLED_PAPER_RUNTIME_START_REVIEW_NO_REAL_ORDERS"
        if dry_run_passed
        else "REPAIR_R56_10_MANUAL_START_REVIEW_OR_BOUNDARIES"
    )

    dry_run_rows = [asdict(signal) for signal in all_signals]
    input_probe = _input_probe_rows(input_dir=input_dir, edge1_ledger=edge1_ledger, edge2_ledger=edge2_ledger, ttl_path=ttl_path)

    heartbeat = {
        "heartbeat_type": "R56_11_LOCAL_READ_ONLY_DRY_RUN_HEARTBEAT",
        "version": VERSION,
        "created_utc": _utc_now(),
        "dry_run_review_executed": True,
        "dry_run_passed": dry_run_passed,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "runner_execution_started": False,
        "network_used": False,
        "real_credentials_loaded": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "live_trading": False,
    }

    health_snapshot = {
        "snapshot_type": "R56_11_RUNNER_HEALTH_SNAPSHOT",
        "version": VERSION,
        "created_utc": _utc_now(),
        "source_r56_10_report_loaded": bool(r56_10_report),
        "source_r56_10_passed": _as_bool(r56_10_report.get("r56_10_passed")),
        "local_read_only_paper_runner_bootstrap_ready": _as_bool(r56_10_report.get("local_read_only_paper_runner_bootstrap_ready")) or _as_bool(bootstrap_manifest.get("local_read_only_paper_runner_bootstrap_ready")),
        "dry_run_review_passed": dry_run_passed,
        "edge1_signal_count": edge1_metrics.signal_count,
        "edge2_signal_count": edge2_metrics.signal_count,
        "total_signal_count": total_signals,
        "portfolio_win_rate_percent": portfolio_win_rate_percent,
        "portfolio_net_r_total": portfolio_net_r_total,
        "ttl_row_count": len(ttl_rows),
        "blocker_summary": blockers,
    }

    dashboard_status = {
        "dashboard_status_type": "R56_11_LOCAL_READ_ONLY_DRY_RUN_STATUS",
        "version": VERSION,
        "updated_utc": _utc_now(),
        "r56_11_passed": dry_run_passed,
        "dry_run_review_passed": dry_run_passed,
        "dry_run_review_executed": True,
        "source_r56_10_passed": _as_bool(r56_10_report.get("r56_10_passed")),
        "operator_approval_valid": _as_bool(r56_10_report.get("operator_approval_valid")),
        "manual_start_allowed": _as_bool(r56_10_report.get("paper_runtime_manual_start_allowed")),
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "runner_execution_started": False,
        "total_signals": total_signals,
        "portfolio_win_rate_percent": portfolio_win_rate_percent,
        "portfolio_net_r_total": portfolio_net_r_total,
        "edge1_signal_count": edge1_metrics.signal_count,
        "edge2_signal_count": edge2_metrics.signal_count,
        "edge1_consecutive_loss_count": edge1_metrics.consecutive_loss_count,
        "edge2_consecutive_loss_count": edge2_metrics.consecutive_loss_count,
        "blocker_summary": blockers,
    }

    report = {
        "r56_11_status": "LOCAL_READ_ONLY_PAPER_RUNNER_DRY_RUN_REVIEW_COMPLETED",
        "r56_11_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _utc_now(),
        "source_r56_10_report_loaded": bool(r56_10_report),
        "source_r56_10_passed": _as_bool(r56_10_report.get("r56_10_passed")),
        "source_r56_10_bootstrap_contract_loaded": bool(bootstrap_contract),
        "source_r56_10_bootstrap_manifest_loaded": bool(bootstrap_manifest),
        "source_r56_10_dashboard_status_loaded": bool(r56_10_dashboard_status),
        "source_r56_6_portfolio_manifest_loaded": bool(manifest),
        "source_edge_count": _edge_count_from_manifest(manifest, r56_10_report),
        "operator_approval_valid": _as_bool(r56_10_report.get("operator_approval_valid")) or _as_bool(bootstrap_manifest.get("operator_approval_valid")),
        "paper_runtime_manual_start_allowed": _as_bool(r56_10_report.get("paper_runtime_manual_start_allowed")) or _as_bool(bootstrap_contract.get("manual_start_required")),
        "local_read_only_paper_runner_bootstrap_ready": _as_bool(r56_10_report.get("local_read_only_paper_runner_bootstrap_ready")) or _as_bool(bootstrap_manifest.get("local_read_only_paper_runner_bootstrap_ready")),
        "dry_run_review_check_count": len(checks),
        "dry_run_review_pass_count": sum(1 for check in checks if check.passed),
        "dry_run_review_failure_count": sum(1 for check in checks if not check.passed),
        "dry_run_review_executed": True,
        "dry_run_review_passed": dry_run_passed,
        "local_input_probe_created": True,
        "local_input_probe_count": len(input_probe),
        "edge1_ledger_loaded": edge1_ledger.exists(),
        "edge2_ledger_loaded": edge2_ledger.exists(),
        "edge1_signal_count": edge1_metrics.signal_count,
        "edge2_signal_count": edge2_metrics.signal_count,
        "total_signal_count": total_signals,
        "edge1_win_rate_percent": edge1_metrics.win_rate_percent,
        "edge2_win_rate_percent": edge2_metrics.win_rate_percent,
        "portfolio_win_rate_percent": portfolio_win_rate_percent,
        "edge1_net_r_total": edge1_metrics.net_r_total,
        "edge2_net_r_total": edge2_metrics.net_r_total,
        "portfolio_net_r_total": portfolio_net_r_total,
        "edge1_consecutive_loss_count": edge1_metrics.consecutive_loss_count,
        "edge2_consecutive_loss_count": edge2_metrics.consecutive_loss_count,
        "ttl_ledger_loaded": ttl_path.exists(),
        "ttl_row_count": len(ttl_rows),
        "runner_health_snapshot_created": True,
        "dry_run_heartbeat_created": True,
        "dashboard_status_created": True,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "runner_execution_started": False,
        "paper_only": True,
        "local_input_allowed": True,
        "public_input_allowed_later": True,
        "public_network_requests_executed": False,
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
        "r56_11_passed": dry_run_passed,
        "next_step_allowed": next_step,
        "blocker_summary": blockers,
    }

    _write_csv(output_dir / R56_11_INPUT_PROBE, input_probe, overwrite=overwrite_output, default_headers=["source_name", "path", "exists", "size_bytes", "read_mode", "required_for_pass"])
    _write_csv(output_dir / R56_11_DRY_RUN_LEDGER, dry_run_rows, overwrite=overwrite_output, default_headers=["signal_index", "time", "edge", "symbol", "direction", "entry", "exit", "outcome", "net_r", "source_file"])
    _write_json(output_dir / R56_11_HEARTBEAT, heartbeat, overwrite=overwrite_output)
    _write_json(output_dir / R56_11_HEALTH_SNAPSHOT, health_snapshot, overwrite=overwrite_output)
    _write_json(output_dir / R56_11_DASHBOARD_STATUS, dashboard_status, overwrite=overwrite_output)
    _write_json(output_dir / R56_11_REPORT, report, overwrite=overwrite_output)

    commands = "\n".join([
        "# r56.11 created a local read-only dry-run review only.",
        "# It did not start paper runtime and did not create orders.",
        "python tools/audit_r56_11_local_read_only_paper_runner_dry_run.py",
        "python -m unittest tests.test_local_read_only_paper_runner_dry_run_r56_11",
        "python -u -m data.local_read_only_paper_runner_dry_run_r56_11 --overwrite-output --progress",
        "python -m unittest discover -s tests",
        "",
    ])
    _write_text(output_dir / R56_11_NEXT_COMMANDS, commands, overwrite=overwrite_output)

    if progress:
        for key in [
            "r56_11_status",
            "r56_11_decision",
            "version",
            "source_r56_10_report_loaded",
            "source_r56_10_passed",
            "operator_approval_valid",
            "paper_runtime_manual_start_allowed",
            "local_read_only_paper_runner_bootstrap_ready",
            "dry_run_review_executed",
            "dry_run_review_passed",
            "edge1_ledger_loaded",
            "edge2_ledger_loaded",
            "total_signal_count",
            "portfolio_win_rate_percent",
            "portfolio_net_r_total",
            "paper_runtime_started",
            "paper_runtime_autostart_enabled",
            "runner_execution_started",
            "real_credentials_loaded",
            "api_key_required",
            "private_endpoint_used",
            "signed_request_used",
            "order_endpoint_used",
            "paper_order_request_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading",
            "network_used",
            "r56_11_passed",
            "next_step_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")

    return report


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--input-dir", default=str(DEFAULT_MEMORY_DIR))
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--edge1-ledger", default=str(DEFAULT_EDGE1_LEDGER))
    parser.add_argument("--edge2-ledger", default=str(DEFAULT_EDGE2_LEDGER))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = build_arg_parser().parse_args(argv)
    report = run_local_read_only_paper_runner_dry_run_review(
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        edge1_ledger=args.edge1_ledger,
        edge2_ledger=args.edge2_ledger,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )
    if not args.progress:
        for key, value in report.items():
            print(f"{key}={value}")


if __name__ == "__main__":
    main()
