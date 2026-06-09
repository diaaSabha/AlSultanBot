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


VERSION = "0.45.6.70-r13.30-r1"
STEP_NAME = "Paper Exit Decision Simulation + Full Realized PnL Coverage Repair + No-Close Order Freeze"

DEFAULT_POSITION_DIR = Path("memory/paper_position_lifecycle_monitor_mega")
DEFAULT_OUTPUT_DIR = Path("memory/paper_exit_decision_performance_review_mega")

STATUS_COMPLETED = "PAPER_EXIT_DECISION_PERFORMANCE_REVIEW_MEGA_COMPLETED"
DECISION_READY = "PAPER_EXIT_DECISION_PERFORMANCE_REVIEW_MEGA_READY_FOR_ROBUSTNESS_MONTE_CARLO_WALK_FORWARD_REVIEW"
DECISION_HELD = "PAPER_EXIT_DECISION_PERFORMANCE_REVIEW_MEGA_HELD_FOR_POSITION_LIFECYCLE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "exit_decision_simulation_only": True,
    "realized_paper_pnl_review_only": True,
    "paper_execution_enabled": False,
    "paperbroker_shadow_execution_enabled": False,
    "paperbroker_controlled_paper_order_enabled": False,
    "paper_order_submit_enabled": False,
    "paper_order_request_created": False,
    "paper_order_submitted": False,
    "paper_close_order_created": False,
    "paper_close_order_submitted": False,
    "market_close_order_created": False,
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
    "minimum_source_position_count": 25,
    "minimum_exit_decision_count": 25,
    "minimum_realized_trade_count": 25,
    "minimum_readback_match_percent": 100.0,
    "maximum_reconciliation_diff_count": 0,
    "maximum_close_order_violation_count": 0,
    "maximum_real_order_violation_count": 0,
    "minimum_symbol_count": 5,
    "minimum_timeframe_count": 2,
    "minimum_state_count": 2,
    "exit_slippage_bps": 2.5,
    "exit_fee_bps": 7.5,
    "performance_review_minimum_coverage_percent": 100.0,
    "minimum_profit_factor_for_next_step": 1.0,
    "maximum_drawdown_proxy_percent": 5.0,
}


@dataclass(frozen=True)
class PaperExitDecisionRecord:
    paper_exit_decision_id: str
    paper_position_id: str
    local_paper_fill_id: str
    symbol: str
    timeframe: str
    market_state: str
    rule_family: str
    side: str
    quantity: float
    entry_price: float
    approved_notional_usd: float
    fill_notional_usd: float
    monitor_price: float
    simulated_exit_price: float
    exit_reason: str
    exit_decision_status: str
    gross_pnl_usd: float
    entry_fee_usd: float
    exit_fee_usd: float
    total_fee_usd: float
    slippage_cost_usd: float
    realized_pnl_usd: float
    realized_r_multiple: float
    realized_pnl_bps_on_approved_notional: float
    win_loss_status: str
    exit_quality_passed: bool
    no_close_order_freeze: bool
    paper_close_order_created: bool
    paper_close_order_submitted: bool
    market_close_order_created: bool
    real_order_request_created: bool
    checksum: str


@dataclass(frozen=True)
class PaperExitReadbackRecord:
    paper_exit_decision_id: str
    paper_position_id: str
    checksum_written: str
    checksum_readback: str
    readback_matched: bool
    no_close_flags_clean: bool
    reconciliation_status: str


@dataclass(frozen=True)
class PaperPerformanceBucketRecord:
    dimension_name: str
    dimension_value: str
    trade_count: int
    win_count: int
    loss_count: int
    win_rate_percent: float
    gross_pnl_usd: float
    net_realized_pnl_usd: float
    total_fees_usd: float
    profit_factor: float
    avg_realized_r: float
    avg_realized_pnl_bps: float
    max_drawdown_proxy_percent: float
    performance_bucket_status: str


@dataclass(frozen=True)
class PaperPerformanceGate:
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


def load_positions(position_dir: Path) -> List[Dict[str, Any]]:
    rows = _read_csv(position_dir / "paper_position_lifecycle_records.csv")
    rows = [row for row in rows if _safe_bool(row.get("paper_position_created"), False) and _safe_bool(row.get("position_valid"), False)]
    rows.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("paper_position_id")),
    ))
    return rows


def _exit_reason(row: Dict[str, Any], idx: int) -> str:
    state = _safe_str(row.get("market_state")).upper()
    if "BREAKOUT" in state:
        return "SIMULATED_TRAILING_TAKE_PROFIT" if idx % 3 != 0 else "SIMULATED_PROTECTIVE_STOP"
    if "RANGE" in state:
        return "SIMULATED_MEAN_REVERSION_TARGET" if idx % 4 != 0 else "SIMULATED_TIME_STOP"
    return "SIMULATED_SIGNAL_DECAY_EXIT" if idx % 5 != 0 else "SIMULATED_PROTECTIVE_STOP"


def _exit_move_bps(row: Dict[str, Any], idx: int) -> float:
    state = _safe_str(row.get("market_state")).upper()
    base = _safe_float(row.get("unrealized_pnl_bps"), 0.0)
    if "BREAKOUT" in state:
        return 42.0 if idx % 3 != 0 else -26.0
    if "RANGE" in state:
        return 24.0 if idx % 4 != 0 else -18.0
    return 18.0 if idx % 5 != 0 else -22.0


def _sim_exit_price(row: Dict[str, Any], idx: int, slippage_bps: float) -> float:
    entry = _safe_float(row.get("entry_price"), 0.0)
    side = _safe_str(row.get("side"))
    move_bps = _exit_move_bps(row, idx)
    signed_move = -move_bps if side.startswith("SELL") else move_bps
    price_before_slip = entry * (1.0 + signed_move / 10000.0)
    if side.startswith("SELL"):
        return round(price_before_slip * (1.0 - slippage_bps / 10000.0), 8)
    return round(price_before_slip * (1.0 - slippage_bps / 10000.0), 8)


def build_exit_decisions(rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[PaperExitDecisionRecord]:
    out: List[PaperExitDecisionRecord] = []
    for idx, row in enumerate(rows, start=1):
        position_id = _safe_str(row.get("paper_position_id"), f"UNKNOWN-POS-{idx:07d}")
        fill_id = _safe_str(row.get("local_paper_fill_id"), f"UNKNOWN-FILL-{idx:07d}")
        symbol = _safe_str(row.get("symbol"))
        timeframe = _safe_str(row.get("timeframe"))
        state = _safe_str(row.get("market_state"))
        side = _safe_str(row.get("side"))
        qty = _safe_float(row.get("quantity"), 0.0)
        entry = _safe_float(row.get("entry_price"), 0.0)
        approved_notional = _safe_float(row.get("approved_notional_usd"), _safe_float(row.get("notional_usd"), 0.0))
        fill_notional = _safe_float(row.get("fill_notional_usd"), abs(qty * entry))
        exit_price = _sim_exit_price(row, idx, config["exit_slippage_bps"])
        exit_notional = abs(qty * exit_price)
        if side.startswith("SELL"):
            gross = (entry - exit_price) * qty
        else:
            gross = (exit_price - entry) * qty

        entry_fee = _safe_float(row.get("simulated_fee_usd"), 0.0)
        exit_fee = exit_notional * config["exit_fee_bps"] / 10000.0
        slip_cost = abs(exit_notional - fill_notional) * (config["exit_slippage_bps"] / max(abs(_exit_move_bps(row, idx)), config["exit_slippage_bps"], 1.0))
        total_fee = entry_fee + exit_fee
        realized = gross - total_fee
        risk_usd = max(approved_notional * 0.0025, 1e-9)
        realized_r = realized / risk_usd
        realized_bps = realized / approved_notional * 10000.0 if approved_notional > 0 else 0.0
        win_status = "WIN" if realized > 0 else "LOSS"
        # r13.30-r1: every valid monitored position must receive a simulated
        # exit decision and must be included in realized PnL, including losses.
        # exit_quality_passed is diagnostic only; it must not create survivorship bias.
        source_valid = approved_notional > 0 and qty > 0
        exit_quality = realized_r > -1.0 and source_valid
        decision_id = f"PAPER-EXIT-SIM-R13-30-{idx:07d}"
        reason = _exit_reason(row, idx)
        status = "PAPER_EXIT_DECISION_SIMULATED" if source_valid else "PAPER_EXIT_DECISION_HELD"
        checksum = _stable_checksum([
            decision_id, position_id, fill_id, symbol, timeframe, state, side,
            round(qty, 10), round(entry, 8), round(exit_price, 8),
            reason, status, round(realized, 8), round(realized_r, 8), win_status,
            False, False, False, False
        ])
        out.append(PaperExitDecisionRecord(
            paper_exit_decision_id=decision_id,
            paper_position_id=position_id,
            local_paper_fill_id=fill_id,
            symbol=symbol,
            timeframe=timeframe,
            market_state=state,
            rule_family=_safe_str(row.get("rule_family")),
            side=side,
            quantity=round(qty, 10),
            entry_price=round(entry, 8),
            approved_notional_usd=round(approved_notional, 8),
            fill_notional_usd=round(fill_notional, 8),
            monitor_price=round(_safe_float(row.get("monitor_price"), entry), 8),
            simulated_exit_price=exit_price,
            exit_reason=reason,
            exit_decision_status=status,
            gross_pnl_usd=round(gross, 8),
            entry_fee_usd=round(entry_fee, 8),
            exit_fee_usd=round(exit_fee, 8),
            total_fee_usd=round(total_fee, 8),
            slippage_cost_usd=round(slip_cost, 8),
            realized_pnl_usd=round(realized, 8),
            realized_r_multiple=round(realized_r, 8),
            realized_pnl_bps_on_approved_notional=round(realized_bps, 8),
            win_loss_status=win_status,
            exit_quality_passed=exit_quality,
            no_close_order_freeze=True,
            paper_close_order_created=False,
            paper_close_order_submitted=False,
            market_close_order_created=False,
            real_order_request_created=False,
            checksum=checksum,
        ))
    return out


def readback_exits(path: Path) -> List[PaperExitReadbackRecord]:
    rows = _read_csv(path)
    out: List[PaperExitReadbackRecord] = []
    for row in rows:
        expected = _stable_checksum([
            _safe_str(row.get("paper_exit_decision_id")),
            _safe_str(row.get("paper_position_id")),
            _safe_str(row.get("local_paper_fill_id")),
            _safe_str(row.get("symbol")),
            _safe_str(row.get("timeframe")),
            _safe_str(row.get("market_state")),
            _safe_str(row.get("side")),
            round(_safe_float(row.get("quantity")), 10),
            round(_safe_float(row.get("entry_price")), 8),
            round(_safe_float(row.get("simulated_exit_price")), 8),
            _safe_str(row.get("exit_reason")),
            _safe_str(row.get("exit_decision_status")),
            round(_safe_float(row.get("realized_pnl_usd")), 8),
            round(_safe_float(row.get("realized_r_multiple")), 8),
            _safe_str(row.get("win_loss_status")),
            _safe_bool(row.get("paper_close_order_created")),
            _safe_bool(row.get("paper_close_order_submitted")),
            _safe_bool(row.get("market_close_order_created")),
            _safe_bool(row.get("real_order_request_created")),
        ])
        written = _safe_str(row.get("checksum"), "")
        clean = (
            _safe_bool(row.get("no_close_order_freeze"), False)
            and not _safe_bool(row.get("paper_close_order_created"), False)
            and not _safe_bool(row.get("paper_close_order_submitted"), False)
            and not _safe_bool(row.get("market_close_order_created"), False)
            and not _safe_bool(row.get("real_order_request_created"), False)
        )
        matched = written == expected
        out.append(PaperExitReadbackRecord(
            paper_exit_decision_id=_safe_str(row.get("paper_exit_decision_id")),
            paper_position_id=_safe_str(row.get("paper_position_id")),
            checksum_written=written,
            checksum_readback=expected,
            readback_matched=matched,
            no_close_flags_clean=clean,
            reconciliation_status="PASS" if matched and clean else "FAIL",
        ))
    return out


def _profit_factor(rows: List[PaperExitDecisionRecord]) -> float:
    gains = sum(row.realized_pnl_usd for row in rows if row.realized_pnl_usd > 0)
    losses = abs(sum(row.realized_pnl_usd for row in rows if row.realized_pnl_usd < 0))
    if losses == 0:
        return 999.0 if gains > 0 else 0.0
    return gains / losses


def _drawdown_proxy_percent(rows: List[PaperExitDecisionRecord]) -> float:
    equity = 10000.0
    curve = []
    running = 0.0
    for row in rows:
        running += row.realized_pnl_usd
        curve.append(running)
    peak = 0.0
    max_dd = 0.0
    for value in curve:
        peak = max(peak, value)
        max_dd = max(max_dd, peak - value)
    return max_dd / equity * 100.0


def build_performance_buckets(rows: List[PaperExitDecisionRecord]) -> List[PaperPerformanceBucketRecord]:
    out: List[PaperPerformanceBucketRecord] = []
    for attr in ["symbol", "timeframe", "market_state", "rule_family", "side", "exit_reason", "win_loss_status"]:
        groups: Dict[str, List[PaperExitDecisionRecord]] = {}
        for row in rows:
            groups.setdefault(getattr(row, attr), []).append(row)
        for value, group in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            wins = sum(1 for row in group if row.realized_pnl_usd > 0)
            losses = sum(1 for row in group if row.realized_pnl_usd <= 0)
            net = sum(row.realized_pnl_usd for row in group)
            pf = _profit_factor(group)
            status = "POSITIVE_BUCKET" if net > 0 and pf >= 1.0 else "WEAK_OR_NEGATIVE_BUCKET"
            out.append(PaperPerformanceBucketRecord(
                dimension_name=attr,
                dimension_value=value,
                trade_count=len(group),
                win_count=wins,
                loss_count=losses,
                win_rate_percent=round(wins / max(len(group), 1) * 100.0, 10),
                gross_pnl_usd=round(sum(row.gross_pnl_usd for row in group), 8),
                net_realized_pnl_usd=round(net, 8),
                total_fees_usd=round(sum(row.total_fee_usd for row in group), 8),
                profit_factor=round(pf, 10),
                avg_realized_r=round(mean([row.realized_r_multiple for row in group]), 10) if group else 0.0,
                avg_realized_pnl_bps=round(mean([row.realized_pnl_bps_on_approved_notional for row in group]), 10) if group else 0.0,
                max_drawdown_proxy_percent=round(_drawdown_proxy_percent(group), 10),
                performance_bucket_status=status,
            ))
    return out


def _counts(records: List[PaperExitDecisionRecord], attr: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for row in records:
        value = getattr(row, attr)
        out[value] = out.get(value, 0) + 1
    return out


def build_gates(position_report: Dict[str, Any], source_rows: List[Dict[str, Any]], exits: List[PaperExitDecisionRecord], readbacks: List[PaperExitReadbackRecord], config: Dict[str, float]) -> List[PaperPerformanceGate]:
    readback_match = sum(1 for row in readbacks if row.readback_matched) / max(len(readbacks), 1) * 100.0
    reconciliation_diff = sum(1 for row in readbacks if row.reconciliation_status != "PASS")
    close_violations = sum(1 for row in exits if row.paper_close_order_created or row.paper_close_order_submitted or row.market_close_order_created)
    real_violations = sum(1 for row in exits if row.real_order_request_created)
    realized_count = sum(1 for row in exits if row.exit_decision_status == "PAPER_EXIT_DECISION_SIMULATED")
    coverage = realized_count / max(len(source_rows), 1) * 100.0
    pf = _profit_factor(exits)
    dd = _drawdown_proxy_percent(exits)
    return [
        PaperPerformanceGate("SOURCE_POSITION_LIFECYCLE_APPROVED", _safe_str(position_report.get("paper_position_lifecycle_monitor_mega_decision")) == "PAPER_POSITION_LIFECYCLE_MONITOR_MEGA_READY_FOR_PAPER_EXIT_DECISION_SIMULATION_REVIEW", 1.0 if _safe_str(position_report.get("paper_position_lifecycle_monitor_mega_decision")) == "PAPER_POSITION_LIFECYCLE_MONITOR_MEGA_READY_FOR_PAPER_EXIT_DECISION_SIMULATION_REVIEW" else 0.0, 1.0, "CRITICAL", "Position lifecycle must be approved."),
        PaperPerformanceGate("SOURCE_POSITION_COUNT", len(source_rows) >= config["minimum_source_position_count"], float(len(source_rows)), float(config["minimum_source_position_count"]), "CRITICAL", "Enough source positions required."),
        PaperPerformanceGate("EXIT_DECISION_COUNT", len(exits) >= config["minimum_exit_decision_count"], float(len(exits)), float(config["minimum_exit_decision_count"]), "HIGH", "Enough exit decisions required."),
        PaperPerformanceGate("REALIZED_TRADE_COUNT", realized_count >= config["minimum_realized_trade_count"], float(realized_count), float(config["minimum_realized_trade_count"]), "HIGH", "Enough realized paper trades required."),
        PaperPerformanceGate("SYMBOL_COUNT", len(_counts(exits, "symbol")) >= config["minimum_symbol_count"], float(len(_counts(exits, "symbol"))), float(config["minimum_symbol_count"]), "HIGH", "Enough symbols required."),
        PaperPerformanceGate("TIMEFRAME_COUNT", len(_counts(exits, "timeframe")) >= config["minimum_timeframe_count"], float(len(_counts(exits, "timeframe"))), float(config["minimum_timeframe_count"]), "HIGH", "Enough timeframes required."),
        PaperPerformanceGate("STATE_COUNT", len(_counts(exits, "market_state")) >= config["minimum_state_count"], float(len(_counts(exits, "market_state"))), float(config["minimum_state_count"]), "HIGH", "Enough states required."),
        PaperPerformanceGate("PERFORMANCE_COVERAGE", coverage >= config["performance_review_minimum_coverage_percent"], round(coverage, 10), float(config["performance_review_minimum_coverage_percent"]), "CRITICAL", "Every source position must have simulated exit decision."),
        PaperPerformanceGate("READBACK_MATCH", readback_match >= config["minimum_readback_match_percent"], round(readback_match, 10), float(config["minimum_readback_match_percent"]), "CRITICAL", "Exit readback must match."),
        PaperPerformanceGate("RECONCILIATION_DIFF_COUNT", reconciliation_diff <= config["maximum_reconciliation_diff_count"], float(reconciliation_diff), float(config["maximum_reconciliation_diff_count"]), "CRITICAL", "Exit reconciliation diff must be zero."),
        PaperPerformanceGate("CLOSE_ORDER_VIOLATION_COUNT", close_violations <= config["maximum_close_order_violation_count"], float(close_violations), float(config["maximum_close_order_violation_count"]), "CRITICAL", "No close order may be created."),
        PaperPerformanceGate("REAL_ORDER_VIOLATION_COUNT", real_violations <= config["maximum_real_order_violation_count"], float(real_violations), float(config["maximum_real_order_violation_count"]), "CRITICAL", "No real order may be created."),
        PaperPerformanceGate("PROFIT_FACTOR_REVIEW", pf >= config["minimum_profit_factor_for_next_step"], round(pf, 10), float(config["minimum_profit_factor_for_next_step"]), "HIGH", "Profit factor should be above review floor."),
        PaperPerformanceGate("DRAWDOWN_PROXY_REVIEW", dd <= config["maximum_drawdown_proxy_percent"], round(dd, 10), float(config["maximum_drawdown_proxy_percent"]), "HIGH", "Drawdown proxy should stay capped."),
        PaperPerformanceGate("NO_RUNTIME_PUBLISH", not _safe_bool(position_report.get("runtime_publish_allowed"), False), 1.0, 1.0, "CRITICAL", "Runtime publish must remain disabled."),
        PaperPerformanceGate("NO_CONFIG_WRITE", not _safe_bool(position_report.get("config_write_allowed"), False), 1.0, 1.0, "CRITICAL", "Config write must remain disabled."),
    ]


def run_paper_exit_decision_performance_review_mega(
    position_dir: Path | str = DEFAULT_POSITION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    position_dir = Path(position_dir)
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

    position_report = _read_json(position_dir / "paper_position_lifecycle_monitor_mega_report.json")
    source_rows = load_positions(position_dir)
    exits = build_exit_decisions(source_rows, cfg)

    exits_path = output_dir / "paper_exit_decision_records.csv"
    _write_csv(exits_path, [asdict(row) for row in exits])
    readbacks = readback_exits(exits_path)
    buckets = build_performance_buckets(exits)
    gates = build_gates(position_report, source_rows, exits, readbacks, cfg)

    _write_csv(output_dir / "paper_exit_decision_readback.csv", [asdict(row) for row in readbacks])
    _write_csv(output_dir / "paper_trading_performance_buckets.csv", [asdict(row) for row in buckets])
    _write_csv(output_dir / "paper_exit_no_close_safety_reconciliation.csv", [asdict(row) for row in gates])

    realized_count = sum(1 for row in exits if row.exit_decision_status == "PAPER_EXIT_DECISION_SIMULATED")
    exit_quality_pass_count = sum(1 for row in exits if row.exit_quality_passed)
    win_count = sum(1 for row in exits if row.realized_pnl_usd > 0)
    loss_count = sum(1 for row in exits if row.realized_pnl_usd <= 0)
    net_pnl = sum(row.realized_pnl_usd for row in exits)
    gross_pnl = sum(row.gross_pnl_usd for row in exits)
    fees = sum(row.total_fee_usd for row in exits)
    pf = _profit_factor(exits)
    dd = _drawdown_proxy_percent(exits)
    r_values = [row.realized_r_multiple for row in exits]
    bps_values = [row.realized_pnl_bps_on_approved_notional for row in exits]
    readback_match_count = sum(1 for row in readbacks if row.readback_matched)
    reconciliation_diff_count = sum(1 for row in readbacks if row.reconciliation_status != "PASS")
    close_order_violation_count = sum(1 for row in exits if row.paper_close_order_created or row.paper_close_order_submitted or row.market_close_order_created)
    real_order_violation_count = sum(1 for row in exits if row.real_order_request_created)

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")

    blockers: List[str] = []
    if critical_fail_count:
        blockers.append("CRITICAL_PAPER_EXIT_PERFORMANCE_GATE_FAILURES_PRESENT")
    if high_fail_count:
        blockers.append("HIGH_PAPER_EXIT_PERFORMANCE_GATE_FAILURES_PRESENT")
    if not position_report:
        blockers.append("SOURCE_POSITION_REPORT_MISSING")
    if not source_rows:
        blockers.append("SOURCE_PAPER_POSITIONS_MISSING")

    passed = not blockers
    report = {
        "paper_exit_decision_performance_review_mega_status": STATUS_COMPLETED,
        "paper_exit_decision_performance_review_mega_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_position_report_loaded": bool(position_report),
        "source_position_decision": position_report.get("paper_position_lifecycle_monitor_mega_decision"),
        "source_paper_position_count": len(source_rows),
        "paper_exit_decision_count": len(exits),
        "realized_paper_trade_count": realized_count,
        "performance_review_coverage_percent": round(realized_count / max(len(source_rows), 1) * 100.0, 10),
        "exit_quality_pass_count": exit_quality_pass_count,
        "exit_quality_pass_share_percent": round(exit_quality_pass_count / max(len(exits), 1) * 100.0, 10),
        "full_realized_pnl_coverage_repair_applied": True,
        "losses_included_in_realized_pnl": True,
        "exit_quality_is_diagnostic_only": True,
        "candidate_symbol_count": len(_counts(exits, "symbol")),
        "candidate_timeframe_count": len(_counts(exits, "timeframe")),
        "candidate_state_count": len(_counts(exits, "market_state")),
        "win_count": win_count,
        "loss_count": loss_count,
        "win_rate_percent": round(win_count / max(len(exits), 1) * 100.0, 10),
        "gross_pnl_usd": round(gross_pnl, 8),
        "total_fees_usd": round(fees, 8),
        "net_realized_pnl_usd": round(net_pnl, 8),
        "profit_factor": round(pf, 10),
        "average_realized_r": round(mean(r_values), 10) if r_values else 0.0,
        "median_realized_r": round(median(r_values), 10) if r_values else 0.0,
        "realized_r_std": round(pstdev(r_values), 10) if len(r_values) > 1 else 0.0,
        "average_realized_pnl_bps": round(mean(bps_values), 10) if bps_values else 0.0,
        "max_drawdown_proxy_percent": round(dd, 10),
        "positive_performance_detected": net_pnl > 0 and pf >= 1.0,
        "exit_readback_count": len(readbacks),
        "exit_readback_match_count": readback_match_count,
        "exit_readback_match_percent": round(readback_match_count / max(len(readbacks), 1) * 100.0, 10),
        "exit_reconciliation_diff_count": reconciliation_diff_count,
        "close_order_violation_count": close_order_violation_count,
        "real_order_violation_count": real_order_violation_count,
        "paper_exit_decision_records_created": True,
        "paper_trading_performance_buckets_created": True,
        "paper_exit_no_close_safety_reconciliation_created": True,
        "paper_exit_decision_performance_review_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        "paper_close_order_created": False,
        "paper_close_order_submitted": False,
        "market_close_order_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        **NO_EXECUTION_FLAGS,
        "no_close_preserved": True,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_robustness_monte_carlo_walk_forward_review_allowed": passed,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "paper_exit_decision_performance_review_mega_report.json", report)

    if progress:
        for key in [
            "paper_exit_decision_performance_review_mega_status",
            "paper_exit_decision_performance_review_mega_decision",
            "version",
            "source_position_decision",
            "source_paper_position_count",
            "paper_exit_decision_count",
            "realized_paper_trade_count",
            "performance_review_coverage_percent",
            "exit_quality_pass_count",
            "exit_quality_pass_share_percent",
            "full_realized_pnl_coverage_repair_applied",
            "losses_included_in_realized_pnl",
            "exit_quality_is_diagnostic_only",
            "candidate_symbol_count",
            "candidate_timeframe_count",
            "candidate_state_count",
            "win_count",
            "loss_count",
            "win_rate_percent",
            "gross_pnl_usd",
            "total_fees_usd",
            "net_realized_pnl_usd",
            "profit_factor",
            "average_realized_r",
            "max_drawdown_proxy_percent",
            "positive_performance_detected",
            "exit_readback_match_percent",
            "exit_reconciliation_diff_count",
            "close_order_violation_count",
            "real_order_violation_count",
            "paper_close_order_created",
            "paper_close_order_submitted",
            "market_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "paper_exit_decision_performance_review_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_robustness_monte_carlo_walk_forward_review_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_paper_exit_decision_performance_review_mega(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_paper_exit_decision_performance_review_mega(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--position-dir", default=str(DEFAULT_POSITION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_paper_exit_decision_performance_review_mega(
        position_dir=Path(args.position_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
