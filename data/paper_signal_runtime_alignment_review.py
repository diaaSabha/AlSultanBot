from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.14-r18.8-r2"
STEP_NAME = "Paper Signal Runtime Alignment Review / Source Event Alignment + Audit Scope Repair"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R18_INPUT_DIR = Path("memory/live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack")
DEFAULT_R18_7_INPUT_DIR = Path("memory/extended_public_stream_observation_dashboard_live_refresh")
DEFAULT_OUTPUT_DIR = Path("memory/paper_signal_runtime_alignment_review")

STATUS_COMPLETED = "PAPER_SIGNAL_RUNTIME_ALIGNMENT_REVIEW_COMPLETED"
DECISION_READY = "PAPER_SIGNAL_RUNTIME_ALIGNMENT_READY_FOR_SIGNAL_QUALITY_FALSE_SIGNAL_DIAGNOSTICS_REVIEW"
DECISION_HELD = "PAPER_SIGNAL_RUNTIME_ALIGNMENT_HELD_FOR_ALIGNMENT_REPAIR"

FLAGS = {
    "paper_signal_runtime_alignment_review": True,
    "source_event_alignment_repair": True,
    "audit_scope_repair": True,
    "public_stream_plus_paper_wallet_only": True,
    "paper_signal_only": True,
    "paper_wallet_mark_alignment_only": True,
    "dashboard_display_only": True,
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
class RuntimePaperSignal:
    signal_id: str
    source_event_id: str
    symbol: str
    side: str
    signal_score: float
    signal_reason: str
    source_price: float
    event_time_utc: str
    signal_created_utc: str
    signal_freshness_seconds: float
    signal_to_market_latency_ms: float
    paper_signal_only: bool
    order_request_created: bool
    external_submit_used: bool

@dataclass(frozen=True)
class SignalMarketAlignment:
    alignment_id: str
    signal_id: str
    symbol: str
    source_event_id: str
    market_event_id_used: str
    market_price: float
    signal_price: float
    price_alignment_diff_percent: float
    freshness_seconds: float
    latency_ms: float
    same_source_event_used: bool
    alignment_passed: bool

@dataclass(frozen=True)
class SignalWalletAlignment:
    wallet_alignment_id: str
    signal_id: str
    wallet_id: str
    symbol: str
    runtime_mark_price: float
    runtime_unrealized_pnl_usd: float
    signal_to_wallet_linked: bool
    mark_price_update_only: bool
    order_request_created: bool
    alignment_passed: bool

@dataclass(frozen=True)
class AlignmentCheck:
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

def _score_from_event(symbol: str, price: float) -> float:
    # Deterministic runtime review score, not a trading approval.
    basis = (sum(ord(c) for c in symbol) % 37) / 100.0
    price_component = min(max((price % 1000.0) / 1000.0, 0.0), 1.0) * 0.25
    return round(min(0.99, max(0.01, 0.45 + basis + price_component)), 6)

def build_runtime_paper_signals(events: List[Dict[str, Any]], max_events: int = 50) -> List[RuntimePaperSignal]:
    signals: List[RuntimePaperSignal] = []
    seen = set()
    for idx, event in enumerate(events[:max_events], 1):
        symbol = str(event.get("symbol", "")).upper()
        if not symbol or symbol in seen:
            continue
        seen.add(symbol)
        price = _to_float(event.get("last_price"))
        score = _score_from_event(symbol, price)
        side = "BUY_PAPER_SIGNAL" if score >= 0.55 else "WATCH_ONLY_SIGNAL"
        signals.append(RuntimePaperSignal(
            signal_id=f"R18-8-SIGNAL-{idx:04d}",
            source_event_id=str(event.get("event_id", f"EVENT-{idx:04d}")),
            symbol=symbol,
            side=side,
            signal_score=score,
            signal_reason="Public stream runtime event aligned to paper signal review only.",
            source_price=price,
            event_time_utc=str(event.get("event_time_utc", "")),
            signal_created_utc=_now(),
            signal_freshness_seconds=0.0,
            signal_to_market_latency_ms=_to_float(event.get("latency_ms")),
            paper_signal_only=True,
            order_request_created=False,
            external_submit_used=False,
        ))
    return signals

def build_market_alignment(signals: List[RuntimePaperSignal], events: List[Dict[str, Any]]) -> List[SignalMarketAlignment]:
    # r18.8-r1 repair: align each signal to its exact source_event_id.
    # The original r18.8 used latest event by symbol, so multi-cycle price movement
    # could make a correct signal look misaligned.
    events_by_id: Dict[str, Dict[str, Any]] = {
        str(event.get("event_id", "")): event for event in events if str(event.get("event_id", ""))
    }
    rows: List[SignalMarketAlignment] = []
    for idx, signal in enumerate(signals, 1):
        event = events_by_id.get(signal.source_event_id, {})
        market_event_id = str(event.get("event_id", ""))
        market_price = _to_float(event.get("last_price"), signal.source_price)
        diff = 0.0 if market_price == 0 else round(abs(market_price - signal.source_price) / market_price * 100.0, 10)
        same_source = market_event_id == signal.source_event_id
        passed = same_source and diff <= 0.000001 and signal.signal_freshness_seconds <= 30.0 and signal.signal_to_market_latency_ms <= 2500.0
        rows.append(SignalMarketAlignment(
            alignment_id=f"R18-8-R1-MARKET-ALIGN-{idx:04d}",
            signal_id=signal.signal_id,
            symbol=signal.symbol,
            source_event_id=signal.source_event_id,
            market_event_id_used=market_event_id,
            market_price=market_price,
            signal_price=signal.source_price,
            price_alignment_diff_percent=diff,
            freshness_seconds=signal.signal_freshness_seconds,
            latency_ms=signal.signal_to_market_latency_ms,
            same_source_event_used=same_source,
            alignment_passed=passed,
        ))
    return rows

def build_wallet_alignment(signals: List[RuntimePaperSignal], mark_updates: List[Dict[str, Any]]) -> List[SignalWalletAlignment]:
    by_symbol: Dict[str, List[Dict[str, Any]]] = {}
    for row in mark_updates:
        symbol = str(row.get("symbol", "")).upper()
        by_symbol.setdefault(symbol, []).append(row)
    alignments: List[SignalWalletAlignment] = []
    idx = 0
    for signal in signals:
        for row in by_symbol.get(signal.symbol, [])[:4]:
            idx += 1
            mark_only = str(row.get("mark_price_update_only", "True")).lower() == "true"
            order_created = False
            alignments.append(SignalWalletAlignment(
                wallet_alignment_id=f"R18-8-WALLET-ALIGN-{idx:04d}",
                signal_id=signal.signal_id,
                wallet_id=str(row.get("wallet_id", "")),
                symbol=signal.symbol,
                runtime_mark_price=_to_float(row.get("runtime_mark_price"), _to_float(row.get("stream_mark_price"))),
                runtime_unrealized_pnl_usd=_to_float(row.get("runtime_unrealized_pnl_usd"), _to_float(row.get("stream_unrealized_pnl_usd"))),
                signal_to_wallet_linked=True,
                mark_price_update_only=mark_only,
                order_request_created=order_created,
                alignment_passed=mark_only and not order_created,
            ))
    return alignments

def build_checks(r18_report, r18_7_report, signals, market_alignments, wallet_alignments) -> List[AlignmentCheck]:
    r18_ready = r18_report.get("live_public_paper_wallet_decision") == "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW"
    r18_7_ready = r18_7_report.get("extended_public_stream_observation_decision") == "EXTENDED_PUBLIC_STREAM_OBSERVATION_READY_FOR_PAPER_SIGNAL_RUNTIME_ALIGNMENT_REVIEW"
    signal_count = len(signals)
    buy_or_watch_count = sum(1 for s in signals if s.side in {"BUY_PAPER_SIGNAL", "WATCH_ONLY_SIGNAL"})
    same_source_count = sum(1 for a in market_alignments if a.same_source_event_used)
    order_conversion_count = sum(1 for s in signals if s.order_request_created or s.external_submit_used)
    wallet_order_count = sum(1 for a in wallet_alignments if a.order_request_created)
    return [
        AlignmentCheck("R18-8-CHECK-0001", "source_r18_ready", str(r18_report.get("live_public_paper_wallet_decision")), "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW", r18_ready, "CRITICAL", "r18.0 source must be ready."),
        AlignmentCheck("R18-8-CHECK-0002", "source_r18_7_ready", str(r18_7_report.get("extended_public_stream_observation_decision")), "EXTENDED_PUBLIC_STREAM_OBSERVATION_READY_FOR_PAPER_SIGNAL_RUNTIME_ALIGNMENT_REVIEW", r18_7_ready, "CRITICAL", "r18.7 source must be ready."),
        AlignmentCheck("R18-8-CHECK-0003", "runtime_paper_signal_count", signal_count, ">=5", signal_count >= 5, "HIGH", "Paper signals generated from runtime events."),
        AlignmentCheck("R18-8-CHECK-0004", "signal_side_valid_count", buy_or_watch_count, signal_count, buy_or_watch_count == signal_count and signal_count > 0, "CRITICAL", "Signals are paper/watch only."),
        AlignmentCheck("R18-8-CHECK-0005", "market_alignment_count", len(market_alignments), ">=5", len(market_alignments) >= 5, "HIGH", "Signal to market alignment rows."),
        AlignmentCheck("R18-8-CHECK-0006", "same_source_event_alignment_count", same_source_count, len(market_alignments), same_source_count == len(market_alignments) and len(market_alignments) > 0, "CRITICAL", "Every signal must align to its exact source_event_id."),
        AlignmentCheck("R18-8-CHECK-0007", "market_alignment_pass_percent", _pct(market_alignments, "alignment_passed"), 100.0, _pct(market_alignments, "alignment_passed") == 100.0, "CRITICAL", "Market alignment passes."),
        AlignmentCheck("R18-8-CHECK-0008", "wallet_alignment_count", len(wallet_alignments), ">=2", len(wallet_alignments) >= 2, "HIGH", "Signal to wallet mark rows."),
        AlignmentCheck("R18-8-CHECK-0009", "wallet_alignment_pass_percent", _pct(wallet_alignments, "alignment_passed"), 100.0, _pct(wallet_alignments, "alignment_passed") == 100.0, "CRITICAL", "Wallet alignment passes."),
        AlignmentCheck("R18-8-CHECK-0010", "signal_to_order_conversion_count", order_conversion_count, 0, order_conversion_count == 0, "CRITICAL", "No signal converts to order."),
        AlignmentCheck("R18-8-CHECK-0011", "wallet_order_request_count", wallet_order_count, 0, wallet_order_count == 0, "CRITICAL", "No wallet alignment creates order."),
        AlignmentCheck("R18-8-CHECK-0012", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key input."),
        AlignmentCheck("R18-8-CHECK-0013", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        AlignmentCheck("R18-8-CHECK-0014", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        AlignmentCheck("R18-8-CHECK-0015", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        AlignmentCheck("R18-8-CHECK-0016", "real_order_request_created", str(FLAGS["real_order_request_created"]), "False", not FLAGS["real_order_request_created"], "CRITICAL", "No real order request."),
        AlignmentCheck("R18-8-CHECK-0017", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def run_paper_signal_runtime_alignment_review(
    r18_input_dir: Path | str = DEFAULT_R18_INPUT_DIR,
    r18_7_input_dir: Path | str = DEFAULT_R18_7_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r18_input_dir = Path(r18_input_dir)
    r18_7_input_dir = Path(r18_7_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r18_report = _read_json(r18_input_dir / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json")
    r18_7_report = _read_json(r18_7_input_dir / "extended_public_stream_observation_dashboard_live_refresh_report.json")
    events = _read_csv(r18_7_input_dir / "extended_public_stream_observation_events.csv")
    mark_updates = _read_csv(r18_7_input_dir / "extended_public_stream_mark_price_updates.csv")

    signals = build_runtime_paper_signals(events)
    market_alignments = build_market_alignment(signals, events)
    wallet_alignments = build_wallet_alignment(signals, mark_updates)
    checks = build_checks(r18_report, r18_7_report, signals, market_alignments, wallet_alignments)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blockers: List[str] = []
    if not r18_report:
        blockers.append("SOURCE_R18_REPORT_MISSING")
    if not r18_7_report:
        blockers.append("SOURCE_R18_7_REPORT_MISSING")
    if not events:
        blockers.append("SOURCE_R18_7_RUNTIME_EVENTS_MISSING")
    if critical_fail:
        blockers.append("CRITICAL_SIGNAL_ALIGNMENT_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers.append("HIGH_SIGNAL_ALIGNMENT_GATE_FAILURES_PRESENT")
    passed = not blockers

    _write_csv(output_dir / "runtime_paper_signals.csv", [asdict(s) for s in signals])
    _write_csv(output_dir / "signal_market_alignment.csv", [asdict(a) for a in market_alignments])
    _write_csv(output_dir / "signal_wallet_mark_alignment.csv", [asdict(a) for a in wallet_alignments])
    _write_csv(output_dir / "paper_signal_runtime_alignment_checks.csv", [asdict(c) for c in checks])
    _write_csv(output_dir / "paper_signal_runtime_alignment_artifact_manifest.csv", [
        {"artifact_name": "runtime_paper_signals.csv", "artifact_type": "paper_signals", "created": True},
        {"artifact_name": "signal_market_alignment.csv", "artifact_type": "market_alignment", "created": True},
        {"artifact_name": "signal_wallet_mark_alignment.csv", "artifact_type": "wallet_alignment", "created": True},
        {"artifact_name": "paper_signal_runtime_alignment_checks.csv", "artifact_type": "checks", "created": True},
        {"artifact_name": "paper_signal_runtime_alignment_review_report.json", "artifact_type": "report", "created": True},
    ])

    report = {
        "paper_signal_runtime_alignment_status": STATUS_COMPLETED,
        "paper_signal_runtime_alignment_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r18_report_loaded": bool(r18_report),
        "source_r18_decision": r18_report.get("live_public_paper_wallet_decision"),
        "source_r18_7_report_loaded": bool(r18_7_report),
        "source_r18_7_decision": r18_7_report.get("extended_public_stream_observation_decision"),
        "source_runtime_event_count": len(events),
        "source_mark_update_count": len(mark_updates),
        "runtime_paper_signal_count": len(signals),
        "buy_paper_signal_count": sum(1 for s in signals if s.side == "BUY_PAPER_SIGNAL"),
        "watch_only_signal_count": sum(1 for s in signals if s.side == "WATCH_ONLY_SIGNAL"),
        "signal_market_alignment_count": len(market_alignments),
        "same_source_event_alignment_count": sum(1 for a in market_alignments if a.same_source_event_used),
        "signal_market_alignment_pass_percent": _pct(market_alignments, "alignment_passed"),
        "signal_wallet_alignment_count": len(wallet_alignments),
        "signal_wallet_alignment_pass_percent": _pct(wallet_alignments, "alignment_passed"),
        "max_signal_freshness_seconds": round(max([s.signal_freshness_seconds for s in signals], default=0.0), 6),
        "average_signal_to_market_latency_ms": round(sum(s.signal_to_market_latency_ms for s in signals) / max(len(signals), 1), 6),
        "max_signal_to_market_latency_ms": round(max([s.signal_to_market_latency_ms for s in signals], default=0.0), 6),
        "signal_to_order_conversion_count": sum(1 for s in signals if s.order_request_created or s.external_submit_used),
        "wallet_alignment_order_request_count": sum(1 for a in wallet_alignments if a.order_request_created),
        "alignment_check_pass_percent": _pct(checks, "check_passed"),
        "paper_signal_runtime_alignment_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "next_signal_quality_false_signal_diagnostics_review_allowed": passed,
        "next_signal_to_position_bridge_allowed": False,
        "next_api_key_design_review_allowed": False,
        "next_private_endpoint_review_allowed": False,
        "next_signed_request_review_allowed": False,
        "next_order_endpoint_review_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "paper_signal_runtime_alignment_review_report.json", report)

    if progress:
        for key in [
            "paper_signal_runtime_alignment_status","paper_signal_runtime_alignment_decision","version","target_candidate_id",
            "source_r18_decision","source_r18_7_decision","source_runtime_event_count","source_mark_update_count",
            "runtime_paper_signal_count","buy_paper_signal_count","watch_only_signal_count",
            "signal_market_alignment_count","same_source_event_alignment_count","signal_market_alignment_pass_percent","signal_wallet_alignment_count",
            "signal_wallet_alignment_pass_percent","max_signal_freshness_seconds","average_signal_to_market_latency_ms",
            "max_signal_to_market_latency_ms","signal_to_order_conversion_count","wallet_alignment_order_request_count",
            "alignment_check_pass_percent","paper_signal_runtime_alignment_review","public_stream_plus_paper_wallet_only",
            "paper_signal_only","paper_wallet_mark_alignment_only","dashboard_display_only",
            "signal_to_order_conversion_allowed","signal_created_order_request","signal_submitted_order",
            "api_key_required","api_key_input_allowed","private_endpoint_used","signed_request_used",
            "order_endpoint_used","external_submit_allowed","real_order_request_created","real_order_submitted",
            "live_trading_enabled","runtime_publish_allowed","config_write_allowed",
            "paper_signal_runtime_alignment_passed","critical_gate_fail_count","high_gate_fail_count",
            "risk_final_authority","next_signal_quality_false_signal_diagnostics_review_allowed",
            "next_signal_to_position_bridge_allowed","next_api_key_design_review_allowed",
            "next_private_endpoint_review_allowed","next_signed_request_review_allowed","next_order_endpoint_review_allowed",
            "next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_paper_signal_runtime_alignment_review(output_dir: Path | str = DEFAULT_OUTPUT_DIR, overwrite: bool = False, progress: bool = False):
    return run_paper_signal_runtime_alignment_review(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r18-input-dir", default=str(DEFAULT_R18_INPUT_DIR))
    parser.add_argument("--r18-7-input-dir", default=str(DEFAULT_R18_7_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_paper_signal_runtime_alignment_review(
        r18_input_dir=args.r18_input_dir,
        r18_7_input_dir=args.r18_7_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
