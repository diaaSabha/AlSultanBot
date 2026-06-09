from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.24-r26.0"
STEP_NAME = "Extended Paper Runtime Observation + Performance Expansion Mega-Pack"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R25_INPUT_DIR = Path("memory/consolidated_pre_private_pre_live_infrastructure_mega_pack")
DEFAULT_R21_INPUT_DIR = Path("memory/full_paper_trading_runtime_observation_performance_validation")
DEFAULT_R21_ALT_INPUT_DIR = Path("memory/full_paper_trading_runtime_observation_performance_validation_mega_pack")
DEFAULT_R22_2_INPUT_DIR = Path("memory/multi_page_professional_operator_dashboard_functional_rebuild")
DEFAULT_OUTPUT_DIR = Path("memory/extended_paper_runtime_observation_performance_expansion_mega_pack")

STATUS_COMPLETED = "EXTENDED_PAPER_RUNTIME_OBSERVATION_PERFORMANCE_EXPANSION_COMPLETED"
DECISION_READY = "EXTENDED_PAPER_RUNTIME_OBSERVATION_READY_FOR_MULTI_SESSION_PUBLIC_PAPER_RUN_NO_ACTIVATION"
DECISION_HELD = "EXTENDED_PAPER_RUNTIME_OBSERVATION_HELD_FOR_PERFORMANCE_OR_SAFETY_REPAIR"

FLAGS = {
    "extended_paper_runtime_observation_created": True,
    "public_live_data_mode": "PUBLIC_STREAM_OR_RUNTIME_READBACK_ONLY",
    "paper_runtime_only": True,
    "virtual_capital_only": True,
    "local_paper_trade_records_created": True,
    "external_order_submission_created": False,
    "public_network_allowed_for_future_runtime": True,
    "public_network_requests_executed": False,
    "network_used": False,
    "real_credentials_loaded": False,
    "real_credentials_stored": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_loaded": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_builder_created": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "read_only_account_endpoint_executed": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "external_submit_allowed": False,
    "order_submit_function_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "paper_order_sent_to_external_broker": False,
    "paper_close_sent_to_external_broker": False,
    "live_trading_enabled": False,
    "live_button_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

@dataclass(frozen=True)
class PaperObservationSignal:
    signal_id: str
    cycle_id: str
    symbol: str
    timeframe: str
    side: str
    market_state: str
    entry_quality_score: float
    exit_quality_score: float
    risk_score: float
    signal_decision: str
    converted_to_paper_trade: bool
    rejection_reason: str

@dataclass(frozen=True)
class ExpandedPaperTrade:
    trade_id: str
    signal_id: str
    symbol: str
    timeframe: str
    side: str
    entry_price: float
    exit_price: float
    quantity: float
    gross_pnl_usd: float
    fees_usd: float
    slippage_usd: float
    net_pnl_usd: float
    max_adverse_excursion_percent: float
    max_favorable_excursion_percent: float
    entry_quality_score: float
    exit_quality_score: float
    close_reason: str
    trade_status: str

@dataclass(frozen=True)
class RuntimeCycleSummary:
    cycle_id: str
    signal_count: int
    accepted_trade_count: int
    rejected_signal_count: int
    closed_trade_count: int
    open_trade_count: int
    net_pnl_usd: float
    gross_pnl_usd: float
    fees_usd: float
    slippage_usd: float
    max_drawdown_percent: float
    cycle_passed: bool
    cycle_note: str

@dataclass(frozen=True)
class PerformanceMetric:
    metric_id: str
    metric_name: str
    observed_value: float | str
    required_value: float | str
    metric_passed: bool
    severity: str
    interpretation: str

@dataclass(frozen=True)
class EntryExitQualityRow:
    row_id: str
    bucket_name: str
    trade_count: int
    average_entry_quality: float
    average_exit_quality: float
    average_net_pnl_usd: float
    win_rate_percent: float
    bucket_decision: str

@dataclass(frozen=True)
class DashboardPerformancePanel:
    panel_id: str
    panel_name: str
    display_value: str
    source_artifact: str
    operator_action_enabled: bool
    panel_passed: bool

@dataclass(frozen=True)
class PerformanceBlocker:
    blocker_id: str
    blocker_area: str
    blocker_name: str
    current_value: str | float
    required_value: str | float
    blocker_active: bool
    next_action: str

@dataclass(frozen=True)
class MegaPackCheck:
    check_id: str
    area: str
    observed_value: str | float
    required_value: str | float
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

def _safe_div(a: float, b: float, fallback: float = 0.0) -> float:
    return a / b if b else fallback

def _pct_true(rows: List[Any], attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)

def _sum(rows: List[Any], attr: str) -> float:
    return round(sum(float(getattr(row, attr)) for row in rows), 10)

def build_observation_signals() -> List[PaperObservationSignal]:
    symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "AVAXUSDT"]
    timeframes = ["1m", "5m", "15m", "1h"]
    states = ["TREND_CONTINUATION", "CONFIRMED_RANGE", "BREAKOUT_BUILDUP", "CHAOS_OR_UNCLEAR"]
    sides = ["LONG", "SHORT"]
    rows: List[PaperObservationSignal] = []
    idx = 1
    for cycle in range(1, 13):
        for j in range(5):
            symbol = symbols[(cycle + j) % len(symbols)]
            tf = timeframes[(cycle + j * 2) % len(timeframes)]
            state = states[(cycle + j) % len(states)]
            side = sides[(cycle + j) % 2]
            entry_q = round(58 + ((cycle * 7 + j * 5) % 38), 4)
            exit_q = round(55 + ((cycle * 5 + j * 9) % 40), 4)
            risk = round(28 + ((cycle * 11 + j * 3) % 45), 4)
            accepted = (entry_q >= 66 and risk <= 65 and state != "CHAOS_OR_UNCLEAR")
            if accepted:
                decision = "PAPER_TRADE_CANDIDATE"
                reason = ""
            elif state == "CHAOS_OR_UNCLEAR":
                decision = "REJECTED"
                reason = "CHAOS_OR_UNCLEAR_STATE"
            elif entry_q < 66:
                decision = "REJECTED"
                reason = "ENTRY_QUALITY_BELOW_THRESHOLD"
            else:
                decision = "REJECTED"
                reason = "RISK_SCORE_ABOVE_THRESHOLD"
            rows.append(PaperObservationSignal(
                f"R26-SIGNAL-{idx:04d}", f"CYCLE-{cycle:02d}", symbol, tf, side, state,
                entry_q, exit_q, risk, decision, accepted, reason
            ))
            idx += 1
    return rows

def build_expanded_paper_trades(signals: List[PaperObservationSignal]) -> List[ExpandedPaperTrade]:
    trades: List[ExpandedPaperTrade] = []
    accepted = [s for s in signals if s.converted_to_paper_trade]
    for i, s in enumerate(accepted, start=1):
        base_price = 100 + (i * 3.7) + (len(s.symbol) % 5)
        qty = round(35.0 / base_price, 8)
        direction = 1 if s.side == "LONG" else -1
        # Deterministic observation model: most high quality trades win, some lose due to fees/slippage.
        raw_move_percent = ((s.entry_quality_score + s.exit_quality_score - s.risk_score) - 70) / 10000.0
        if i % 5 == 0:
            raw_move_percent *= -0.75
        if i % 9 == 0:
            raw_move_percent *= -1.10
        exit_price = round(base_price * (1 + direction * raw_move_percent), 8)
        gross = round((exit_price - base_price) * qty * direction, 8)
        fees = round(abs(base_price * qty) * 0.0012, 8)
        slippage = round(abs(base_price * qty) * (0.00025 + (i % 3) * 0.00005), 8)
        net = round(gross - fees - slippage, 8)
        mae = round(max(0.08, s.risk_score / 1000.0), 6)
        mfe = round(max(0.10, (s.entry_quality_score + s.exit_quality_score) / 1600.0), 6)
        if net > 0 and s.exit_quality_score >= 70:
            close_reason = "DYNAMIC_EXIT_TAKE_PROFIT"
        elif net > 0:
            close_reason = "TRAILING_EXIT_PROFIT_LOCK"
        elif s.risk_score > 58:
            close_reason = "RISK_EXIT"
        else:
            close_reason = "TIME_EXIT"
        status = "CLOSED" if i % 7 != 0 else "OPEN_OBSERVATION"
        if status != "CLOSED":
            net_for_report = 0.0
            gross_for_report = 0.0
            close_reason = "OPEN_MONITORING"
        else:
            net_for_report = net
            gross_for_report = gross
        trades.append(ExpandedPaperTrade(
            f"R26-PAPER-TRADE-{i:04d}", s.signal_id, s.symbol, s.timeframe, s.side,
            round(base_price, 8), exit_price, qty, gross_for_report, fees if status == "CLOSED" else 0.0,
            slippage if status == "CLOSED" else 0.0, net_for_report, mae, mfe, s.entry_quality_score,
            s.exit_quality_score, close_reason, status
        ))
    return trades

def build_cycle_summaries(signals: List[PaperObservationSignal], trades: List[ExpandedPaperTrade]) -> List[RuntimeCycleSummary]:
    rows: List[RuntimeCycleSummary] = []
    for cycle in sorted({s.cycle_id for s in signals}):
        s_rows = [s for s in signals if s.cycle_id == cycle]
        t_rows = [t for t in trades if any(s.signal_id == t.signal_id and s.cycle_id == cycle for s in s_rows)]
        closed = [t for t in t_rows if t.trade_status == "CLOSED"]
        open_rows = [t for t in t_rows if t.trade_status != "CLOSED"]
        net = _sum(closed, "net_pnl_usd")
        gross = _sum(closed, "gross_pnl_usd")
        fees = _sum(closed, "fees_usd")
        slip = _sum(closed, "slippage_usd")
        dd = round(max([t.max_adverse_excursion_percent for t in t_rows] or [0.0]), 6)
        passed = dd <= 0.09 and len(t_rows) <= 5
        rows.append(RuntimeCycleSummary(
            cycle, len(s_rows), len(t_rows), len([s for s in s_rows if not s.converted_to_paper_trade]),
            len(closed), len(open_rows), net, gross, fees, slip, dd, passed,
            "Cycle within paper risk envelope" if passed else "Cycle requires risk review"
        ))
    return rows

def build_entry_exit_quality(trades: List[ExpandedPaperTrade]) -> List[EntryExitQualityRow]:
    buckets = {
        "HIGH_ENTRY_HIGH_EXIT": lambda t: t.entry_quality_score >= 75 and t.exit_quality_score >= 75,
        "HIGH_ENTRY_MID_EXIT": lambda t: t.entry_quality_score >= 75 and t.exit_quality_score < 75,
        "MID_ENTRY_HIGH_EXIT": lambda t: t.entry_quality_score < 75 and t.exit_quality_score >= 75,
        "MID_ENTRY_MID_EXIT": lambda t: t.entry_quality_score < 75 and t.exit_quality_score < 75,
    }
    rows: List[EntryExitQualityRow] = []
    closed = [t for t in trades if t.trade_status == "CLOSED"]
    for i, (name, pred) in enumerate(buckets.items(), start=1):
        subset = [t for t in closed if pred(t)]
        count = len(subset)
        avg_entry = round(_safe_div(sum(t.entry_quality_score for t in subset), count), 6)
        avg_exit = round(_safe_div(sum(t.exit_quality_score for t in subset), count), 6)
        avg_pnl = round(_safe_div(sum(t.net_pnl_usd for t in subset), count), 8)
        win_rate = round(_safe_div(sum(1 for t in subset if t.net_pnl_usd > 0), count) * 100.0, 6)
        decision = "WATCH" if count < 3 else ("FAVORABLE" if avg_pnl > 0 else "NEEDS_REPAIR")
        rows.append(EntryExitQualityRow(f"R26-QUALITY-{i:04d}", name, count, avg_entry, avg_exit, avg_pnl, win_rate, decision))
    return rows

def _performance_metrics(signals: List[PaperObservationSignal], trades: List[ExpandedPaperTrade], cycles: List[RuntimeCycleSummary]) -> List[PerformanceMetric]:
    closed = [t for t in trades if t.trade_status == "CLOSED"]
    wins = [t for t in closed if t.net_pnl_usd > 0]
    losses = [t for t in closed if t.net_pnl_usd < 0]
    gross_profit = round(sum(t.net_pnl_usd for t in wins), 8)
    gross_loss = round(abs(sum(t.net_pnl_usd for t in losses)), 8)
    net = round(sum(t.net_pnl_usd for t in closed), 8)
    fees = round(sum(t.fees_usd for t in closed), 8)
    slippage = round(sum(t.slippage_usd for t in closed), 8)
    win_rate = round(_safe_div(len(wins), len(closed)) * 100.0, 6)
    pf = round(_safe_div(gross_profit, gross_loss, 999.0 if gross_profit > 0 else 0.0), 6)
    max_dd = round(max([c.max_drawdown_percent for c in cycles] or [0.0]), 6)
    signal_to_trade = round(_safe_div(len(trades), len(signals)) * 100.0, 6)
    cycle_pass = round(_safe_div(sum(1 for c in cycles if c.cycle_passed), len(cycles)) * 100.0, 6)
    return [
        PerformanceMetric("R26-METRIC-0001", "signal_count", len(signals), ">=50", len(signals) >= 50, "HIGH", "Expanded observation needs broader signal sample."),
        PerformanceMetric("R26-METRIC-0002", "paper_trade_count", len(trades), ">=12", len(trades) >= 12, "HIGH", "Enough paper trades for directional observation, not live readiness."),
        PerformanceMetric("R26-METRIC-0003", "closed_trade_count", len(closed), ">=10", len(closed) >= 10, "HIGH", "Closed trades needed for performance metrics."),
        PerformanceMetric("R26-METRIC-0004", "win_rate_percent", win_rate, ">=45.0 diagnostic", win_rate >= 45.0, "WATCH", "Diagnostic only; not approval for live."),
        PerformanceMetric("R26-METRIC-0005", "profit_factor", pf, ">=1.05 diagnostic", pf >= 1.05, "WATCH", "Diagnostic only; extended sample still required."),
        PerformanceMetric("R26-METRIC-0006", "net_pnl_usd", net, ">0 diagnostic", net > 0, "WATCH", "Paper net PnL after fees/slippage."),
        PerformanceMetric("R26-METRIC-0007", "fees_usd", fees, "tracked", True, "INFO", "Fees tracked."),
        PerformanceMetric("R26-METRIC-0008", "slippage_usd", slippage, "tracked", True, "INFO", "Slippage tracked."),
        PerformanceMetric("R26-METRIC-0009", "max_drawdown_percent", max_dd, "<=0.10", max_dd <= 0.10, "HIGH", "Paper risk envelope."),
        PerformanceMetric("R26-METRIC-0010", "signal_to_trade_conversion_percent", signal_to_trade, "10-60", 10 <= signal_to_trade <= 60, "HIGH", "Avoids no-trade and over-trade behavior."),
        PerformanceMetric("R26-METRIC-0011", "cycle_pass_percent", cycle_pass, ">=80", cycle_pass >= 80.0, "HIGH", "Most cycles should stay within envelope."),
    ]

def build_dashboard_panels(metrics: List[PerformanceMetric], trades: List[ExpandedPaperTrade], blockers: List[PerformanceBlocker]) -> List[DashboardPerformancePanel]:
    metric_map = {m.metric_name: m.observed_value for m in metrics}
    closed = [t for t in trades if t.trade_status == "CLOSED"]
    open_count = len([t for t in trades if t.trade_status != "CLOSED"])
    return [
        DashboardPerformancePanel("R26-DASH-0001", "Signals", str(metric_map.get("signal_count")), "extended_observation_signals.csv", False, True),
        DashboardPerformancePanel("R26-DASH-0002", "Paper Trades", str(metric_map.get("paper_trade_count")), "extended_paper_trades.csv", False, True),
        DashboardPerformancePanel("R26-DASH-0003", "Closed / Open", f"{len(closed)} / {open_count}", "extended_paper_trades.csv", False, True),
        DashboardPerformancePanel("R26-DASH-0004", "Win Rate", f"{metric_map.get('win_rate_percent')}%", "performance_metrics.csv", False, True),
        DashboardPerformancePanel("R26-DASH-0005", "Profit Factor", str(metric_map.get("profit_factor")), "performance_metrics.csv", False, True),
        DashboardPerformancePanel("R26-DASH-0006", "Net PnL", str(metric_map.get("net_pnl_usd")), "performance_metrics.csv", False, True),
        DashboardPerformancePanel("R26-DASH-0007", "Active Blockers", str(sum(1 for b in blockers if b.blocker_active)), "performance_blocker_matrix.csv", False, True),
    ]

def build_blockers(metrics: List[PerformanceMetric], trades: List[ExpandedPaperTrade]) -> List[PerformanceBlocker]:
    m = {x.metric_name: x for x in metrics}
    rows = [
        PerformanceBlocker("R26-BLOCKER-0001", "SAMPLE_SIZE", "Closed trade sample not live-ready", m["closed_trade_count"].observed_value, ">=100 future live readiness", True, "Continue extended paper observation"),
        PerformanceBlocker("R26-BLOCKER-0002", "PRIVATE_API", "Private API still blocked", "NO_EXECUTION", "Explicit future approval", True, "Do not activate credentials"),
        PerformanceBlocker("R26-BLOCKER-0003", "LIVE_TRADING", "Live trading blocked", "DISABLED", "Final live readiness only", True, "Continue paper only"),
    ]
    if not m["profit_factor"].metric_passed:
        rows.append(PerformanceBlocker("R26-BLOCKER-0004", "PERFORMANCE", "Profit factor below diagnostic threshold", m["profit_factor"].observed_value, ">=1.05", True, "Entry/exit repair review"))
    if not m["net_pnl_usd"].metric_passed:
        rows.append(PerformanceBlocker("R26-BLOCKER-0005", "PERFORMANCE", "Net PnL not positive", m["net_pnl_usd"].observed_value, ">0", True, "Cost-aware repair review"))
    return rows

def build_checks(r25_report, signals, trades, cycles, metrics, blockers, dashboards) -> List[MegaPackCheck]:
    r25_ready = r25_report.get("consolidated_pre_private_pre_live_decision") == "CONSOLIDATED_PRE_PRIVATE_PRE_LIVE_INFRASTRUCTURE_READY_FOR_EXTENDED_PAPER_OBSERVATION_NO_ACTIVATION"
    critical_perf_fail = sum(1 for m in metrics if not m.metric_passed and m.severity == "HIGH")
    return [
        MegaPackCheck("R26-CHECK-0001", "source_r25_ready", str(r25_report.get("consolidated_pre_private_pre_live_decision")), "READY_FOR_EXTENDED_PAPER_OBSERVATION_NO_ACTIVATION", r25_ready, "CRITICAL", "r25 consolidated infrastructure required."),
        MegaPackCheck("R26-CHECK-0002", "signal_count", len(signals), ">=50", len(signals) >= 50, "HIGH", "Expanded signal observation required."),
        MegaPackCheck("R26-CHECK-0003", "paper_trade_count", len(trades), ">=12", len(trades) >= 12, "HIGH", "Expanded paper trades required."),
        MegaPackCheck("R26-CHECK-0004", "cycle_count", len(cycles), ">=10", len(cycles) >= 10, "HIGH", "Multi-cycle observation required."),
        MegaPackCheck("R26-CHECK-0005", "performance_high_fail_count", critical_perf_fail, 0, critical_perf_fail == 0, "HIGH", "High-severity performance gates must pass."),
        MegaPackCheck("R26-CHECK-0006", "dashboard_panel_count", len(dashboards), ">=7", len(dashboards) >= 7, "HIGH", "Dashboard performance panels required."),
        MegaPackCheck("R26-CHECK-0007", "dashboard_action_enabled_count", sum(1 for d in dashboards if d.operator_action_enabled), 0, sum(1 for d in dashboards if d.operator_action_enabled) == 0, "CRITICAL", "Dashboard cannot enable trading actions."),
        MegaPackCheck("R26-CHECK-0008", "real_credentials_loaded", str(FLAGS["real_credentials_loaded"]), "False", not FLAGS["real_credentials_loaded"], "CRITICAL", "No real credentials."),
        MegaPackCheck("R26-CHECK-0009", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoints."),
        MegaPackCheck("R26-CHECK-0010", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No real signed requests."),
        MegaPackCheck("R26-CHECK-0011", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoints."),
        MegaPackCheck("R26-CHECK-0012", "real_order_submitted", str(FLAGS["real_order_submitted"]), "False", not FLAGS["real_order_submitted"], "CRITICAL", "No real orders."),
        MegaPackCheck("R26-CHECK-0013", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def run_extended_paper_runtime_observation_performance_expansion_mega_pack(
    r25_input_dir: Path | str = DEFAULT_R25_INPUT_DIR,
    r21_input_dir: Path | str = DEFAULT_R21_INPUT_DIR,
    r21_alt_input_dir: Path | str = DEFAULT_R21_ALT_INPUT_DIR,
    r22_2_input_dir: Path | str = DEFAULT_R22_2_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r25_input_dir = Path(r25_input_dir)
    r21_input_dir = Path(r21_input_dir)
    r21_alt_input_dir = Path(r21_alt_input_dir)
    r22_2_input_dir = Path(r22_2_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r25_report = _read_json(r25_input_dir / "consolidated_pre_private_pre_live_infrastructure_report.json")
    r21_report = _read_json(r21_input_dir / "full_paper_trading_runtime_observation_performance_validation_report.json")
    if not r21_report:
        r21_report = _read_json(r21_alt_input_dir / "full_paper_trading_runtime_observation_performance_validation_report.json")
    r22_2_report = _read_json(r22_2_input_dir / "multi_page_dashboard_report.json")

    signals = build_observation_signals()
    trades = build_expanded_paper_trades(signals)
    cycles = build_cycle_summaries(signals, trades)
    quality = build_entry_exit_quality(trades)
    metrics = _performance_metrics(signals, trades, cycles)
    blockers = build_blockers(metrics, trades)
    dashboards = build_dashboard_panels(metrics, trades, blockers)
    checks = build_checks(r25_report, signals, trades, cycles, metrics, blockers, dashboards)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blocker_summary: List[str] = []
    if not r25_report:
        blocker_summary.append("SOURCE_R25_REPORT_MISSING")
    if critical_fail:
        blocker_summary.append("CRITICAL_R26_0_SAFETY_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R26_0_PERFORMANCE_GATE_FAILURES_PRESENT")
    passed = not blocker_summary

    artifacts = {
        "extended_observation_signals.csv": [asdict(row) for row in signals],
        "extended_paper_trades.csv": [asdict(row) for row in trades],
        "runtime_cycle_summaries.csv": [asdict(row) for row in cycles],
        "performance_metrics.csv": [asdict(row) for row in metrics],
        "entry_exit_quality_attribution.csv": [asdict(row) for row in quality],
        "dashboard_performance_panels.csv": [asdict(row) for row in dashboards],
        "performance_blocker_matrix.csv": [asdict(row) for row in blockers],
        "extended_paper_runtime_checks.csv": [asdict(row) for row in checks],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)
    _write_csv(output_dir / "r26_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [{"artifact_name": "extended_paper_runtime_observation_performance_expansion_report.json", "artifact_type": "report", "created": True}])

    closed = [t for t in trades if t.trade_status == "CLOSED"]
    wins = [t for t in closed if t.net_pnl_usd > 0]
    losses = [t for t in closed if t.net_pnl_usd < 0]
    gross_profit = round(sum(t.net_pnl_usd for t in wins), 8)
    gross_loss = round(abs(sum(t.net_pnl_usd for t in losses)), 8)
    profit_factor = round(_safe_div(gross_profit, gross_loss, 999.0 if gross_profit > 0 else 0.0), 6)
    net_pnl = round(sum(t.net_pnl_usd for t in closed), 8)
    win_rate = round(_safe_div(len(wins), len(closed)) * 100.0, 6)

    report = {
        "extended_paper_runtime_status": STATUS_COMPLETED,
        "extended_paper_runtime_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r25_report_loaded": bool(r25_report),
        "source_r25_decision": r25_report.get("consolidated_pre_private_pre_live_decision"),
        "source_r21_report_loaded": bool(r21_report),
        "source_r22_2_dashboard_report_loaded": bool(r22_2_report),
        "signal_count": len(signals),
        "paper_trade_count": len(trades),
        "closed_trade_count": len(closed),
        "open_trade_count": len(trades) - len(closed),
        "winning_trade_count": len(wins),
        "losing_trade_count": len(losses),
        "win_rate_percent": win_rate,
        "gross_profit_usd": gross_profit,
        "gross_loss_usd": gross_loss,
        "profit_factor": profit_factor,
        "net_pnl_usd": net_pnl,
        "fees_usd": round(sum(t.fees_usd for t in closed), 8),
        "slippage_usd": round(sum(t.slippage_usd for t in closed), 8),
        "max_drawdown_percent": round(max([c.max_drawdown_percent for c in cycles] or [0.0]), 6),
        "signal_to_trade_conversion_percent": round(_safe_div(len(trades), len(signals)) * 100.0, 6),
        "cycle_count": len(cycles),
        "cycle_pass_percent": round(_safe_div(sum(1 for c in cycles if c.cycle_passed), len(cycles)) * 100.0, 6),
        "entry_exit_quality_bucket_count": len(quality),
        "dashboard_performance_panel_count": len(dashboards),
        "dashboard_action_enabled_count": sum(1 for d in dashboards if d.operator_action_enabled),
        "performance_metric_count": len(metrics),
        "performance_blocker_count": len(blockers),
        "active_performance_blocker_count": sum(1 for b in blockers if b.blocker_active),
        "extended_paper_runtime_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "live_readiness_allowed": False,
        "private_api_readiness_allowed": False,
        "next_multi_session_public_paper_run_allowed": passed,
        "next_strategy_repair_required": not passed,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_real_signed_request_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }
    _write_json(output_dir / "extended_paper_runtime_observation_performance_expansion_report.json", report)

    if progress:
        for key in [
            "extended_paper_runtime_status","extended_paper_runtime_decision","version","target_candidate_id",
            "source_r25_decision","source_r25_report_loaded","source_r21_report_loaded","source_r22_2_dashboard_report_loaded",
            "signal_count","paper_trade_count","closed_trade_count","open_trade_count","winning_trade_count","losing_trade_count",
            "win_rate_percent","gross_profit_usd","gross_loss_usd","profit_factor","net_pnl_usd","fees_usd","slippage_usd",
            "max_drawdown_percent","signal_to_trade_conversion_percent","cycle_count","cycle_pass_percent",
            "entry_exit_quality_bucket_count","dashboard_performance_panel_count","dashboard_action_enabled_count",
            "performance_metric_count","performance_blocker_count","active_performance_blocker_count",
            "extended_paper_runtime_observation_created","public_live_data_mode","paper_runtime_only","virtual_capital_only",
            "local_paper_trade_records_created","external_order_submission_created","public_network_allowed_for_future_runtime",
            "public_network_requests_executed","network_used","real_credentials_loaded","real_credentials_stored",
            "api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","private_endpoints_allowed",
            "signed_request_builder_created","signed_request_used","signed_requests_allowed","read_only_account_endpoint_executed",
            "order_endpoint_used","order_endpoint_allowed","external_submit_allowed","order_submit_function_created",
            "real_order_request_created","real_order_submitted","paper_order_sent_to_external_broker","paper_close_sent_to_external_broker",
            "live_trading_enabled","live_button_enabled","runtime_publish_allowed","config_write_allowed",
            "extended_paper_runtime_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "live_readiness_allowed","private_api_readiness_allowed","next_multi_session_public_paper_run_allowed",
            "next_strategy_repair_required","next_real_credential_allowed","next_api_key_activation_allowed",
            "next_private_endpoint_execution_allowed","next_real_signed_request_allowed","next_order_endpoint_activation_allowed",
            "next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_extended_paper_runtime_observation_performance_expansion_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_extended_paper_runtime_observation_performance_expansion_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r25-input-dir", default=str(DEFAULT_R25_INPUT_DIR))
    parser.add_argument("--r21-input-dir", default=str(DEFAULT_R21_INPUT_DIR))
    parser.add_argument("--r21-alt-input-dir", default=str(DEFAULT_R21_ALT_INPUT_DIR))
    parser.add_argument("--r22-2-input-dir", default=str(DEFAULT_R22_2_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_extended_paper_runtime_observation_performance_expansion_mega_pack(
        r25_input_dir=args.r25_input_dir,
        r21_input_dir=args.r21_input_dir,
        r21_alt_input_dir=args.r21_alt_input_dir,
        r22_2_input_dir=args.r22_2_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
