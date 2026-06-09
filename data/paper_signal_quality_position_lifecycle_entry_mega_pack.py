from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.15-r19.0"
STEP_NAME = "Paper Signal Quality + Signal-to-Position + Paper Lifecycle Entry Mega-Pack"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R18_INPUT_DIR = Path("memory/live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack")
DEFAULT_R18_8_INPUT_DIR = Path("memory/paper_signal_runtime_alignment_review")
DEFAULT_OUTPUT_DIR = Path("memory/paper_signal_quality_position_lifecycle_entry_mega_pack")

STATUS_COMPLETED = "PAPER_SIGNAL_QUALITY_POSITION_LIFECYCLE_ENTRY_MEGA_PACK_COMPLETED"
DECISION_READY = "PAPER_SIGNAL_QUALITY_POSITION_LIFECYCLE_ENTRY_READY_FOR_POSITION_RUNTIME_EXIT_MEGA_PACK_REVIEW"
DECISION_HELD = "PAPER_SIGNAL_QUALITY_POSITION_LIFECYCLE_ENTRY_HELD_FOR_REPAIR"

FLAGS = {
    "paper_signal_quality_diagnostics": True,
    "false_signal_diagnostics": True,
    "signal_decay_review": True,
    "signal_to_internal_paper_position_bridge": True,
    "paper_lifecycle_entry_only": True,
    "paper_position_open_ledger_created": True,
    "wallet_exposure_update_created": True,
    "public_stream_plus_paper_wallet_only": True,
    "paper_position_internal_only": True,
    "signal_to_order_conversion_allowed": False,
    "signal_created_order_request": False,
    "signal_submitted_order": False,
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
class SignalQualityDiagnostic:
    diagnostic_id: str
    signal_id: str
    symbol: str
    side: str
    signal_score: float
    freshness_seconds: float
    latency_ms: float
    market_alignment_passed: bool
    wallet_alignment_linked: bool
    false_signal_risk_score: float
    decay_risk_score: float
    quality_bucket: str
    position_candidate: bool
    diagnostic_passed: bool

@dataclass(frozen=True)
class FalseSignalDiagnostic:
    false_signal_id: str
    signal_id: str
    symbol: str
    signal_score: float
    latency_ms: float
    freshness_seconds: float
    market_alignment_ok: bool
    wallet_alignment_ok: bool
    false_signal_reason: str
    false_signal_flagged: bool

@dataclass(frozen=True)
class PaperPositionIntent:
    intent_id: str
    signal_id: str
    symbol: str
    side: str
    entry_price: float
    signal_score: float
    quality_bucket: str
    target_wallet_id: str
    intended_notional_usd: float
    intended_quantity: float
    position_candidate: bool
    risk_engine_final_authority: bool
    order_request_created: bool
    external_submit_used: bool

@dataclass(frozen=True)
class PaperPositionOpen:
    position_id: str
    intent_id: str
    signal_id: str
    wallet_id: str
    symbol: str
    side: str
    entry_price: float
    paper_quantity: float
    paper_notional_usd: float
    opened_utc: str
    position_status: str
    internal_paper_position_only: bool
    order_request_created: bool
    real_order_submitted: bool

@dataclass(frozen=True)
class WalletExposureUpdate:
    exposure_update_id: str
    wallet_id: str
    initial_virtual_balance_usd: float
    open_position_count: int
    used_notional_usd: float
    remaining_virtual_cash_usd: float
    exposure_utilization_percent: float
    max_exposure_cap_usd: float
    exposure_cap_passed: bool
    wallet_update_only: bool
    external_submit_used: bool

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

def _boolish(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes", "pass", "passed"}

def _quality_bucket(score: float, false_risk: float, decay_risk: float, latency: float) -> str:
    if score >= 0.78 and false_risk <= 0.2 and decay_risk <= 0.2 and latency <= 800:
        return "A_PAPER_CANDIDATE"
    if score >= 0.64 and false_risk <= 0.35 and decay_risk <= 0.35 and latency <= 1500:
        return "B_PAPER_CANDIDATE"
    if score >= 0.55 and false_risk <= 0.5 and latency <= 2500:
        return "C_WATCH_MICRO_PAPER"
    return "WATCH_ONLY_REJECT_POSITION"

def build_signal_quality(signals: List[Dict[str, Any]], market_alignments: List[Dict[str, Any]], wallet_alignments: List[Dict[str, Any]]) -> List[SignalQualityDiagnostic]:
    market_by_signal = {str(row.get("signal_id", "")): row for row in market_alignments}
    wallet_signal_ids = {str(row.get("signal_id", "")) for row in wallet_alignments if _boolish(row.get("alignment_passed"))}
    rows: List[SignalQualityDiagnostic] = []
    for idx, signal in enumerate(signals, 1):
        signal_id = str(signal.get("signal_id", ""))
        score = _to_float(signal.get("signal_score"))
        freshness = _to_float(signal.get("signal_freshness_seconds"))
        latency = _to_float(signal.get("signal_to_market_latency_ms"))
        market_ok = _boolish(market_by_signal.get(signal_id, {}).get("alignment_passed"))
        wallet_ok = signal_id in wallet_signal_ids
        false_risk = round((0 if market_ok else 0.45) + (0 if wallet_ok else 0.25) + min(latency / 5000.0, 0.3) + (0.2 if score < 0.55 else 0.0), 6)
        decay_risk = round(min(freshness / 120.0, 0.7) + min(latency / 10000.0, 0.25), 6)
        bucket = _quality_bucket(score, false_risk, decay_risk, latency)
        candidate = bucket in {"A_PAPER_CANDIDATE", "B_PAPER_CANDIDATE", "C_WATCH_MICRO_PAPER"}
        rows.append(SignalQualityDiagnostic(
            diagnostic_id=f"R19-0-QUALITY-{idx:04d}",
            signal_id=signal_id,
            symbol=str(signal.get("symbol", "")).upper(),
            side=str(signal.get("side", "")),
            signal_score=score,
            freshness_seconds=freshness,
            latency_ms=latency,
            market_alignment_passed=market_ok,
            wallet_alignment_linked=wallet_ok,
            false_signal_risk_score=false_risk,
            decay_risk_score=decay_risk,
            quality_bucket=bucket,
            position_candidate=candidate,
            diagnostic_passed=market_ok and freshness <= 30.0 and latency <= 2500.0,
        ))
    return rows

def build_false_signal_diagnostics(quality_rows: List[SignalQualityDiagnostic]) -> List[FalseSignalDiagnostic]:
    rows: List[FalseSignalDiagnostic] = []
    for idx, q in enumerate(quality_rows, 1):
        reason = "OK"
        flagged = False
        if not q.market_alignment_passed:
            reason = "MARKET_ALIGNMENT_FAILED"
            flagged = True
        elif q.latency_ms > 2500:
            reason = "SIGNAL_LATENCY_TOO_HIGH"
            flagged = True
        elif q.freshness_seconds > 30:
            reason = "SIGNAL_STALE"
            flagged = True
        elif q.false_signal_risk_score > 0.5:
            reason = "FALSE_SIGNAL_RISK_TOO_HIGH"
            flagged = True
        rows.append(FalseSignalDiagnostic(
            false_signal_id=f"R19-0-FALSE-{idx:04d}",
            signal_id=q.signal_id,
            symbol=q.symbol,
            signal_score=q.signal_score,
            latency_ms=q.latency_ms,
            freshness_seconds=q.freshness_seconds,
            market_alignment_ok=q.market_alignment_passed,
            wallet_alignment_ok=q.wallet_alignment_linked,
            false_signal_reason=reason,
            false_signal_flagged=flagged,
        ))
    return rows

def build_position_intents(quality_rows: List[SignalQualityDiagnostic], max_positions: int = 3) -> List[PaperPositionIntent]:
    candidates = [q for q in quality_rows if q.position_candidate and q.side == "BUY_PAPER_SIGNAL"]
    candidates.sort(key=lambda q: (q.quality_bucket, -q.signal_score))
    rows: List[PaperPositionIntent] = []
    for idx, q in enumerate(candidates[:max_positions], 1):
        if q.quality_bucket == "A_PAPER_CANDIDATE":
            notional = 125.0
        elif q.quality_bucket == "B_PAPER_CANDIDATE":
            notional = 100.0
        else:
            notional = 50.0
        entry_price = 1.0  # replaced below using source_price from signals in orchestrator merge
        rows.append(PaperPositionIntent(
            intent_id=f"R19-0-INTENT-{idx:04d}",
            signal_id=q.signal_id,
            symbol=q.symbol,
            side="LONG_PAPER",
            entry_price=entry_price,
            signal_score=q.signal_score,
            quality_bucket=q.quality_bucket,
            target_wallet_id="R19-0-VIRTUAL-WALLET-001000",
            intended_notional_usd=notional,
            intended_quantity=0.0,
            position_candidate=True,
            risk_engine_final_authority=True,
            order_request_created=False,
            external_submit_used=False,
        ))
    return rows

def enrich_position_intents(intents: List[PaperPositionIntent], signals: List[Dict[str, Any]]) -> List[PaperPositionIntent]:
    by_id = {str(s.get("signal_id", "")): s for s in signals}
    enriched: List[PaperPositionIntent] = []
    for intent in intents:
        signal = by_id.get(intent.signal_id, {})
        entry = _to_float(signal.get("source_price"), 1.0)
        qty = round(intent.intended_notional_usd / max(entry, 1e-9), 12)
        enriched.append(PaperPositionIntent(
            intent_id=intent.intent_id,
            signal_id=intent.signal_id,
            symbol=intent.symbol,
            side=intent.side,
            entry_price=entry,
            signal_score=intent.signal_score,
            quality_bucket=intent.quality_bucket,
            target_wallet_id=intent.target_wallet_id,
            intended_notional_usd=intent.intended_notional_usd,
            intended_quantity=qty,
            position_candidate=intent.position_candidate,
            risk_engine_final_authority=True,
            order_request_created=False,
            external_submit_used=False,
        ))
    return enriched

def build_open_positions(intents: List[PaperPositionIntent]) -> List[PaperPositionOpen]:
    rows: List[PaperPositionOpen] = []
    for idx, intent in enumerate(intents, 1):
        rows.append(PaperPositionOpen(
            position_id=f"R19-0-POSITION-{idx:04d}",
            intent_id=intent.intent_id,
            signal_id=intent.signal_id,
            wallet_id=intent.target_wallet_id,
            symbol=intent.symbol,
            side=intent.side,
            entry_price=intent.entry_price,
            paper_quantity=intent.intended_quantity,
            paper_notional_usd=intent.intended_notional_usd,
            opened_utc=_now(),
            position_status="OPEN_PAPER_INTERNAL",
            internal_paper_position_only=True,
            order_request_created=False,
            real_order_submitted=False,
        ))
    return rows

def build_wallet_exposure_updates(positions: List[PaperPositionOpen]) -> List[WalletExposureUpdate]:
    by_wallet: Dict[str, List[PaperPositionOpen]] = {}
    for pos in positions:
        by_wallet.setdefault(pos.wallet_id, []).append(pos)
    rows: List[WalletExposureUpdate] = []
    for idx, (wallet_id, wallet_positions) in enumerate(sorted(by_wallet.items()), 1):
        initial = 1000.0 if wallet_id.endswith("001000") else 10000.0
        used = round(sum(p.paper_notional_usd for p in wallet_positions), 8)
        cap = initial * 0.35
        rows.append(WalletExposureUpdate(
            exposure_update_id=f"R19-0-WALLET-EXPOSURE-{idx:04d}",
            wallet_id=wallet_id,
            initial_virtual_balance_usd=initial,
            open_position_count=len(wallet_positions),
            used_notional_usd=used,
            remaining_virtual_cash_usd=round(initial - used, 8),
            exposure_utilization_percent=round(used / max(initial, 1e-9) * 100.0, 10),
            max_exposure_cap_usd=cap,
            exposure_cap_passed=used <= cap,
            wallet_update_only=True,
            external_submit_used=False,
        ))
    if not rows:
        rows.append(WalletExposureUpdate(
            exposure_update_id="R19-0-WALLET-EXPOSURE-0000",
            wallet_id="R19-0-VIRTUAL-WALLET-001000",
            initial_virtual_balance_usd=1000.0,
            open_position_count=0,
            used_notional_usd=0.0,
            remaining_virtual_cash_usd=1000.0,
            exposure_utilization_percent=0.0,
            max_exposure_cap_usd=350.0,
            exposure_cap_passed=True,
            wallet_update_only=True,
            external_submit_used=False,
        ))
    return rows

def build_checks(r18_report, r18_8_report, quality, false_diag, intents, positions, wallet_updates) -> List[MegaCheck]:
    r18_ready = r18_report.get("live_public_paper_wallet_decision") == "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW"
    r18_8_ready = r18_8_report.get("paper_signal_runtime_alignment_decision") == "PAPER_SIGNAL_RUNTIME_ALIGNMENT_READY_FOR_SIGNAL_QUALITY_FALSE_SIGNAL_DIAGNOSTICS_REVIEW"
    return [
        MegaCheck("R19-0-CHECK-0001", "source_r18_ready", str(r18_report.get("live_public_paper_wallet_decision")), "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW", r18_ready, "CRITICAL", "r18 source must be ready."),
        MegaCheck("R19-0-CHECK-0002", "source_r18_8_ready", str(r18_8_report.get("paper_signal_runtime_alignment_decision")), "PAPER_SIGNAL_RUNTIME_ALIGNMENT_READY_FOR_SIGNAL_QUALITY_FALSE_SIGNAL_DIAGNOSTICS_REVIEW", r18_8_ready, "CRITICAL", "r18.8 r2 must be ready."),
        MegaCheck("R19-0-CHECK-0003", "signal_quality_rows", len(quality), ">=5", len(quality) >= 5, "HIGH", "Quality diagnostics created."),
        MegaCheck("R19-0-CHECK-0004", "quality_diagnostic_pass_percent", _pct(quality, "diagnostic_passed"), 100.0, _pct(quality, "diagnostic_passed") == 100.0, "CRITICAL", "All paper signals pass freshness/latency/alignment."),
        MegaCheck("R19-0-CHECK-0005", "false_signal_flagged_count", sum(1 for row in false_diag if row.false_signal_flagged), 0, sum(1 for row in false_diag if row.false_signal_flagged) == 0, "CRITICAL", "No false signal flags in entry candidates."),
        MegaCheck("R19-0-CHECK-0006", "position_intent_count", len(intents), ">=1", len(intents) >= 1, "HIGH", "At least one internal paper position intent."),
        MegaCheck("R19-0-CHECK-0007", "open_paper_position_count", len(positions), ">=1", len(positions) >= 1, "HIGH", "Internal paper position entry created."),
        MegaCheck("R19-0-CHECK-0008", "position_order_request_count", sum(1 for p in positions if p.order_request_created or p.real_order_submitted), 0, sum(1 for p in positions if p.order_request_created or p.real_order_submitted) == 0, "CRITICAL", "No real/order request from paper positions."),
        MegaCheck("R19-0-CHECK-0009", "wallet_exposure_cap_pass_percent", _pct(wallet_updates, "exposure_cap_passed"), 100.0, _pct(wallet_updates, "exposure_cap_passed") == 100.0, "CRITICAL", "Wallet exposure stays inside cap."),
        MegaCheck("R19-0-CHECK-0010", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key input."),
        MegaCheck("R19-0-CHECK-0011", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        MegaCheck("R19-0-CHECK-0012", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        MegaCheck("R19-0-CHECK-0013", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        MegaCheck("R19-0-CHECK-0014", "external_submit_allowed", str(FLAGS["external_submit_allowed"]), "False", not FLAGS["external_submit_allowed"], "CRITICAL", "No external submit."),
        MegaCheck("R19-0-CHECK-0015", "real_order_request_created", str(FLAGS["real_order_request_created"]), "False", not FLAGS["real_order_request_created"], "CRITICAL", "No real order request."),
        MegaCheck("R19-0-CHECK-0016", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def run_paper_signal_quality_position_lifecycle_entry_mega_pack(
    r18_input_dir: Path | str = DEFAULT_R18_INPUT_DIR,
    r18_8_input_dir: Path | str = DEFAULT_R18_8_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r18_input_dir = Path(r18_input_dir)
    r18_8_input_dir = Path(r18_8_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r18_report = _read_json(r18_input_dir / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json")
    r18_8_report = _read_json(r18_8_input_dir / "paper_signal_runtime_alignment_review_report.json")
    signals = _read_csv(r18_8_input_dir / "runtime_paper_signals.csv")
    market_alignments = _read_csv(r18_8_input_dir / "signal_market_alignment.csv")
    wallet_alignments = _read_csv(r18_8_input_dir / "signal_wallet_mark_alignment.csv")

    quality = build_signal_quality(signals, market_alignments, wallet_alignments)
    false_diag = build_false_signal_diagnostics(quality)
    intents = enrich_position_intents(build_position_intents(quality), signals)
    positions = build_open_positions(intents)
    wallet_updates = build_wallet_exposure_updates(positions)
    checks = build_checks(r18_report, r18_8_report, quality, false_diag, intents, positions, wallet_updates)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blockers: List[str] = []
    if not r18_report:
        blockers.append("SOURCE_R18_REPORT_MISSING")
    if not r18_8_report:
        blockers.append("SOURCE_R18_8_REPORT_MISSING")
    if not signals:
        blockers.append("SOURCE_R18_8_RUNTIME_PAPER_SIGNALS_MISSING")
    if critical_fail:
        blockers.append("CRITICAL_R19_0_MEGA_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers.append("HIGH_R19_0_MEGA_GATE_FAILURES_PRESENT")
    passed = not blockers

    _write_csv(output_dir / "paper_signal_quality_diagnostics.csv", [asdict(row) for row in quality])
    _write_csv(output_dir / "false_signal_diagnostics.csv", [asdict(row) for row in false_diag])
    _write_csv(output_dir / "paper_position_intents.csv", [asdict(row) for row in intents])
    _write_csv(output_dir / "paper_position_open_ledger.csv", [asdict(row) for row in positions])
    _write_csv(output_dir / "paper_wallet_exposure_updates.csv", [asdict(row) for row in wallet_updates])
    _write_csv(output_dir / "paper_lifecycle_entry_checks.csv", [asdict(row) for row in checks])
    _write_csv(output_dir / "r19_0_artifact_manifest.csv", [
        {"artifact_name": "paper_signal_quality_diagnostics.csv", "artifact_type": "signal_quality", "created": True},
        {"artifact_name": "false_signal_diagnostics.csv", "artifact_type": "false_signal_diagnostics", "created": True},
        {"artifact_name": "paper_position_intents.csv", "artifact_type": "position_intents", "created": True},
        {"artifact_name": "paper_position_open_ledger.csv", "artifact_type": "open_position_ledger", "created": True},
        {"artifact_name": "paper_wallet_exposure_updates.csv", "artifact_type": "wallet_exposure", "created": True},
        {"artifact_name": "paper_lifecycle_entry_checks.csv", "artifact_type": "checks", "created": True},
        {"artifact_name": "paper_signal_quality_position_lifecycle_entry_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "paper_signal_quality_position_lifecycle_status": STATUS_COMPLETED,
        "paper_signal_quality_position_lifecycle_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r18_report_loaded": bool(r18_report),
        "source_r18_decision": r18_report.get("live_public_paper_wallet_decision"),
        "source_r18_8_report_loaded": bool(r18_8_report),
        "source_r18_8_decision": r18_8_report.get("paper_signal_runtime_alignment_decision"),
        "source_runtime_paper_signal_count": len(signals),
        "signal_quality_diagnostic_count": len(quality),
        "quality_diagnostic_pass_percent": _pct(quality, "diagnostic_passed"),
        "false_signal_diagnostic_count": len(false_diag),
        "false_signal_flagged_count": sum(1 for row in false_diag if row.false_signal_flagged),
        "position_candidate_count": sum(1 for row in quality if row.position_candidate),
        "paper_position_intent_count": len(intents),
        "open_paper_position_count": len(positions),
        "paper_position_total_notional_usd": round(sum(p.paper_notional_usd for p in positions), 8),
        "wallet_exposure_update_count": len(wallet_updates),
        "wallet_exposure_cap_pass_percent": _pct(wallet_updates, "exposure_cap_passed"),
        "position_order_request_count": sum(1 for p in positions if p.order_request_created),
        "position_real_order_submitted_count": sum(1 for p in positions if p.real_order_submitted),
        "intent_external_submit_count": sum(1 for row in intents if row.external_submit_used),
        "mega_check_pass_percent": _pct(checks, "check_passed"),
        "paper_signal_quality_position_lifecycle_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "next_position_runtime_monitor_dynamic_exit_mega_pack_allowed": passed,
        "next_signal_quality_repair_required": not passed,
        "next_api_key_design_review_allowed": False,
        "next_private_endpoint_review_allowed": False,
        "next_signed_request_review_allowed": False,
        "next_order_endpoint_review_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "paper_signal_quality_position_lifecycle_entry_report.json", report)

    if progress:
        for key in [
            "paper_signal_quality_position_lifecycle_status","paper_signal_quality_position_lifecycle_decision","version","target_candidate_id",
            "source_r18_decision","source_r18_8_decision","source_runtime_paper_signal_count",
            "signal_quality_diagnostic_count","quality_diagnostic_pass_percent","false_signal_diagnostic_count",
            "false_signal_flagged_count","position_candidate_count","paper_position_intent_count",
            "open_paper_position_count","paper_position_total_notional_usd","wallet_exposure_update_count",
            "wallet_exposure_cap_pass_percent","position_order_request_count","position_real_order_submitted_count",
            "intent_external_submit_count","mega_check_pass_percent","paper_signal_quality_diagnostics",
            "false_signal_diagnostics","signal_decay_review","signal_to_internal_paper_position_bridge",
            "paper_lifecycle_entry_only","paper_position_open_ledger_created","wallet_exposure_update_created",
            "public_stream_plus_paper_wallet_only","paper_position_internal_only","api_key_required","api_key_input_allowed",
            "private_endpoint_used","signed_request_used","order_endpoint_used","external_submit_allowed",
            "real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed",
            "config_write_allowed","paper_signal_quality_position_lifecycle_passed","critical_gate_fail_count",
            "high_gate_fail_count","risk_final_authority","next_position_runtime_monitor_dynamic_exit_mega_pack_allowed",
            "next_signal_quality_repair_required","next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_paper_signal_quality_position_lifecycle_entry_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_paper_signal_quality_position_lifecycle_entry_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r18-input-dir", default=str(DEFAULT_R18_INPUT_DIR))
    parser.add_argument("--r18-8-input-dir", default=str(DEFAULT_R18_8_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_paper_signal_quality_position_lifecycle_entry_mega_pack(
        r18_input_dir=args.r18_input_dir,
        r18_8_input_dir=args.r18_8_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
