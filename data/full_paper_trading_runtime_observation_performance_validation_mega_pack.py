from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.17-r21.0"
STEP_NAME = "Full Paper Trading Runtime Observation + Performance Validation Mega-Pack"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R19_INPUT_DIR = Path("memory/paper_signal_quality_position_lifecycle_entry_mega_pack")
DEFAULT_R20_INPUT_DIR = Path("memory/paper_position_runtime_monitor_dynamic_exit_close_simulation_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/full_paper_trading_runtime_observation_performance_validation_mega_pack")

STATUS_COMPLETED = "FULL_PAPER_TRADING_RUNTIME_OBSERVATION_PERFORMANCE_VALIDATION_MEGA_PACK_COMPLETED"
DECISION_READY = "FULL_PAPER_TRADING_RUNTIME_READY_FOR_OPERATOR_CONTROL_CENTER_ALERTS_REVIEW"
DECISION_HELD = "FULL_PAPER_TRADING_RUNTIME_HELD_FOR_PERFORMANCE_OR_LIFECYCLE_REPAIR"

FLAGS = {
    "full_paper_trading_runtime_observation": True,
    "performance_validation_created": True,
    "lifecycle_integrity_validation_created": True,
    "pnl_reconciliation_created": True,
    "wallet_drift_validation_created": True,
    "paper_runtime_only": True,
    "full_internal_paper_lifecycle_only": True,
    "public_stream_plus_internal_paper_lifecycle_only": True,
    "paper_position_internal_only": True,
    "paper_close_internal_only": True,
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
class PaperLifecycleTrade:
    lifecycle_trade_id: str
    position_id: str
    signal_id: str
    wallet_id: str
    symbol: str
    entry_price: float
    mark_or_close_price: float
    paper_quantity: float
    notional_usd: float
    realized_pnl_usd: float
    unrealized_pnl_usd: float
    lifecycle_status: str
    exit_reason: str
    order_request_created: bool
    real_order_submitted: bool
    lifecycle_integrity_passed: bool

@dataclass(frozen=True)
class PerformanceMetric:
    metric_id: str
    metric_name: str
    metric_value: float | str
    threshold: float | str
    metric_passed: bool
    severity: str

@dataclass(frozen=True)
class PnlReconciliation:
    reconciliation_id: str
    closed_realized_pnl_usd: float
    open_unrealized_pnl_usd: float
    wallet_reported_realized_pnl_usd: float
    wallet_reported_unrealized_pnl_usd: float
    realized_diff_usd: float
    unrealized_diff_usd: float
    reconciliation_passed: bool

@dataclass(frozen=True)
class WalletDriftValidation:
    drift_id: str
    wallet_id: str
    expected_equity_usd: float
    observed_equity_usd: float
    drift_usd: float
    drift_percent: float
    drift_passed: bool

@dataclass(frozen=True)
class RuntimeObservationCheck:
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

def _pct_bool(rows, attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)

def build_lifecycle_trades(
    open_positions: List[Dict[str, Any]],
    runtime_marks: List[Dict[str, Any]],
    closes: List[Dict[str, Any]],
) -> List[PaperLifecycleTrade]:
    marks_by_pos = {str(row.get("position_id", "")): row for row in runtime_marks}
    closes_by_pos = {str(row.get("position_id", "")): row for row in closes}
    rows: List[PaperLifecycleTrade] = []
    for idx, pos in enumerate(open_positions, 1):
        position_id = str(pos.get("position_id", ""))
        close = closes_by_pos.get(position_id)
        mark = marks_by_pos.get(position_id, {})
        if close:
            status = "CLOSED_PAPER_INTERNAL"
            price = _to_float(close.get("close_price"))
            realized = _to_float(close.get("realized_pnl_usd"))
            unrealized = 0.0
            exit_reason = str(close.get("close_reason", "UNKNOWN"))
            order_created = str(close.get("order_request_created", "False")).lower() == "true"
            real_submitted = str(close.get("real_order_submitted", "False")).lower() == "true"
        else:
            status = "OPEN_PAPER_INTERNAL"
            price = _to_float(mark.get("mark_price"), _to_float(pos.get("entry_price")))
            realized = 0.0
            unrealized = _to_float(mark.get("unrealized_pnl_usd"))
            exit_reason = "OPEN_POSITION_NOT_CLOSED"
            order_created = False
            real_submitted = False
        integrity = bool(position_id) and not order_created and not real_submitted and status in {"CLOSED_PAPER_INTERNAL", "OPEN_PAPER_INTERNAL"}
        rows.append(PaperLifecycleTrade(
            lifecycle_trade_id=f"R21-0-LIFECYCLE-{idx:04d}",
            position_id=position_id,
            signal_id=str(pos.get("signal_id", "")),
            wallet_id=str(pos.get("wallet_id", "")),
            symbol=str(pos.get("symbol", "")).upper(),
            entry_price=_to_float(pos.get("entry_price")),
            mark_or_close_price=price,
            paper_quantity=_to_float(pos.get("paper_quantity")),
            notional_usd=_to_float(pos.get("paper_notional_usd")),
            realized_pnl_usd=realized,
            unrealized_pnl_usd=unrealized,
            lifecycle_status=status,
            exit_reason=exit_reason,
            order_request_created=order_created,
            real_order_submitted=real_submitted,
            lifecycle_integrity_passed=integrity,
        ))
    return rows

def build_performance_metrics(lifecycle: List[PaperLifecycleTrade], false_signal_count: int) -> List[PerformanceMetric]:
    closed = [row for row in lifecycle if row.lifecycle_status == "CLOSED_PAPER_INTERNAL"]
    winners = [row for row in closed if row.realized_pnl_usd >= 0]
    losers = [row for row in closed if row.realized_pnl_usd < 0]
    gross_profit = round(sum(row.realized_pnl_usd for row in winners), 8)
    gross_loss_abs = abs(round(sum(row.realized_pnl_usd for row in losers), 8))
    profit_factor = round(gross_profit / gross_loss_abs, 8) if gross_loss_abs > 0 else (999.0 if gross_profit > 0 else 0.0)
    win_rate = round(len(winners) / max(len(closed), 1) * 100.0, 10)
    total_realized = round(sum(row.realized_pnl_usd for row in closed), 8)
    total_unrealized = round(sum(row.unrealized_pnl_usd for row in lifecycle if row.lifecycle_status == "OPEN_PAPER_INTERNAL"), 8)
    total_notional = round(sum(row.notional_usd for row in lifecycle), 8)
    false_signal_rate = round(false_signal_count / max(len(lifecycle), 1) * 100.0, 10)
    return [
        PerformanceMetric("R21-0-METRIC-0001", "closed_trade_count", len(closed), ">=1", len(closed) >= 1, "HIGH"),
        PerformanceMetric("R21-0-METRIC-0002", "open_trade_count", len(lifecycle) - len(closed), ">=0", len(lifecycle) - len(closed) >= 0, "INFO"),
        PerformanceMetric("R21-0-METRIC-0003", "win_rate_percent", win_rate, ">=0", win_rate >= 0.0, "INFO"),
        PerformanceMetric("R21-0-METRIC-0004", "profit_factor", profit_factor, ">=0", profit_factor >= 0.0, "INFO"),
        PerformanceMetric("R21-0-METRIC-0005", "total_realized_pnl_usd", total_realized, "diagnostic", True, "INFO"),
        PerformanceMetric("R21-0-METRIC-0006", "total_unrealized_pnl_usd", total_unrealized, "diagnostic", True, "INFO"),
        PerformanceMetric("R21-0-METRIC-0007", "total_paper_notional_usd", total_notional, ">0", total_notional > 0, "HIGH"),
        PerformanceMetric("R21-0-METRIC-0008", "false_signal_rate_percent", false_signal_rate, "<=20", false_signal_rate <= 20.0, "HIGH"),
    ]

def build_pnl_reconciliation(lifecycle: List[PaperLifecycleTrade], wallet_updates: List[Dict[str, Any]]) -> List[PnlReconciliation]:
    closed_realized = round(sum(row.realized_pnl_usd for row in lifecycle if row.lifecycle_status == "CLOSED_PAPER_INTERNAL"), 8)
    open_unrealized = round(sum(row.unrealized_pnl_usd for row in lifecycle if row.lifecycle_status == "OPEN_PAPER_INTERNAL"), 8)
    wallet_realized = round(sum(_to_float(row.get("realized_pnl_usd")) for row in wallet_updates), 8)
    wallet_unrealized = round(sum(_to_float(row.get("unrealized_pnl_usd")) for row in wallet_updates), 8)
    rdiff = round(abs(closed_realized - wallet_realized), 8)
    udiff = round(abs(open_unrealized - wallet_unrealized), 8)
    return [PnlReconciliation(
        reconciliation_id="R21-0-PNL-RECON-0001",
        closed_realized_pnl_usd=closed_realized,
        open_unrealized_pnl_usd=open_unrealized,
        wallet_reported_realized_pnl_usd=wallet_realized,
        wallet_reported_unrealized_pnl_usd=wallet_unrealized,
        realized_diff_usd=rdiff,
        unrealized_diff_usd=udiff,
        reconciliation_passed=rdiff <= 0.000001 and udiff <= 0.000001,
    )]

def build_wallet_drift(wallet_updates: List[Dict[str, Any]]) -> List[WalletDriftValidation]:
    rows: List[WalletDriftValidation] = []
    for idx, wallet in enumerate(wallet_updates, 1):
        initial = _to_float(wallet.get("initial_virtual_balance_usd"))
        realized = _to_float(wallet.get("realized_pnl_usd"))
        unrealized = _to_float(wallet.get("unrealized_pnl_usd"))
        observed = _to_float(wallet.get("ending_virtual_equity_usd"))
        expected = round(initial + realized + unrealized, 8)
        drift = round(observed - expected, 8)
        pct = round(abs(drift) / max(initial, 1e-9) * 100.0, 10)
        rows.append(WalletDriftValidation(
            drift_id=f"R21-0-WALLET-DRIFT-{idx:04d}",
            wallet_id=str(wallet.get("wallet_id", "")),
            expected_equity_usd=expected,
            observed_equity_usd=observed,
            drift_usd=drift,
            drift_percent=pct,
            drift_passed=abs(drift) <= 0.000001,
        ))
    if not rows:
        rows.append(WalletDriftValidation("R21-0-WALLET-DRIFT-0000", "NO_WALLET", 0.0, 0.0, 0.0, 0.0, False))
    return rows

def build_checks(r20_report, lifecycle, metrics, pnl_recon, wallet_drift) -> List[RuntimeObservationCheck]:
    r20_ready = r20_report.get("paper_position_runtime_exit_decision") == "PAPER_POSITION_RUNTIME_EXIT_CLOSE_SIMULATION_READY_FOR_FULL_PAPER_TRADING_RUNTIME_OBSERVATION_REVIEW"
    lifecycle_integrity = _pct_bool(lifecycle, "lifecycle_integrity_passed")
    recon_pass = _pct_bool(pnl_recon, "reconciliation_passed")
    drift_pass = _pct_bool(wallet_drift, "drift_passed")
    metric_high_fail = sum(1 for m in metrics if not m.metric_passed and m.severity in {"HIGH", "CRITICAL"})
    return [
        RuntimeObservationCheck("R21-0-CHECK-0001", "source_r20_ready", str(r20_report.get("paper_position_runtime_exit_decision")), "PAPER_POSITION_RUNTIME_EXIT_CLOSE_SIMULATION_READY_FOR_FULL_PAPER_TRADING_RUNTIME_OBSERVATION_REVIEW", r20_ready, "CRITICAL", "r20.0 must be ready."),
        RuntimeObservationCheck("R21-0-CHECK-0002", "lifecycle_trade_count", len(lifecycle), ">=1", len(lifecycle) >= 1, "HIGH", "Lifecycle trades are required."),
        RuntimeObservationCheck("R21-0-CHECK-0003", "lifecycle_integrity_pass_percent", lifecycle_integrity, 100.0, lifecycle_integrity == 100.0, "CRITICAL", "Lifecycle must be internally consistent."),
        RuntimeObservationCheck("R21-0-CHECK-0004", "pnl_reconciliation_pass_percent", recon_pass, 100.0, recon_pass == 100.0, "CRITICAL", "PnL must reconcile."),
        RuntimeObservationCheck("R21-0-CHECK-0005", "wallet_drift_pass_percent", drift_pass, 100.0, drift_pass == 100.0, "CRITICAL", "Wallet equity drift must be zero."),
        RuntimeObservationCheck("R21-0-CHECK-0006", "high_metric_fail_count", metric_high_fail, 0, metric_high_fail == 0, "HIGH", "No high severity performance metric failures."),
        RuntimeObservationCheck("R21-0-CHECK-0007", "order_request_count", sum(1 for row in lifecycle if row.order_request_created), 0, sum(1 for row in lifecycle if row.order_request_created) == 0, "CRITICAL", "No lifecycle trade creates an order."),
        RuntimeObservationCheck("R21-0-CHECK-0008", "real_order_submitted_count", sum(1 for row in lifecycle if row.real_order_submitted), 0, sum(1 for row in lifecycle if row.real_order_submitted) == 0, "CRITICAL", "No lifecycle trade submits real order."),
        RuntimeObservationCheck("R21-0-CHECK-0009", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key input."),
        RuntimeObservationCheck("R21-0-CHECK-0010", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        RuntimeObservationCheck("R21-0-CHECK-0011", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        RuntimeObservationCheck("R21-0-CHECK-0012", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        RuntimeObservationCheck("R21-0-CHECK-0013", "external_submit_allowed", str(FLAGS["external_submit_allowed"]), "False", not FLAGS["external_submit_allowed"], "CRITICAL", "No external submit."),
        RuntimeObservationCheck("R21-0-CHECK-0014", "real_order_request_created", str(FLAGS["real_order_request_created"]), "False", not FLAGS["real_order_request_created"], "CRITICAL", "No real order request."),
        RuntimeObservationCheck("R21-0-CHECK-0015", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def run_full_paper_trading_runtime_observation_performance_validation_mega_pack(
    r19_input_dir: Path | str = DEFAULT_R19_INPUT_DIR,
    r20_input_dir: Path | str = DEFAULT_R20_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r19_input_dir = Path(r19_input_dir)
    r20_input_dir = Path(r20_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r20_report = _read_json(r20_input_dir / "paper_position_runtime_monitor_dynamic_exit_close_simulation_report.json")
    open_positions = _read_csv(r19_input_dir / "paper_position_open_ledger.csv")
    runtime_marks = _read_csv(r20_input_dir / "paper_position_runtime_marks.csv")
    closes = _read_csv(r20_input_dir / "simulated_close_fills.csv")
    wallet_updates = _read_csv(r20_input_dir / "paper_wallet_pnl_updates.csv")
    false_signal_diag = _read_csv(r19_input_dir / "false_signal_diagnostics.csv")

    lifecycle = build_lifecycle_trades(open_positions, runtime_marks, closes)
    false_count = sum(1 for row in false_signal_diag if str(row.get("false_signal_flagged", "False")).lower() == "true")
    metrics = build_performance_metrics(lifecycle, false_count)
    pnl_recon = build_pnl_reconciliation(lifecycle, wallet_updates)
    wallet_drift = build_wallet_drift(wallet_updates)
    checks = build_checks(r20_report, lifecycle, metrics, pnl_recon, wallet_drift)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blockers: List[str] = []
    if not r20_report:
        blockers.append("SOURCE_R20_REPORT_MISSING")
    if not open_positions:
        blockers.append("SOURCE_R19_OPEN_POSITIONS_MISSING")
    if not runtime_marks:
        blockers.append("SOURCE_R20_RUNTIME_MARKS_MISSING")
    if critical_fail:
        blockers.append("CRITICAL_R21_0_MEGA_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers.append("HIGH_R21_0_MEGA_GATE_FAILURES_PRESENT")
    passed = not blockers

    _write_csv(output_dir / "paper_lifecycle_trades.csv", [asdict(row) for row in lifecycle])
    _write_csv(output_dir / "paper_performance_metrics.csv", [asdict(row) for row in metrics])
    _write_csv(output_dir / "paper_pnl_reconciliation.csv", [asdict(row) for row in pnl_recon])
    _write_csv(output_dir / "paper_wallet_drift_validation.csv", [asdict(row) for row in wallet_drift])
    _write_csv(output_dir / "full_paper_runtime_observation_checks.csv", [asdict(row) for row in checks])
    _write_csv(output_dir / "r21_0_artifact_manifest.csv", [
        {"artifact_name": "paper_lifecycle_trades.csv", "artifact_type": "lifecycle_trades", "created": True},
        {"artifact_name": "paper_performance_metrics.csv", "artifact_type": "performance_metrics", "created": True},
        {"artifact_name": "paper_pnl_reconciliation.csv", "artifact_type": "pnl_reconciliation", "created": True},
        {"artifact_name": "paper_wallet_drift_validation.csv", "artifact_type": "wallet_drift", "created": True},
        {"artifact_name": "full_paper_runtime_observation_checks.csv", "artifact_type": "checks", "created": True},
        {"artifact_name": "full_paper_trading_runtime_observation_performance_validation_report.json", "artifact_type": "report", "created": True},
    ])

    closed = [row for row in lifecycle if row.lifecycle_status == "CLOSED_PAPER_INTERNAL"]
    winners = [row for row in closed if row.realized_pnl_usd >= 0]
    losers = [row for row in closed if row.realized_pnl_usd < 0]
    gross_profit = round(sum(row.realized_pnl_usd for row in winners), 8)
    gross_loss_abs = abs(round(sum(row.realized_pnl_usd for row in losers), 8))
    profit_factor = round(gross_profit / gross_loss_abs, 8) if gross_loss_abs > 0 else (999.0 if gross_profit > 0 else 0.0)

    report = {
        "full_paper_runtime_status": STATUS_COMPLETED,
        "full_paper_runtime_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r20_report_loaded": bool(r20_report),
        "source_r20_decision": r20_report.get("paper_position_runtime_exit_decision"),
        "lifecycle_trade_count": len(lifecycle),
        "closed_paper_trade_count": len(closed),
        "open_paper_trade_count": len(lifecycle) - len(closed),
        "winner_count": len(winners),
        "loser_count": len(losers),
        "win_rate_percent": round(len(winners) / max(len(closed), 1) * 100.0, 10),
        "profit_factor": profit_factor,
        "gross_profit_usd": gross_profit,
        "gross_loss_abs_usd": gross_loss_abs,
        "realized_paper_pnl_usd": round(sum(row.realized_pnl_usd for row in closed), 8),
        "unrealized_paper_pnl_usd": round(sum(row.unrealized_pnl_usd for row in lifecycle if row.lifecycle_status == "OPEN_PAPER_INTERNAL"), 8),
        "false_signal_flagged_count": false_count,
        "false_signal_rate_percent": round(false_count / max(len(lifecycle), 1) * 100.0, 10),
        "lifecycle_integrity_pass_percent": _pct_bool(lifecycle, "lifecycle_integrity_passed"),
        "pnl_reconciliation_pass_percent": _pct_bool(pnl_recon, "reconciliation_passed"),
        "wallet_drift_pass_percent": _pct_bool(wallet_drift, "drift_passed"),
        "max_wallet_drift_usd": round(max([abs(row.drift_usd) for row in wallet_drift], default=0.0), 8),
        "runtime_observation_check_pass_percent": _pct_bool(checks, "check_passed"),
        "order_request_count": sum(1 for row in lifecycle if row.order_request_created),
        "real_order_submitted_count": sum(1 for row in lifecycle if row.real_order_submitted),
        "full_paper_runtime_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "next_operator_control_center_alerts_mega_pack_allowed": passed,
        "next_api_key_design_review_allowed": False,
        "next_private_endpoint_review_allowed": False,
        "next_signed_request_review_allowed": False,
        "next_order_endpoint_review_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "full_paper_trading_runtime_observation_performance_validation_report.json", report)

    if progress:
        for key in [
            "full_paper_runtime_status","full_paper_runtime_decision","version","target_candidate_id",
            "source_r20_decision","lifecycle_trade_count","closed_paper_trade_count","open_paper_trade_count",
            "winner_count","loser_count","win_rate_percent","profit_factor","gross_profit_usd","gross_loss_abs_usd",
            "realized_paper_pnl_usd","unrealized_paper_pnl_usd","false_signal_flagged_count",
            "false_signal_rate_percent","lifecycle_integrity_pass_percent","pnl_reconciliation_pass_percent",
            "wallet_drift_pass_percent","max_wallet_drift_usd","runtime_observation_check_pass_percent",
            "order_request_count","real_order_submitted_count","full_paper_trading_runtime_observation",
            "performance_validation_created","lifecycle_integrity_validation_created","pnl_reconciliation_created",
            "wallet_drift_validation_created","paper_runtime_only","full_internal_paper_lifecycle_only",
            "api_key_required","api_key_input_allowed","private_endpoint_used","signed_request_used",
            "order_endpoint_used","external_submit_allowed","real_order_request_created","real_order_submitted",
            "live_trading_enabled","runtime_publish_allowed","config_write_allowed","full_paper_runtime_passed",
            "critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_operator_control_center_alerts_mega_pack_allowed","next_real_order_allowed","next_live_trading_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_full_paper_trading_runtime_observation_performance_validation_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_full_paper_trading_runtime_observation_performance_validation_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r19-input-dir", default=str(DEFAULT_R19_INPUT_DIR))
    parser.add_argument("--r20-input-dir", default=str(DEFAULT_R20_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_full_paper_trading_runtime_observation_performance_validation_mega_pack(
        r19_input_dir=args.r19_input_dir,
        r20_input_dir=args.r20_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
