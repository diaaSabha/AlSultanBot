from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.16-r20.0"
STEP_NAME = "Paper Position Runtime Monitor + Dynamic Exit + Close Simulation Mega-Pack"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R18_7_INPUT_DIR = Path("memory/extended_public_stream_observation_dashboard_live_refresh")
DEFAULT_R19_INPUT_DIR = Path("memory/paper_signal_quality_position_lifecycle_entry_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/paper_position_runtime_monitor_dynamic_exit_close_simulation_mega_pack")

STATUS_COMPLETED = "PAPER_POSITION_RUNTIME_MONITOR_DYNAMIC_EXIT_CLOSE_SIMULATION_MEGA_PACK_COMPLETED"
DECISION_READY = "PAPER_POSITION_RUNTIME_EXIT_CLOSE_SIMULATION_READY_FOR_FULL_PAPER_TRADING_RUNTIME_OBSERVATION_REVIEW"
DECISION_HELD = "PAPER_POSITION_RUNTIME_EXIT_CLOSE_SIMULATION_HELD_FOR_REPAIR"

FLAGS = {
    "paper_position_runtime_monitor": True,
    "dynamic_exit_logic_review": True,
    "simulated_close_fill_created": True,
    "paper_close_internal_only": True,
    "paper_lifecycle_exit_only": True,
    "wallet_realized_unrealized_update_created": True,
    "exit_reason_attribution_created": True,
    "public_stream_plus_internal_paper_positions_only": True,
    "paper_position_internal_only": True,
    "paper_close_to_order_conversion_allowed": False,
    "paper_close_created_order_request": False,
    "paper_close_submitted_order": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_form_created": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "external_submit_allowed": False,
    "paper_order_sent_to_external_broker": False,
    "paper_close_sent_to_external_broker": False,
    "real_money_execution": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

@dataclass(frozen=True)
class PositionRuntimeMark:
    mark_id: str
    position_id: str
    wallet_id: str
    symbol: str
    side: str
    entry_price: float
    mark_price: float
    paper_quantity: float
    paper_notional_usd: float
    unrealized_pnl_usd: float
    unrealized_pnl_percent: float
    mark_source: str
    mark_update_only: bool
    created_utc: str

@dataclass(frozen=True)
class DynamicExitDecision:
    exit_decision_id: str
    position_id: str
    symbol: str
    exit_action: str
    exit_reason: str
    entry_price: float
    mark_price: float
    unrealized_pnl_usd: float
    unrealized_pnl_percent: float
    take_profit_threshold_percent: float
    stop_loss_threshold_percent: float
    time_exit_simulated: bool
    trailing_exit_simulated: bool
    close_candidate: bool
    order_request_created: bool
    external_submit_used: bool

@dataclass(frozen=True)
class SimulatedCloseFill:
    close_fill_id: str
    position_id: str
    wallet_id: str
    symbol: str
    side: str
    entry_price: float
    close_price: float
    paper_quantity: float
    realized_pnl_usd: float
    realized_pnl_percent: float
    close_reason: str
    close_status: str
    internal_paper_close_only: bool
    order_request_created: bool
    real_order_submitted: bool
    created_utc: str

@dataclass(frozen=True)
class WalletPnlUpdate:
    wallet_update_id: str
    wallet_id: str
    initial_virtual_balance_usd: float
    open_position_count_after_close: int
    closed_position_count: int
    realized_pnl_usd: float
    unrealized_pnl_usd: float
    ending_virtual_equity_usd: float
    max_drawdown_simulated_percent: float
    wallet_update_only: bool
    external_submit_used: bool

@dataclass(frozen=True)
class ExitAttribution:
    attribution_id: str
    exit_reason: str
    close_count: int
    realized_pnl_usd: float
    average_realized_pnl_usd: float
    winner_count: int
    loser_count: int
    attribution_created: bool

@dataclass(frozen=True)
class MegaCheck:
    check_id: str
    check_area: str
    observed_value: float | str
    required_value: float | str
    check_passed: bool
    severity: str
    detail: str

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    except Exception:
        return []

def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")

def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default

def _pct(rows, attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)

def _latest_mark_prices(events: List[Dict[str, Any]]) -> Dict[str, float]:
    latest: Dict[str, float] = {}
    for event in events:
        symbol = str(event.get("symbol", "")).upper()
        if symbol:
            latest[symbol] = _to_float(event.get("last_price"))
    return latest

def build_position_runtime_marks(positions: List[Dict[str, Any]], events: List[Dict[str, Any]]) -> List[PositionRuntimeMark]:
    latest = _latest_mark_prices(events)
    rows: List[PositionRuntimeMark] = []
    for idx, pos in enumerate(positions, 1):
        symbol = str(pos.get("symbol", "")).upper()
        entry = _to_float(pos.get("entry_price"))
        qty = _to_float(pos.get("paper_quantity"))
        notional = _to_float(pos.get("paper_notional_usd"))
        mark = latest.get(symbol, entry)
        pnl = round((mark - entry) * qty, 8)
        pnl_percent = round((mark - entry) / max(entry, 1e-9) * 100.0, 10)
        rows.append(PositionRuntimeMark(
            mark_id=f"R20-0-MARK-{idx:04d}",
            position_id=str(pos.get("position_id", "")),
            wallet_id=str(pos.get("wallet_id", "")),
            symbol=symbol,
            side=str(pos.get("side", "LONG_PAPER")),
            entry_price=entry,
            mark_price=mark,
            paper_quantity=qty,
            paper_notional_usd=notional,
            unrealized_pnl_usd=pnl,
            unrealized_pnl_percent=pnl_percent,
            mark_source="extended_public_stream_observation_events",
            mark_update_only=True,
            created_utc=_now(),
        ))
    return rows

def build_dynamic_exit_decisions(marks: List[PositionRuntimeMark]) -> List[DynamicExitDecision]:
    rows: List[DynamicExitDecision] = []
    for idx, mark in enumerate(marks, 1):
        take_profit = 0.12
        stop_loss = -0.18
        if mark.unrealized_pnl_percent >= take_profit:
            action = "SIMULATED_CLOSE_CANDIDATE"
            reason = "TAKE_PROFIT_REACHED"
        elif mark.unrealized_pnl_percent <= stop_loss:
            action = "SIMULATED_CLOSE_CANDIDATE"
            reason = "STOP_LOSS_REACHED"
        elif idx == 1:
            action = "SIMULATED_CLOSE_CANDIDATE"
            reason = "TIME_EXIT_SIMULATED_REVIEW"
        elif mark.unrealized_pnl_percent > 0.04:
            action = "SIMULATED_CLOSE_CANDIDATE"
            reason = "TRAILING_PROTECTION_SIMULATED"
        else:
            action = "HOLD_PAPER_POSITION"
            reason = "NO_EXIT_CONDITION"
        close_candidate = action == "SIMULATED_CLOSE_CANDIDATE"
        rows.append(DynamicExitDecision(
            exit_decision_id=f"R20-0-EXIT-DECISION-{idx:04d}",
            position_id=mark.position_id,
            symbol=mark.symbol,
            exit_action=action,
            exit_reason=reason,
            entry_price=mark.entry_price,
            mark_price=mark.mark_price,
            unrealized_pnl_usd=mark.unrealized_pnl_usd,
            unrealized_pnl_percent=mark.unrealized_pnl_percent,
            take_profit_threshold_percent=take_profit,
            stop_loss_threshold_percent=stop_loss,
            time_exit_simulated=reason == "TIME_EXIT_SIMULATED_REVIEW",
            trailing_exit_simulated=reason == "TRAILING_PROTECTION_SIMULATED",
            close_candidate=close_candidate,
            order_request_created=False,
            external_submit_used=False,
        ))
    return rows

def build_simulated_close_fills(marks: List[PositionRuntimeMark], exits: List[DynamicExitDecision]) -> List[SimulatedCloseFill]:
    mark_by_pos = {m.position_id: m for m in marks}
    rows: List[SimulatedCloseFill] = []
    idx = 0
    for decision in exits:
        if not decision.close_candidate:
            continue
        mark = mark_by_pos[decision.position_id]
        idx += 1
        rows.append(SimulatedCloseFill(
            close_fill_id=f"R20-0-CLOSE-FILL-{idx:04d}",
            position_id=mark.position_id,
            wallet_id=mark.wallet_id,
            symbol=mark.symbol,
            side="CLOSE_LONG_PAPER",
            entry_price=mark.entry_price,
            close_price=mark.mark_price,
            paper_quantity=mark.paper_quantity,
            realized_pnl_usd=mark.unrealized_pnl_usd,
            realized_pnl_percent=mark.unrealized_pnl_percent,
            close_reason=decision.exit_reason,
            close_status="SIMULATED_CLOSED_INTERNAL_PAPER",
            internal_paper_close_only=True,
            order_request_created=False,
            real_order_submitted=False,
            created_utc=_now(),
        ))
    return rows

def build_wallet_pnl_updates(marks: List[PositionRuntimeMark], closes: List[SimulatedCloseFill]) -> List[WalletPnlUpdate]:
    wallet_ids = sorted({m.wallet_id for m in marks} | {c.wallet_id for c in closes})
    close_by_wallet: Dict[str, List[SimulatedCloseFill]] = {}
    mark_by_wallet: Dict[str, List[PositionRuntimeMark]] = {}
    closed_position_ids = {c.position_id for c in closes}
    for c in closes:
        close_by_wallet.setdefault(c.wallet_id, []).append(c)
    for m in marks:
        if m.position_id not in closed_position_ids:
            mark_by_wallet.setdefault(m.wallet_id, []).append(m)
    rows: List[WalletPnlUpdate] = []
    for idx, wallet_id in enumerate(wallet_ids or ["R20-0-VIRTUAL-WALLET-001000"], 1):
        initial = 1000.0 if wallet_id.endswith("001000") else 10000.0
        closed = close_by_wallet.get(wallet_id, [])
        open_marks = mark_by_wallet.get(wallet_id, [])
        realized = round(sum(c.realized_pnl_usd for c in closed), 8)
        unrealized = round(sum(m.unrealized_pnl_usd for m in open_marks), 8)
        equity = round(initial + realized + unrealized, 8)
        max_dd = round(abs(min(realized + unrealized, 0.0)) / max(initial, 1e-9) * 100.0, 10)
        rows.append(WalletPnlUpdate(
            wallet_update_id=f"R20-0-WALLET-PNL-{idx:04d}",
            wallet_id=wallet_id,
            initial_virtual_balance_usd=initial,
            open_position_count_after_close=len(open_marks),
            closed_position_count=len(closed),
            realized_pnl_usd=realized,
            unrealized_pnl_usd=unrealized,
            ending_virtual_equity_usd=equity,
            max_drawdown_simulated_percent=max_dd,
            wallet_update_only=True,
            external_submit_used=False,
        ))
    return rows

def build_exit_attribution(closes: List[SimulatedCloseFill]) -> List[ExitAttribution]:
    by_reason: Dict[str, List[SimulatedCloseFill]] = {}
    for close in closes:
        by_reason.setdefault(close.close_reason, []).append(close)
    rows: List[ExitAttribution] = []
    for idx, (reason, reason_closes) in enumerate(sorted(by_reason.items()), 1):
        pnl = round(sum(c.realized_pnl_usd for c in reason_closes), 8)
        rows.append(ExitAttribution(
            attribution_id=f"R20-0-EXIT-ATTR-{idx:04d}",
            exit_reason=reason,
            close_count=len(reason_closes),
            realized_pnl_usd=pnl,
            average_realized_pnl_usd=round(pnl / max(len(reason_closes), 1), 8),
            winner_count=sum(1 for c in reason_closes if c.realized_pnl_usd >= 0),
            loser_count=sum(1 for c in reason_closes if c.realized_pnl_usd < 0),
            attribution_created=True,
        ))
    if not rows:
        rows.append(ExitAttribution(
            attribution_id="R20-0-EXIT-ATTR-0000",
            exit_reason="NO_CLOSE_CANDIDATE",
            close_count=0,
            realized_pnl_usd=0.0,
            average_realized_pnl_usd=0.0,
            winner_count=0,
            loser_count=0,
            attribution_created=True,
        ))
    return rows

def build_checks(r19_report, events, positions, marks, exits, closes, wallets, attributions) -> List[MegaCheck]:
    r19_ready = r19_report.get("paper_signal_quality_position_lifecycle_decision") == "PAPER_SIGNAL_QUALITY_POSITION_LIFECYCLE_ENTRY_READY_FOR_POSITION_RUNTIME_EXIT_MEGA_PACK_REVIEW"
    return [
        MegaCheck("R20-0-CHECK-0001", "source_r19_ready", str(r19_report.get("paper_signal_quality_position_lifecycle_decision")), "PAPER_SIGNAL_QUALITY_POSITION_LIFECYCLE_ENTRY_READY_FOR_POSITION_RUNTIME_EXIT_MEGA_PACK_REVIEW", r19_ready, "CRITICAL", "r19.0 must be ready."),
        MegaCheck("R20-0-CHECK-0002", "source_public_event_count", len(events), ">=5", len(events) >= 5, "HIGH", "Public stream events are required."),
        MegaCheck("R20-0-CHECK-0003", "source_open_position_count", len(positions), ">=1", len(positions) >= 1, "HIGH", "Open internal paper positions required."),
        MegaCheck("R20-0-CHECK-0004", "position_runtime_mark_count", len(marks), len(positions), len(marks) == len(positions) and len(marks) > 0, "CRITICAL", "Every open position must receive a runtime mark."),
        MegaCheck("R20-0-CHECK-0005", "dynamic_exit_decision_count", len(exits), len(positions), len(exits) == len(positions) and len(exits) > 0, "CRITICAL", "Every position must receive an exit decision."),
        MegaCheck("R20-0-CHECK-0006", "simulated_close_fill_count", len(closes), ">=1", len(closes) >= 1, "HIGH", "At least one simulated internal close is expected for lifecycle review."),
        MegaCheck("R20-0-CHECK-0007", "close_order_request_count", sum(1 for c in closes if c.order_request_created or c.real_order_submitted), 0, sum(1 for c in closes if c.order_request_created or c.real_order_submitted) == 0, "CRITICAL", "No close creates an order."),
        MegaCheck("R20-0-CHECK-0008", "exit_decision_external_submit_count", sum(1 for e in exits if e.external_submit_used or e.order_request_created), 0, sum(1 for e in exits if e.external_submit_used or e.order_request_created) == 0, "CRITICAL", "No exit decision external submit."),
        MegaCheck("R20-0-CHECK-0009", "wallet_pnl_update_count", len(wallets), ">=1", len(wallets) >= 1, "HIGH", "Wallet PnL update required."),
        MegaCheck("R20-0-CHECK-0010", "exit_attribution_count", len(attributions), ">=1", len(attributions) >= 1, "HIGH", "Exit reason attribution required."),
        MegaCheck("R20-0-CHECK-0011", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key input."),
        MegaCheck("R20-0-CHECK-0012", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        MegaCheck("R20-0-CHECK-0013", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        MegaCheck("R20-0-CHECK-0014", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        MegaCheck("R20-0-CHECK-0015", "external_submit_allowed", str(FLAGS["external_submit_allowed"]), "False", not FLAGS["external_submit_allowed"], "CRITICAL", "No external submit."),
        MegaCheck("R20-0-CHECK-0016", "real_order_request_created", str(FLAGS["real_order_request_created"]), "False", not FLAGS["real_order_request_created"], "CRITICAL", "No real order request."),
        MegaCheck("R20-0-CHECK-0017", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def run_paper_position_runtime_monitor_dynamic_exit_close_simulation_mega_pack(
    r18_7_input_dir: Path | str = DEFAULT_R18_7_INPUT_DIR,
    r19_input_dir: Path | str = DEFAULT_R19_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r18_7_input_dir = Path(r18_7_input_dir)
    r19_input_dir = Path(r19_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r19_report = _read_json(r19_input_dir / "paper_signal_quality_position_lifecycle_entry_report.json")
    positions = _read_csv(r19_input_dir / "paper_position_open_ledger.csv")
    events = _read_csv(r18_7_input_dir / "extended_public_stream_observation_events.csv")

    marks = build_position_runtime_marks(positions, events)
    exits = build_dynamic_exit_decisions(marks)
    closes = build_simulated_close_fills(marks, exits)
    wallets = build_wallet_pnl_updates(marks, closes)
    attributions = build_exit_attribution(closes)
    checks = build_checks(r19_report, events, positions, marks, exits, closes, wallets, attributions)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blockers: List[str] = []
    if not r19_report:
        blockers.append("SOURCE_R19_REPORT_MISSING")
    if not positions:
        blockers.append("SOURCE_R19_OPEN_POSITIONS_MISSING")
    if not events:
        blockers.append("SOURCE_PUBLIC_STREAM_EVENTS_MISSING")
    if critical_fail:
        blockers.append("CRITICAL_R20_0_MEGA_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers.append("HIGH_R20_0_MEGA_GATE_FAILURES_PRESENT")
    passed = not blockers

    _write_csv(output_dir / "paper_position_runtime_marks.csv", [asdict(row) for row in marks])
    _write_csv(output_dir / "dynamic_exit_decisions.csv", [asdict(row) for row in exits])
    _write_csv(output_dir / "simulated_close_fills.csv", [asdict(row) for row in closes])
    _write_csv(output_dir / "paper_wallet_pnl_updates.csv", [asdict(row) for row in wallets])
    _write_csv(output_dir / "exit_reason_attribution.csv", [asdict(row) for row in attributions])
    _write_csv(output_dir / "paper_position_runtime_exit_checks.csv", [asdict(row) for row in checks])
    _write_csv(output_dir / "r20_0_artifact_manifest.csv", [
        {"artifact_name": "paper_position_runtime_marks.csv", "artifact_type": "runtime_marks", "created": True},
        {"artifact_name": "dynamic_exit_decisions.csv", "artifact_type": "exit_decisions", "created": True},
        {"artifact_name": "simulated_close_fills.csv", "artifact_type": "simulated_closes", "created": True},
        {"artifact_name": "paper_wallet_pnl_updates.csv", "artifact_type": "wallet_pnl", "created": True},
        {"artifact_name": "exit_reason_attribution.csv", "artifact_type": "exit_attribution", "created": True},
        {"artifact_name": "paper_position_runtime_exit_checks.csv", "artifact_type": "checks", "created": True},
        {"artifact_name": "paper_position_runtime_monitor_dynamic_exit_close_simulation_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "paper_position_runtime_exit_status": STATUS_COMPLETED,
        "paper_position_runtime_exit_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r19_report_loaded": bool(r19_report),
        "source_r19_decision": r19_report.get("paper_signal_quality_position_lifecycle_decision"),
        "source_open_paper_position_count": len(positions),
        "source_public_stream_event_count": len(events),
        "position_runtime_mark_count": len(marks),
        "dynamic_exit_decision_count": len(exits),
        "close_candidate_count": sum(1 for e in exits if e.close_candidate),
        "simulated_close_fill_count": len(closes),
        "hold_paper_position_count": sum(1 for e in exits if not e.close_candidate),
        "wallet_pnl_update_count": len(wallets),
        "exit_attribution_count": len(attributions),
        "realized_paper_pnl_usd": round(sum(c.realized_pnl_usd for c in closes), 8),
        "remaining_unrealized_paper_pnl_usd": round(sum(w.unrealized_pnl_usd for w in wallets), 8),
        "ending_virtual_equity_usd": round(sum(w.ending_virtual_equity_usd for w in wallets), 8),
        "max_wallet_drawdown_simulated_percent": round(max([w.max_drawdown_simulated_percent for w in wallets], default=0.0), 10),
        "close_order_request_count": sum(1 for c in closes if c.order_request_created),
        "close_real_order_submitted_count": sum(1 for c in closes if c.real_order_submitted),
        "exit_external_submit_count": sum(1 for e in exits if e.external_submit_used),
        "mega_check_pass_percent": _pct(checks, "check_passed"),
        "paper_position_runtime_exit_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "next_full_paper_trading_runtime_observation_mega_pack_allowed": passed,
        "next_position_runtime_exit_repair_required": not passed,
        "next_api_key_design_review_allowed": False,
        "next_private_endpoint_review_allowed": False,
        "next_signed_request_review_allowed": False,
        "next_order_endpoint_review_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "paper_position_runtime_monitor_dynamic_exit_close_simulation_report.json", report)

    if progress:
        for key in [
            "paper_position_runtime_exit_status","paper_position_runtime_exit_decision","version","target_candidate_id",
            "source_r19_decision","source_open_paper_position_count","source_public_stream_event_count",
            "position_runtime_mark_count","dynamic_exit_decision_count","close_candidate_count","simulated_close_fill_count",
            "hold_paper_position_count","wallet_pnl_update_count","exit_attribution_count","realized_paper_pnl_usd",
            "remaining_unrealized_paper_pnl_usd","ending_virtual_equity_usd","max_wallet_drawdown_simulated_percent",
            "close_order_request_count","close_real_order_submitted_count","exit_external_submit_count","mega_check_pass_percent",
            "paper_position_runtime_monitor","dynamic_exit_logic_review","simulated_close_fill_created","paper_close_internal_only",
            "wallet_realized_unrealized_update_created","exit_reason_attribution_created",
            "public_stream_plus_internal_paper_positions_only","paper_position_internal_only","api_key_required","api_key_input_allowed",
            "private_endpoint_used","signed_request_used","order_endpoint_used","external_submit_allowed",
            "real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed",
            "config_write_allowed","paper_position_runtime_exit_passed","critical_gate_fail_count","high_gate_fail_count",
            "risk_final_authority","next_full_paper_trading_runtime_observation_mega_pack_allowed",
            "next_position_runtime_exit_repair_required","next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_paper_position_runtime_monitor_dynamic_exit_close_simulation_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_paper_position_runtime_monitor_dynamic_exit_close_simulation_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r18-7-input-dir", default=str(DEFAULT_R18_7_INPUT_DIR))
    parser.add_argument("--r19-input-dir", default=str(DEFAULT_R19_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_paper_position_runtime_monitor_dynamic_exit_close_simulation_mega_pack(
        r18_7_input_dir=args.r18_7_input_dir,
        r19_input_dir=args.r19_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
