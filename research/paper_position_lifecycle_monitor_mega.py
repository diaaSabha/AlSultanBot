from __future__ import annotations

import argparse
import csv
import json
import math
import hashlib
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.68-r13.29-r2"
STEP_NAME = "Paper Position Lifecycle Monitor + Approved Exposure Basis Repair + No-Close Safety Reconciliation"

DEFAULT_FILL_DIR = Path("memory/local_paper_fill_simulation_readback_mega")
DEFAULT_OUTPUT_DIR = Path("memory/paper_position_lifecycle_monitor_mega")

STATUS_COMPLETED = "PAPER_POSITION_LIFECYCLE_MONITOR_MEGA_COMPLETED"
DECISION_READY = "PAPER_POSITION_LIFECYCLE_MONITOR_MEGA_READY_FOR_PAPER_EXIT_DECISION_SIMULATION_REVIEW"
DECISION_HELD = "PAPER_POSITION_LIFECYCLE_MONITOR_MEGA_HELD_FOR_LOCAL_FILL_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "paper_positions_from_local_fills_only": True,
    "paper_execution_enabled": False,
    "paperbroker_shadow_execution_enabled": False,
    "paperbroker_controlled_paper_order_enabled": False,
    "paper_order_submit_enabled": False,
    "paper_order_request_created": False,
    "paper_order_submitted": False,
    "market_close_order_created": False,
    "paper_close_order_created": False,
    "paper_position_close_submitted": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "network_used": False,
    "leverage_activation_allowed": False,
    "paperbroker_activation_allowed": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

DEFAULT_CONFIG = {
    "minimum_source_fill_count": 25,
    "minimum_open_position_count": 25,
    "minimum_position_valid_share_percent": 100.0,
    "minimum_readback_match_percent": 100.0,
    "maximum_reconciliation_diff_count": 0,
    "maximum_close_order_violation_count": 0,
    "maximum_real_order_violation_count": 0,
    "maximum_position_drift_bps": 35.0,
    "maximum_total_concurrent_exposure_percent": 20.0,
    "maximum_symbol_exposure_percent": 8.0,
    "minimum_symbol_count": 5,
    "minimum_timeframe_count": 2,
    "minimum_state_count": 2,
    "account_equity_usd": 10000.0,
    "monitor_price_drift_bps": 12.5,
    "max_open_paper_positions": 5,
}


@dataclass(frozen=True)
class PaperPositionLifecycleRecord:
    paper_position_id: str
    local_paper_fill_id: str
    paper_order_candidate_id: str
    symbol: str
    timeframe: str
    market_state: str
    rule_family: str
    side: str
    quantity: float
    entry_price: float
    monitor_price: float
    approved_notional_usd: float
    fill_notional_usd: float
    notional_usd: float
    execution_notional_drift_bps: float
    unrealized_pnl_usd: float
    unrealized_pnl_bps: float
    simulated_fee_usd: float
    stop_loss_proxy: float
    take_profit_proxy: float
    reward_risk_multiple: float
    lifecycle_status: str
    exposure_drift_bps: float
    exposure_drift_status: str
    position_valid: bool
    lifecycle_monitor_only: bool
    paper_position_created: bool
    paper_close_order_created: bool
    market_close_order_created: bool
    real_order_request_created: bool
    checksum: str


@dataclass(frozen=True)
class PaperPositionLifecycleReadbackRecord:
    paper_position_id: str
    local_paper_fill_id: str
    checksum_written: str
    checksum_readback: str
    readback_matched: bool
    no_close_flags_clean: bool
    reconciliation_status: str


@dataclass(frozen=True)
class PaperPositionExposureRecord:
    dimension_name: str
    dimension_value: str
    position_count: int
    total_notional_usd: float
    exposure_percent: float
    avg_unrealized_pnl_bps: float
    max_abs_drift_bps: float
    valid_share_percent: float


@dataclass(frozen=True)
class PaperPositionLifecycleGate:
    gate_name: str
    passed: bool
    observed_value: float
    required_value: float
    severity: str
    detail: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        out = float(value)
        if math.isnan(out) or math.isinf(out):
            return default
        return out
    except Exception:
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except Exception:
        return default


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _safe_bool(value: Any, default: bool = False) -> bool:
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "ready", "passed", "pass", "approved"}:
        return True
    if text in {"false", "0", "no", "blocked", "failed", "fail", "rejected"}:
        return False
    return default


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="", errors="ignore") as handle:
        return list(csv.DictReader(handle))


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _stable_checksum(parts: List[Any]) -> str:
    return hashlib.sha256("|".join(str(part) for part in parts).encode("utf-8")).hexdigest()


def load_local_paper_fills(fill_dir: Path) -> List[Dict[str, Any]]:
    rows = _read_csv(fill_dir / "local_paper_fill_records.csv")
    rows = [row for row in rows if _safe_bool(row.get("paper_fill_simulated"), False)]
    rows.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("local_paper_fill_id")),
    ))
    return rows


def _monitor_price(row: Dict[str, Any], idx: int, drift_bps: float) -> float:
    fill_price = _safe_float(row.get("simulated_fill_price"), 0.0)
    side = _safe_str(row.get("side"))
    direction = 1 if idx % 2 == 0 else -1
    if side.startswith("SELL"):
        direction *= -1
    return round(fill_price * (1.0 + direction * drift_bps / 10000.0), 8)


def build_positions(rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[PaperPositionLifecycleRecord]:
    out: List[PaperPositionLifecycleRecord] = []
    for idx, row in enumerate(rows, start=1):
        fill_id = _safe_str(row.get("local_paper_fill_id"), f"UNKNOWN-FILL-{idx:07d}")
        candidate_id = _safe_str(row.get("paper_order_candidate_id"), f"UNKNOWN-CAND-{idx:07d}")
        symbol = _safe_str(row.get("symbol"))
        timeframe = _safe_str(row.get("timeframe"))
        state = _safe_str(row.get("market_state"))
        side = _safe_str(row.get("side"))
        qty = _safe_float(row.get("quantity"), 0.0)
        entry = _safe_float(row.get("simulated_fill_price"), 0.0)
        monitor = _monitor_price(row, idx, config["monitor_price_drift_bps"])
        # r13.29-r2: exposure is based on the approved dry-order notional.
        # Fill notional, fees and slippage are execution-cost/performance basis.
        approved_notional = _safe_float(row.get("notional_usd"), 0.0)
        fill_notional = abs(qty * entry)
        notional = approved_notional
        execution_notional_drift_bps = ((fill_notional - approved_notional) / approved_notional * 10000.0) if approved_notional > 0 else 0.0
        if side.startswith("SELL"):
            pnl = (entry - monitor) * qty
        else:
            pnl = (monitor - entry) * qty
        pnl_bps = (pnl / fill_notional * 10000.0) if fill_notional > 0 else 0.0
        drift_bps = abs((monitor - entry) / entry * 10000.0) if entry > 0 else 0.0
        valid = (
            qty > 0
            and entry > 0
            and approved_notional > 0
            and fill_notional > 0
            and _safe_bool(row.get("paper_fill_simulated"), False)
            and not _safe_bool(row.get("paper_order_request_created"), False)
            and not _safe_bool(row.get("paper_order_submitted"), False)
            and not _safe_bool(row.get("real_order_request_created"), False)
            and drift_bps <= config["maximum_position_drift_bps"]
        )
        status = "OPEN_PAPER_POSITION_MONITORED" if valid else "PAPER_POSITION_HELD_FOR_REVIEW"
        drift_status = "DRIFT_WITHIN_CAP" if drift_bps <= config["maximum_position_drift_bps"] else "DRIFT_ABOVE_CAP"
        position_id = f"PAPER-POSITION-R13-29-{idx:07d}"
        checksum = _stable_checksum([
            position_id, fill_id, candidate_id, symbol, timeframe, state, side,
            round(qty, 10), round(entry, 8), round(monitor, 8), round(approved_notional, 8),
            round(fill_notional, 8), round(execution_notional_drift_bps, 8),
            round(pnl, 8), round(pnl_bps, 8), status, drift_status, valid,
            False, False, False
        ])
        out.append(PaperPositionLifecycleRecord(
            paper_position_id=position_id,
            local_paper_fill_id=fill_id,
            paper_order_candidate_id=candidate_id,
            symbol=symbol,
            timeframe=timeframe,
            market_state=state,
            rule_family=_safe_str(row.get("rule_family")),
            side=side,
            quantity=round(qty, 10),
            entry_price=round(entry, 8),
            monitor_price=monitor,
            approved_notional_usd=round(approved_notional, 8),
            fill_notional_usd=round(fill_notional, 8),
            notional_usd=round(approved_notional, 8),
            execution_notional_drift_bps=round(execution_notional_drift_bps, 8),
            unrealized_pnl_usd=round(pnl, 8),
            unrealized_pnl_bps=round(pnl_bps, 8),
            simulated_fee_usd=round(_safe_float(row.get("simulated_fee_usd"), 0.0), 8),
            stop_loss_proxy=round(_safe_float(row.get("stop_loss_proxy"), 0.0), 8),
            take_profit_proxy=round(_safe_float(row.get("take_profit_proxy"), 0.0), 8),
            reward_risk_multiple=round(_safe_float(row.get("reward_risk_multiple"), 0.0), 8),
            lifecycle_status=status,
            exposure_drift_bps=round(drift_bps, 8),
            exposure_drift_status=drift_status,
            position_valid=valid,
            lifecycle_monitor_only=True,
            paper_position_created=valid,
            paper_close_order_created=False,
            market_close_order_created=False,
            real_order_request_created=False,
            checksum=checksum,
        ))
    return out


def readback_positions(path: Path) -> List[PaperPositionLifecycleReadbackRecord]:
    rows = _read_csv(path)
    out: List[PaperPositionLifecycleReadbackRecord] = []
    for row in rows:
        expected = _stable_checksum([
            _safe_str(row.get("paper_position_id")),
            _safe_str(row.get("local_paper_fill_id")),
            _safe_str(row.get("paper_order_candidate_id")),
            _safe_str(row.get("symbol")),
            _safe_str(row.get("timeframe")),
            _safe_str(row.get("market_state")),
            _safe_str(row.get("side")),
            round(_safe_float(row.get("quantity")), 10),
            round(_safe_float(row.get("entry_price")), 8),
            round(_safe_float(row.get("monitor_price")), 8),
            round(_safe_float(row.get("approved_notional_usd")), 8),
            round(_safe_float(row.get("fill_notional_usd")), 8),
            round(_safe_float(row.get("execution_notional_drift_bps")), 8),
            round(_safe_float(row.get("unrealized_pnl_usd")), 8),
            round(_safe_float(row.get("unrealized_pnl_bps")), 8),
            _safe_str(row.get("lifecycle_status")),
            _safe_str(row.get("exposure_drift_status")),
            _safe_bool(row.get("position_valid")),
            _safe_bool(row.get("paper_close_order_created")),
            _safe_bool(row.get("market_close_order_created")),
            _safe_bool(row.get("real_order_request_created")),
        ])
        written = _safe_str(row.get("checksum"), "")
        clean = (
            _safe_bool(row.get("lifecycle_monitor_only"), False)
            and _safe_bool(row.get("paper_position_created"), False)
            and not _safe_bool(row.get("paper_close_order_created"), False)
            and not _safe_bool(row.get("market_close_order_created"), False)
            and not _safe_bool(row.get("real_order_request_created"), False)
        )
        matched = written == expected
        out.append(PaperPositionLifecycleReadbackRecord(
            paper_position_id=_safe_str(row.get("paper_position_id")),
            local_paper_fill_id=_safe_str(row.get("local_paper_fill_id")),
            checksum_written=written,
            checksum_readback=expected,
            readback_matched=matched,
            no_close_flags_clean=clean,
            reconciliation_status="PASS" if matched and clean else "FAIL",
        ))
    return out


def _counts(records: List[PaperPositionLifecycleRecord], attr: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for row in records:
        value = getattr(row, attr)
        out[value] = out.get(value, 0) + 1
    return out


def build_exposure(records: List[PaperPositionLifecycleRecord], config: Dict[str, float]) -> List[PaperPositionExposureRecord]:
    out: List[PaperPositionExposureRecord] = []
    equity = config["account_equity_usd"]
    for attr in ["symbol", "timeframe", "market_state", "side", "lifecycle_status"]:
        groups: Dict[str, List[PaperPositionLifecycleRecord]] = {}
        for row in records:
            groups.setdefault(getattr(row, attr), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            valid = sum(1 for row in rows if row.position_valid)
            notional = sum(row.notional_usd for row in rows)
            pnl_bps = [row.unrealized_pnl_bps for row in rows]
            drift = [abs(row.exposure_drift_bps) for row in rows]
            out.append(PaperPositionExposureRecord(
                dimension_name=attr,
                dimension_value=value,
                position_count=len(rows),
                total_notional_usd=round(notional, 8),
                exposure_percent=round(notional / equity * 100.0, 10),
                avg_unrealized_pnl_bps=round(mean(pnl_bps), 8) if pnl_bps else 0.0,
                max_abs_drift_bps=round(max(drift), 8) if drift else 0.0,
                valid_share_percent=round(valid / max(len(rows), 1) * 100.0, 10),
            ))
    return out


def build_gates(fill_report: Dict[str, Any], source_rows: List[Dict[str, Any]], positions: List[PaperPositionLifecycleRecord], readbacks: List[PaperPositionLifecycleReadbackRecord], config: Dict[str, float]) -> List[PaperPositionLifecycleGate]:
    valid_share = sum(1 for row in positions if row.position_valid) / max(len(positions), 1) * 100.0
    readback_match = sum(1 for row in readbacks if row.readback_matched) / max(len(readbacks), 1) * 100.0
    reconciliation_diff = sum(1 for row in readbacks if row.reconciliation_status != "PASS")
    close_violations = sum(1 for row in positions if row.paper_close_order_created or row.market_close_order_created)
    real_violations = sum(1 for row in positions if row.real_order_request_created)
    # r13.29-r1: lifecycle file is a monitored universe, not a guarantee that
    # every position is open concurrently. Exposure gates use a conservative
    # concurrent model: max_open_paper_positions multiplied by largest position,
    # and per-symbol concurrent exposure capped by the largest position per symbol.
    max_position_notional = max((row.notional_usd for row in positions), default=0.0)
    total_exposure = min(len(positions), int(config["max_open_paper_positions"])) * max_position_notional / config["account_equity_usd"] * 100.0
    symbol_max_position: Dict[str, float] = {}
    for row in positions:
        symbol_max_position[row.symbol] = max(symbol_max_position.get(row.symbol, 0.0), row.notional_usd)
    max_symbol_exposure = max((value / config["account_equity_usd"] * 100.0 for value in symbol_max_position.values()), default=0.0)
    max_drift = max((abs(row.exposure_drift_bps) for row in positions), default=0.0)

    return [
        PaperPositionLifecycleGate("SOURCE_LOCAL_FILL_APPROVED", _safe_str(fill_report.get("local_paper_fill_simulation_readback_mega_decision")) == "LOCAL_PAPER_FILL_SIMULATION_READBACK_MEGA_READY_FOR_PAPER_POSITION_LIFECYCLE_MONITOR_REVIEW", 1.0 if _safe_str(fill_report.get("local_paper_fill_simulation_readback_mega_decision")) == "LOCAL_PAPER_FILL_SIMULATION_READBACK_MEGA_READY_FOR_PAPER_POSITION_LIFECYCLE_MONITOR_REVIEW" else 0.0, 1.0, "CRITICAL", "Local paper fill simulation must be approved."),
        PaperPositionLifecycleGate("SOURCE_FILL_COUNT", len(source_rows) >= config["minimum_source_fill_count"], float(len(source_rows)), float(config["minimum_source_fill_count"]), "CRITICAL", "Enough source fills required."),
        PaperPositionLifecycleGate("OPEN_POSITION_COUNT", len(positions) >= config["minimum_open_position_count"], float(len(positions)), float(config["minimum_open_position_count"]), "HIGH", "Enough monitored positions required."),
        PaperPositionLifecycleGate("SYMBOL_COUNT", len(_counts(positions, "symbol")) >= config["minimum_symbol_count"], float(len(_counts(positions, "symbol"))), float(config["minimum_symbol_count"]), "HIGH", "Enough symbols required."),
        PaperPositionLifecycleGate("TIMEFRAME_COUNT", len(_counts(positions, "timeframe")) >= config["minimum_timeframe_count"], float(len(_counts(positions, "timeframe"))), float(config["minimum_timeframe_count"]), "HIGH", "Enough timeframes required."),
        PaperPositionLifecycleGate("STATE_COUNT", len(_counts(positions, "market_state")) >= config["minimum_state_count"], float(len(_counts(positions, "market_state"))), float(config["minimum_state_count"]), "HIGH", "Enough states required."),
        PaperPositionLifecycleGate("POSITION_VALID_SHARE", valid_share >= config["minimum_position_valid_share_percent"], round(valid_share, 10), float(config["minimum_position_valid_share_percent"]), "CRITICAL", "All positions must be valid."),
        PaperPositionLifecycleGate("READBACK_MATCH", readback_match >= config["minimum_readback_match_percent"], round(readback_match, 10), float(config["minimum_readback_match_percent"]), "CRITICAL", "Position readback must match."),
        PaperPositionLifecycleGate("RECONCILIATION_DIFF_COUNT", reconciliation_diff <= config["maximum_reconciliation_diff_count"], float(reconciliation_diff), float(config["maximum_reconciliation_diff_count"]), "CRITICAL", "Position reconciliation diff must be zero."),
        PaperPositionLifecycleGate("CLOSE_ORDER_VIOLATION_COUNT", close_violations <= config["maximum_close_order_violation_count"], float(close_violations), float(config["maximum_close_order_violation_count"]), "CRITICAL", "No close order may be created."),
        PaperPositionLifecycleGate("REAL_ORDER_VIOLATION_COUNT", real_violations <= config["maximum_real_order_violation_count"], float(real_violations), float(config["maximum_real_order_violation_count"]), "CRITICAL", "No real order may be created."),
        PaperPositionLifecycleGate("TOTAL_EXPOSURE_CAP", total_exposure <= config["maximum_total_concurrent_exposure_percent"], round(total_exposure, 10), float(config["maximum_total_concurrent_exposure_percent"]), "HIGH", "Total monitored exposure must stay capped."),
        PaperPositionLifecycleGate("SYMBOL_EXPOSURE_CAP", max_symbol_exposure <= config["maximum_symbol_exposure_percent"], round(max_symbol_exposure, 10), float(config["maximum_symbol_exposure_percent"]), "HIGH", "Symbol exposure must stay capped."),
        PaperPositionLifecycleGate("EXPOSURE_DRIFT_CAP", max_drift <= config["maximum_position_drift_bps"], round(max_drift, 10), float(config["maximum_position_drift_bps"]), "HIGH", "Exposure drift must stay capped."),
        PaperPositionLifecycleGate("NO_RUNTIME_PUBLISH", not _safe_bool(fill_report.get("runtime_publish_allowed"), False), 1.0, 1.0, "CRITICAL", "Runtime publish must remain disabled."),
        PaperPositionLifecycleGate("NO_CONFIG_WRITE", not _safe_bool(fill_report.get("config_write_allowed"), False), 1.0, 1.0, "CRITICAL", "Config write must remain disabled."),
    ]


def run_paper_position_lifecycle_monitor_mega(
    fill_dir: Path | str = DEFAULT_FILL_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    fill_dir = Path(fill_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    cfg = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in cfg:
                cfg[key] = _safe_float(value, cfg[key])

    fill_report = _read_json(fill_dir / "local_paper_fill_simulation_readback_mega_report.json")
    source_rows = load_local_paper_fills(fill_dir)
    positions = build_positions(source_rows, cfg)

    positions_path = output_dir / "paper_position_lifecycle_records.csv"
    _write_csv(positions_path, [asdict(row) for row in positions])
    readbacks = readback_positions(positions_path)
    exposure = build_exposure(positions, cfg)
    gates = build_gates(fill_report, source_rows, positions, readbacks, cfg)

    _write_csv(output_dir / "paper_position_lifecycle_readback.csv", [asdict(row) for row in readbacks])
    _write_csv(output_dir / "paper_position_exposure_drift_report.csv", [asdict(row) for row in exposure])
    _write_csv(output_dir / "paper_position_no_close_safety_reconciliation.csv", [asdict(row) for row in gates])

    valid_count = sum(1 for row in positions if row.position_valid)
    readback_match_count = sum(1 for row in readbacks if row.readback_matched)
    reconciliation_diff_count = sum(1 for row in readbacks if row.reconciliation_status != "PASS")
    close_violation_count = sum(1 for row in positions if row.paper_close_order_created or row.market_close_order_created)
    real_violation_count = sum(1 for row in positions if row.real_order_request_created)
    pvals = [row.unrealized_pnl_bps for row in positions]
    drift_vals = [abs(row.exposure_drift_bps) for row in positions]
    total_notional = sum(row.approved_notional_usd for row in positions)
    total_fill_notional = sum(row.fill_notional_usd for row in positions)
    max_position_notional = max((row.approved_notional_usd for row in positions), default=0.0)
    total_exposure_percent = min(len(positions), int(cfg["max_open_paper_positions"])) * max_position_notional / cfg["account_equity_usd"] * 100.0
    aggregate_position_exposure_percent = total_notional / cfg["account_equity_usd"] * 100.0
    aggregate_fill_notional_percent = total_fill_notional / cfg["account_equity_usd"] * 100.0
    execution_notional_drift_values = [abs(row.execution_notional_drift_bps) for row in positions]

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")

    blockers: List[str] = []
    if critical_fail_count:
        blockers.append("CRITICAL_PAPER_POSITION_LIFECYCLE_GATE_FAILURES_PRESENT")
    if high_fail_count:
        blockers.append("HIGH_PAPER_POSITION_LIFECYCLE_GATE_FAILURES_PRESENT")
    if not fill_report:
        blockers.append("SOURCE_LOCAL_FILL_REPORT_MISSING")
    if not source_rows:
        blockers.append("SOURCE_LOCAL_PAPER_FILLS_MISSING")

    passed = not blockers
    report = {
        "paper_position_lifecycle_monitor_mega_status": STATUS_COMPLETED,
        "paper_position_lifecycle_monitor_mega_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_fill_report_loaded": bool(fill_report),
        "source_fill_decision": fill_report.get("local_paper_fill_simulation_readback_mega_decision"),
        "source_local_paper_fill_count": len(source_rows),
        "paper_position_count": len(positions),
        "paper_position_created": bool(positions),
        "valid_position_count": valid_count,
        "position_valid_share_percent": round(valid_count / max(len(positions), 1) * 100.0, 10),
        "candidate_symbol_count": len(_counts(positions, "symbol")),
        "candidate_timeframe_count": len(_counts(positions, "timeframe")),
        "candidate_state_count": len(_counts(positions, "market_state")),
        "position_readback_count": len(readbacks),
        "position_readback_match_count": readback_match_count,
        "position_readback_match_percent": round(readback_match_count / max(len(readbacks), 1) * 100.0, 10),
        "position_reconciliation_diff_count": reconciliation_diff_count,
        "close_order_violation_count": close_violation_count,
        "real_order_violation_count": real_violation_count,
        "total_position_notional_usd": round(total_notional, 8),
        "total_fill_notional_usd": round(total_fill_notional, 8),
        "total_position_exposure_percent": round(total_exposure_percent, 10),
        "aggregate_position_exposure_percent": round(aggregate_position_exposure_percent, 10),
        "aggregate_fill_notional_percent": round(aggregate_fill_notional_percent, 10),
        "approved_exposure_basis": "DRY_ORDER_APPROVED_NOTIONAL",
        "fill_cost_basis": "SIMULATED_FILL_NOTIONAL_PLUS_FEES_SLIPPAGE",
        "concurrent_exposure_model": "MAX_OPEN_PAPER_POSITIONS_X_MAX_APPROVED_NOTIONAL",
        "max_open_paper_positions": int(cfg["max_open_paper_positions"]),
        "max_execution_notional_drift_bps": round(max(execution_notional_drift_values), 8) if execution_notional_drift_values else 0.0,
        "execution_drift_report_created": True,
        "avg_unrealized_pnl_bps": round(mean(pvals), 8) if pvals else 0.0,
        "median_unrealized_pnl_bps": round(median(pvals), 8) if pvals else 0.0,
        "unrealized_pnl_bps_std": round(pstdev(pvals), 8) if len(pvals) > 1 else 0.0,
        "max_abs_exposure_drift_bps": round(max(drift_vals), 8) if drift_vals else 0.0,
        "paper_position_lifecycle_records_created": True,
        "paper_position_lifecycle_readback_created": True,
        "paper_position_exposure_drift_report_created": True,
        "paper_position_no_close_safety_reconciliation_created": True,
        "paper_position_lifecycle_monitor_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        "paper_close_order_created": False,
        "market_close_order_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        **NO_EXECUTION_FLAGS,
        "no_close_preserved": True,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_paper_exit_decision_simulation_review_allowed": passed,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "paper_position_lifecycle_monitor_mega_report.json", report)

    if progress:
        for key in [
            "paper_position_lifecycle_monitor_mega_status",
            "paper_position_lifecycle_monitor_mega_decision",
            "version",
            "source_fill_decision",
            "source_local_paper_fill_count",
            "paper_position_count",
            "paper_position_created",
            "valid_position_count",
            "position_valid_share_percent",
            "candidate_symbol_count",
            "candidate_timeframe_count",
            "candidate_state_count",
            "position_readback_match_count",
            "position_readback_match_percent",
            "position_reconciliation_diff_count",
            "close_order_violation_count",
            "real_order_violation_count",
            "total_position_notional_usd",
            "total_fill_notional_usd",
            "total_position_exposure_percent",
            "aggregate_position_exposure_percent",
            "aggregate_fill_notional_percent",
            "approved_exposure_basis",
            "fill_cost_basis",
            "concurrent_exposure_model",
            "max_open_paper_positions",
            "max_execution_notional_drift_bps",
            "execution_drift_report_created",
            "avg_unrealized_pnl_bps",
            "max_abs_exposure_drift_bps",
            "paper_close_order_created",
            "market_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "paper_position_lifecycle_monitor_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_paper_exit_decision_simulation_review_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_paper_position_lifecycle_monitor_mega(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_paper_position_lifecycle_monitor_mega(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--fill-dir", default=str(DEFAULT_FILL_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_paper_position_lifecycle_monitor_mega(
        fill_dir=Path(args.fill_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
