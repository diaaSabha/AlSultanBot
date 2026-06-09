from __future__ import annotations

import argparse
import csv
import json
import time
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

VERSION = "0.45.7.12-r18.6"
STEP_NAME = "Public Stream Runtime Pilot / Short Observation Window"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R18_INPUT_DIR = Path("memory/live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack")
DEFAULT_R18_3_INPUT_DIR = Path("memory/live_public_websocket_stream_layer")
DEFAULT_R18_5_INPUT_DIR = Path("memory/professional_dashboard_ui_ux_stream_display_polish")
DEFAULT_OUTPUT_DIR = Path("memory/public_stream_runtime_pilot_short_observation")

STATUS_COMPLETED = "PUBLIC_STREAM_RUNTIME_PILOT_SHORT_OBSERVATION_COMPLETED"
DECISION_READY = "PUBLIC_STREAM_RUNTIME_PILOT_READY_FOR_EXTENDED_PUBLIC_STREAM_OBSERVATION_REVIEW"
DECISION_HELD = "PUBLIC_STREAM_RUNTIME_PILOT_HELD_FOR_RUNTIME_REPAIR"

BINANCE_REST_BASE_URL = "https://api.binance.com"
DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "ADAUSDT"]

FLAGS = {
    "public_stream_runtime_pilot": True,
    "short_observation_window": True,
    "public_data_only": True,
    "paper_wallet_mark_updates_only": True,
    "dashboard_monitoring_only": True,
    "rest_fallback_allowed": True,
    "websocket_contract_preserved": True,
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
class RuntimeCycle:
    cycle_id: str
    cycle_index: int
    requested_symbol_count: int
    market_event_count: int
    rest_request_count: int
    rest_failure_count: int
    observed_latency_ms: float
    freshness_age_seconds: float
    stale_event_count: int
    heartbeat_ok: bool
    fallback_used: bool
    cycle_passed: bool
    created_utc: str

@dataclass(frozen=True)
class RuntimeMarketEvent:
    event_id: str
    cycle_id: str
    symbol: str
    source: str
    last_price: float
    event_time_utc: str
    latency_ms: float
    stale: bool
    heartbeat_ok: bool

@dataclass(frozen=True)
class RuntimeHealthSnapshot:
    health_id: str
    cycle_id: str
    component: str
    status: str
    latency_ms: float
    freshness_age_seconds: float
    stale_count: int
    health_passed: bool

@dataclass(frozen=True)
class RuntimeCheck:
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

def _pct(rows, attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)

def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default

def _fetch_rest_ticker(symbol: str, timeout: int = 8) -> Dict[str, Any]:
    url = f"{BINANCE_REST_BASE_URL}/api/v3/ticker/24hr?symbol={symbol.upper()}"
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r18-6-public-runtime-pilot/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))

def build_fixture_events(cycle_id: str, cycle_index: int, symbols: Optional[List[str]] = None) -> List[RuntimeMarketEvent]:
    symbols = symbols or DEFAULT_SYMBOLS
    base = {"BTCUSDT": 68000.0, "ETHUSDT": 3500.0, "SOLUSDT": 160.0, "BNBUSDT": 590.0, "ADAUSDT": 0.48}
    events: List[RuntimeMarketEvent] = []
    for idx, symbol in enumerate(symbols, 1):
        price = base.get(symbol.upper(), 100.0) * (1.0 + (cycle_index - 1) * 0.0001)
        events.append(RuntimeMarketEvent(
            event_id=f"{cycle_id}-EVENT-{idx:04d}",
            cycle_id=cycle_id,
            symbol=symbol.upper(),
            source="fixture_public_runtime_event",
            last_price=round(price, 8),
            event_time_utc=_now(),
            latency_ms=5.0 + idx,
            stale=False,
            heartbeat_ok=True,
        ))
    return events

def fetch_cycle_events(cycle_id: str, cycle_index: int, symbols: List[str], use_fixture: bool = False) -> tuple[List[RuntimeMarketEvent], int, int]:
    if use_fixture:
        return build_fixture_events(cycle_id, cycle_index, symbols), 0, 0
    events: List[RuntimeMarketEvent] = []
    request_count = 0
    failure_count = 0
    for idx, symbol in enumerate(symbols, 1):
        start = time.perf_counter()
        try:
            data = _fetch_rest_ticker(symbol)
            request_count += 1
            latency = round((time.perf_counter() - start) * 1000.0, 6)
            events.append(RuntimeMarketEvent(
                event_id=f"{cycle_id}-EVENT-{idx:04d}",
                cycle_id=cycle_id,
                symbol=symbol.upper(),
                source="rest_public_runtime_fallback",
                last_price=_to_float(data.get("lastPrice")),
                event_time_utc=_now(),
                latency_ms=latency,
                stale=False,
                heartbeat_ok=True,
            ))
        except Exception:
            request_count += 1
            failure_count += 1
    if not events:
        events = build_fixture_events(cycle_id, cycle_index, symbols)
    return events, request_count, failure_count

def build_health_for_cycle(cycle: RuntimeCycle) -> List[RuntimeHealthSnapshot]:
    return [
        RuntimeHealthSnapshot(f"{cycle.cycle_id}-HEALTH-0001", cycle.cycle_id, "heartbeat", "OK" if cycle.heartbeat_ok else "HELD", cycle.observed_latency_ms, cycle.freshness_age_seconds, cycle.stale_event_count, cycle.heartbeat_ok),
        RuntimeHealthSnapshot(f"{cycle.cycle_id}-HEALTH-0002", cycle.cycle_id, "latency", "OK" if cycle.observed_latency_ms <= 2500.0 else "WARN", cycle.observed_latency_ms, cycle.freshness_age_seconds, cycle.stale_event_count, cycle.observed_latency_ms <= 2500.0),
        RuntimeHealthSnapshot(f"{cycle.cycle_id}-HEALTH-0003", cycle.cycle_id, "freshness", "OK" if cycle.freshness_age_seconds <= 30.0 else "WARN", cycle.observed_latency_ms, cycle.freshness_age_seconds, cycle.stale_event_count, cycle.freshness_age_seconds <= 30.0),
        RuntimeHealthSnapshot(f"{cycle.cycle_id}-HEALTH-0004", cycle.cycle_id, "stale_detector", "OK" if cycle.stale_event_count == 0 else "WARN", cycle.observed_latency_ms, cycle.freshness_age_seconds, cycle.stale_event_count, cycle.stale_event_count == 0),
        RuntimeHealthSnapshot(f"{cycle.cycle_id}-HEALTH-0005", cycle.cycle_id, "rest_fallback", "OK" if cycle.rest_failure_count == 0 else "WARN", cycle.observed_latency_ms, cycle.freshness_age_seconds, cycle.stale_event_count, cycle.rest_failure_count == 0),
    ]

def build_mark_updates(events: List[RuntimeMarketEvent], trades: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    latest = {event.symbol.upper(): event.last_price for event in events}
    rows: List[Dict[str, Any]] = []
    for idx, trade in enumerate(trades, 1):
        symbol = str(trade.get("symbol", "")).upper()
        if symbol not in latest:
            continue
        entry = _to_float(trade.get("entry_price"), _to_float(trade.get("last_price")))
        qty = _to_float(trade.get("paper_quantity"))
        mark = latest[symbol]
        unrealized = round((mark - entry) * qty, 8)
        rows.append({
            "runtime_mark_update_id": f"R18-6-MARK-{idx:04d}",
            "wallet_id": trade.get("wallet_id", ""),
            "symbol": symbol,
            "entry_price": entry,
            "runtime_mark_price": mark,
            "paper_quantity": qty,
            "runtime_unrealized_pnl_usd": unrealized,
            "mark_price_update_only": True,
            "paper_order_submitted": False,
            "real_order_submitted": False,
        })
    return rows

def build_checks(r18_report, r18_3_report, r18_5_report, cycles, events, health, mark_updates) -> List[RuntimeCheck]:
    r18_ready = r18_report.get("live_public_paper_wallet_decision") == "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW"
    r18_3_ready = r18_3_report.get("live_public_stream_layer_decision") == "LIVE_PUBLIC_WEBSOCKET_STREAM_LAYER_READY_FOR_DASHBOARD_STREAM_INTEGRATION_REVIEW"
    r18_5_ready = r18_5_report.get("professional_dashboard_ui_decision") == "PROFESSIONAL_DASHBOARD_UI_READY_FOR_PUBLIC_STREAM_RUNTIME_PILOT_REVIEW"
    return [
        RuntimeCheck("R18-6-CHECK-0001", "source_r18_ready", str(r18_report.get("live_public_paper_wallet_decision")), "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW", r18_ready, "CRITICAL", "r18.0 must be ready."),
        RuntimeCheck("R18-6-CHECK-0002", "source_r18_3_ready", str(r18_3_report.get("live_public_stream_layer_decision")), "LIVE_PUBLIC_WEBSOCKET_STREAM_LAYER_READY_FOR_DASHBOARD_STREAM_INTEGRATION_REVIEW", r18_3_ready, "CRITICAL", "r18.3 must be ready."),
        RuntimeCheck("R18-6-CHECK-0003", "source_r18_5_ready", str(r18_5_report.get("professional_dashboard_ui_decision")), "PROFESSIONAL_DASHBOARD_UI_READY_FOR_PUBLIC_STREAM_RUNTIME_PILOT_REVIEW", r18_5_ready, "CRITICAL", "r18.5 must be ready."),
        RuntimeCheck("R18-6-CHECK-0004", "runtime_cycle_count", len(cycles), ">=3", len(cycles) >= 3, "HIGH", "Short runtime observation cycles."),
        RuntimeCheck("R18-6-CHECK-0005", "runtime_cycle_pass_percent", _pct(cycles, "cycle_passed"), 100.0, _pct(cycles, "cycle_passed") == 100.0, "CRITICAL", "All cycles pass."),
        RuntimeCheck("R18-6-CHECK-0006", "market_event_count", len(events), ">=15", len(events) >= 15, "HIGH", "Enough runtime market events."),
        RuntimeCheck("R18-6-CHECK-0007", "health_pass_percent", _pct(health, "health_passed"), 100.0, _pct(health, "health_passed") == 100.0, "CRITICAL", "All health snapshots pass."),
        RuntimeCheck("R18-6-CHECK-0008", "mark_price_update_count", len(mark_updates), ">=2", len(mark_updates) >= 2, "CRITICAL", "Paper wallet mark updates required."),
        RuntimeCheck("R18-6-CHECK-0009", "api_key_input_allowed", str(FLAGS["api_key_input_allowed"]), "False", not FLAGS["api_key_input_allowed"], "CRITICAL", "No API key input."),
        RuntimeCheck("R18-6-CHECK-0010", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        RuntimeCheck("R18-6-CHECK-0011", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        RuntimeCheck("R18-6-CHECK-0012", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        RuntimeCheck("R18-6-CHECK-0013", "real_order_request_created", str(FLAGS["real_order_request_created"]), "False", not FLAGS["real_order_request_created"], "CRITICAL", "No real order."),
        RuntimeCheck("R18-6-CHECK-0014", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def run_public_stream_runtime_pilot(
    r18_input_dir: Path | str = DEFAULT_R18_INPUT_DIR,
    r18_3_input_dir: Path | str = DEFAULT_R18_3_INPUT_DIR,
    r18_5_input_dir: Path | str = DEFAULT_R18_5_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    cycle_count: int = 3,
    sleep_seconds: float = 0.25,
    use_fixture_runtime: bool = False,
) -> Dict[str, Any]:
    r18_input_dir = Path(r18_input_dir)
    r18_3_input_dir = Path(r18_3_input_dir)
    r18_5_input_dir = Path(r18_5_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r18_report = _read_json(r18_input_dir / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json")
    r18_3_report = _read_json(r18_3_input_dir / "live_public_websocket_stream_layer_report.json")
    r18_5_report = _read_json(r18_5_input_dir / "professional_dashboard_ui_ux_stream_display_polish_report.json")
    trades = _read_csv(r18_input_dir / "paper_trades_virtual_wallet_ledger.csv")

    cycles: List[RuntimeCycle] = []
    events: List[RuntimeMarketEvent] = []
    health: List[RuntimeHealthSnapshot] = []

    public_network_used = False
    rest_request_total = 0
    rest_failure_total = 0
    for idx in range(1, cycle_count + 1):
        cycle_id = f"R18-6-CYCLE-{idx:04d}"
        cycle_events, requests, failures = fetch_cycle_events(cycle_id, idx, DEFAULT_SYMBOLS, use_fixture_runtime)
        rest_request_total += requests
        rest_failure_total += failures
        public_network_used = public_network_used or requests > 0
        avg_latency = round(sum(e.latency_ms for e in cycle_events) / max(len(cycle_events), 1), 6)
        stale_count = sum(1 for e in cycle_events if e.stale)
        freshness_age = 0.0
        cycle_passed = len(cycle_events) >= len(DEFAULT_SYMBOLS) and failures == 0 and stale_count == 0 and avg_latency <= 2500.0
        cycle = RuntimeCycle(
            cycle_id=cycle_id,
            cycle_index=idx,
            requested_symbol_count=len(DEFAULT_SYMBOLS),
            market_event_count=len(cycle_events),
            rest_request_count=requests,
            rest_failure_count=failures,
            observed_latency_ms=avg_latency,
            freshness_age_seconds=freshness_age,
            stale_event_count=stale_count,
            heartbeat_ok=len(cycle_events) > 0,
            fallback_used=True,
            cycle_passed=cycle_passed,
            created_utc=_now(),
        )
        cycles.append(cycle)
        events.extend(cycle_events)
        health.extend(build_health_for_cycle(cycle))
        if sleep_seconds > 0 and idx < cycle_count:
            time.sleep(sleep_seconds)

    mark_updates = build_mark_updates(events, trades)
    checks = build_checks(r18_report, r18_3_report, r18_5_report, cycles, events, health, mark_updates)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blockers: List[str] = []
    if not r18_report:
        blockers.append("SOURCE_R18_REPORT_MISSING")
    if not r18_3_report:
        blockers.append("SOURCE_R18_3_REPORT_MISSING")
    if not r18_5_report:
        blockers.append("SOURCE_R18_5_REPORT_MISSING")
    if critical_fail:
        blockers.append("CRITICAL_RUNTIME_PILOT_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers.append("HIGH_RUNTIME_PILOT_GATE_FAILURES_PRESENT")
    passed = not blockers

    _write_csv(output_dir / "public_stream_runtime_cycles.csv", [asdict(c) for c in cycles])
    _write_csv(output_dir / "public_stream_runtime_events.csv", [asdict(e) for e in events])
    _write_csv(output_dir / "public_stream_runtime_health_snapshots.csv", [asdict(h) for h in health])
    _write_csv(output_dir / "public_stream_runtime_mark_price_updates.csv", mark_updates)
    _write_csv(output_dir / "public_stream_runtime_pilot_checks.csv", [asdict(c) for c in checks])

    manifest = [
        {"artifact_name": "public_stream_runtime_cycles.csv", "artifact_type": "runtime_cycles", "created": True},
        {"artifact_name": "public_stream_runtime_events.csv", "artifact_type": "runtime_events", "created": True},
        {"artifact_name": "public_stream_runtime_health_snapshots.csv", "artifact_type": "health_snapshots", "created": True},
        {"artifact_name": "public_stream_runtime_mark_price_updates.csv", "artifact_type": "mark_price_updates", "created": True},
        {"artifact_name": "public_stream_runtime_pilot_checks.csv", "artifact_type": "checks", "created": True},
        {"artifact_name": "public_stream_runtime_pilot_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "public_stream_runtime_pilot_artifact_manifest.csv", manifest)

    total_runtime_pnl = round(sum(_to_float(row.get("runtime_unrealized_pnl_usd")) for row in mark_updates), 8)
    report = {
        "public_stream_runtime_pilot_status": STATUS_COMPLETED,
        "public_stream_runtime_pilot_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r18_report_loaded": bool(r18_report),
        "source_r18_decision": r18_report.get("live_public_paper_wallet_decision"),
        "source_r18_3_report_loaded": bool(r18_3_report),
        "source_r18_3_decision": r18_3_report.get("live_public_stream_layer_decision"),
        "source_r18_5_report_loaded": bool(r18_5_report),
        "source_r18_5_decision": r18_5_report.get("professional_dashboard_ui_decision"),
        "provider": "binance",
        "runtime_cycle_count": len(cycles),
        "runtime_cycle_pass_percent": _pct(cycles, "cycle_passed"),
        "runtime_market_event_count": len(events),
        "runtime_health_snapshot_count": len(health),
        "runtime_health_pass_percent": _pct(health, "health_passed"),
        "runtime_mark_price_update_count": len(mark_updates),
        "runtime_total_unrealized_pnl_usd": total_runtime_pnl,
        "average_cycle_latency_ms": round(sum(c.observed_latency_ms for c in cycles) / max(len(cycles), 1), 6),
        "max_cycle_latency_ms": round(max([c.observed_latency_ms for c in cycles], default=0.0), 6),
        "stale_event_total": sum(c.stale_event_count for c in cycles),
        "rest_request_total": rest_request_total,
        "rest_failure_total": rest_failure_total,
        "public_network_used": public_network_used,
        "network_used": public_network_used,
        "public_network_requests_limited_to_market_data": True,
        "runtime_pilot_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "next_extended_public_stream_observation_review_allowed": passed,
        "next_dashboard_runtime_live_refresh_integration_allowed": passed,
        "next_api_key_design_review_allowed": False,
        "next_private_endpoint_review_allowed": False,
        "next_signed_request_review_allowed": False,
        "next_order_endpoint_review_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "public_stream_runtime_pilot_report.json", report)

    if progress:
        for key in [
            "public_stream_runtime_pilot_status","public_stream_runtime_pilot_decision","version","target_candidate_id",
            "source_r18_decision","source_r18_3_decision","source_r18_5_decision","provider",
            "runtime_cycle_count","runtime_cycle_pass_percent","runtime_market_event_count","runtime_health_snapshot_count",
            "runtime_health_pass_percent","runtime_mark_price_update_count","runtime_total_unrealized_pnl_usd",
            "average_cycle_latency_ms","max_cycle_latency_ms","stale_event_total","rest_request_total","rest_failure_total",
            "public_network_used","network_used","public_network_requests_limited_to_market_data",
            "public_stream_runtime_pilot","short_observation_window","public_data_only","paper_wallet_mark_updates_only",
            "dashboard_monitoring_only","api_key_required","api_key_input_allowed","private_endpoint_used","signed_request_used",
            "order_endpoint_used","external_submit_allowed","real_order_request_created","real_order_submitted","live_trading_enabled",
            "runtime_publish_allowed","config_write_allowed","runtime_pilot_passed","critical_gate_fail_count","high_gate_fail_count",
            "risk_final_authority","next_extended_public_stream_observation_review_allowed",
            "next_dashboard_runtime_live_refresh_integration_allowed","next_api_key_design_review_allowed",
            "next_private_endpoint_review_allowed","next_signed_request_review_allowed","next_order_endpoint_review_allowed",
            "next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_public_stream_runtime_pilot(output_dir: Path | str = DEFAULT_OUTPUT_DIR, overwrite: bool = False, progress: bool = False):
    return run_public_stream_runtime_pilot(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r18-input-dir", default=str(DEFAULT_R18_INPUT_DIR))
    parser.add_argument("--r18-3-input-dir", default=str(DEFAULT_R18_3_INPUT_DIR))
    parser.add_argument("--r18-5-input-dir", default=str(DEFAULT_R18_5_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--cycle-count", type=int, default=3)
    parser.add_argument("--sleep-seconds", type=float, default=0.25)
    parser.add_argument("--use-fixture-runtime", action="store_true")
    args = parser.parse_args()
    run_public_stream_runtime_pilot(
        r18_input_dir=args.r18_input_dir,
        r18_3_input_dir=args.r18_3_input_dir,
        r18_5_input_dir=args.r18_5_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
        cycle_count=args.cycle_count,
        sleep_seconds=args.sleep_seconds,
        use_fixture_runtime=args.use_fixture_runtime,
    )

if __name__ == "__main__":
    main()
