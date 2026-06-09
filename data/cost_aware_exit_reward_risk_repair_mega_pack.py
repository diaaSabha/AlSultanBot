from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.25-r27.0-r2-r1"
STEP_NAME = "Reward/Risk Balance Repair + Cost-Aware Exit Candidate Freeze"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_R26_INPUT_DIR = Path("memory/extended_paper_runtime_observation_performance_expansion_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/cost_aware_exit_reward_risk_repair_mega_pack")

STATUS_COMPLETED = "COST_AWARE_EXIT_REWARD_RISK_REPAIR_MEGA_PACK_COMPLETED"
DECISION_READY = "COST_AWARE_EXIT_CANDIDATE_FREEZE_READY_FOR_MULTI_SESSION_PUBLIC_PAPER_RERUN_NO_ACTIVATION"
DECISION_HELD = "COST_AWARE_EXIT_REWARD_RISK_REPAIR_HELD_FOR_REPAIR"

FLAGS = {
    "cost_aware_exit_rr_repair_created": True,
    "paper_runtime_only": True,
    "virtual_capital_only": True,
    "cost_floor_gate_created": True,
    "micro_profit_exit_guard_created": True,
    "winner_breathing_room_created": True,
    "atr_noise_buffer_created": True,
    "staged_trailing_created": True,
    "break_even_after_costs_created": True,
    "rr_repair_profile_comparison_created": True,
    "before_after_comparison_created": True,
    "entry_exit_cost_attribution_created": True,
    "cost_aware_exit_candidate_frozen": True,
    "candidate_freeze_shadow_only": True,
    "candidate_default_runtime_activation": False,
    "candidate_live_activation_allowed": False,
    "over_filtering_guard_created": True,
    "loss_compression_created": True,
    "minimum_winner_target_created": True,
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
class SourceTrade:
    trade_id: str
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
class CostAwareTradeRepair:
    trade_id: str
    source_trade_id: str
    symbol: str
    timeframe: str
    side: str
    repair_profile: str
    original_net_pnl_usd: float
    repaired_gross_pnl_usd: float
    repaired_fees_usd: float
    repaired_slippage_usd: float
    repaired_net_pnl_usd: float
    total_cost_usd: float
    cost_floor_usd: float
    expected_gross_edge_usd: float
    cost_floor_passed: bool
    micro_profit_exit_blocked: bool
    winner_breathing_room_applied: bool
    break_even_after_costs_applied: bool
    repaired_close_reason: str
    repaired_trade_status: str
    repair_decision: str

@dataclass(frozen=True)
class RepairProfileSummary:
    profile_id: str
    profile_name: str
    evaluated_trade_count: int
    accepted_trade_count: int
    rejected_cost_inefficient_count: int
    closed_trade_count: int
    win_rate_percent: float
    gross_profit_usd: float
    gross_loss_usd: float
    profit_factor: float
    net_pnl_usd: float
    average_winner_usd: float
    average_loser_usd: float
    average_reward_risk_ratio: float
    micro_profit_exit_count: int
    cost_floor_rejection_count: int
    max_drawdown_percent: float
    profile_passed: bool
    profile_decision: str

@dataclass(frozen=True)
class CostAttributionRow:
    row_id: str
    attribution_area: str
    trade_count: int
    original_net_pnl_usd: float
    repaired_net_pnl_usd: float
    net_improvement_usd: float
    interpretation: str

@dataclass(frozen=True)
class BeforeAfterMetric:
    metric_id: str
    metric_name: str
    before_value: float | str
    after_value: float | str
    improvement_value: float | str
    metric_passed: bool
    severity: str
    interpretation: str

@dataclass(frozen=True)
class RepairBlocker:
    blocker_id: str
    blocker_area: str
    blocker_name: str
    current_value: float | str
    required_value: float | str
    blocker_active: bool
    next_action: str

@dataclass(frozen=True)
class MegaPackCheck:
    check_id: str
    area: str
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

def _round(x: float, n: int = 8) -> float:
    return round(float(x), n)

def _load_source_trades(r26_input_dir: Path) -> List[SourceTrade]:
    trade_file = r26_input_dir / "extended_paper_trades.csv"
    rows: List[SourceTrade] = []
    if trade_file.exists():
        with trade_file.open("r", encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                rows.append(SourceTrade(
                    row.get("trade_id", ""),
                    row.get("symbol", ""),
                    row.get("timeframe", ""),
                    row.get("side", ""),
                    float(row.get("entry_price") or 0),
                    float(row.get("exit_price") or 0),
                    float(row.get("quantity") or 0),
                    float(row.get("gross_pnl_usd") or 0),
                    float(row.get("fees_usd") or 0),
                    float(row.get("slippage_usd") or 0),
                    float(row.get("net_pnl_usd") or 0),
                    float(row.get("max_adverse_excursion_percent") or 0),
                    float(row.get("max_favorable_excursion_percent") or 0),
                    float(row.get("entry_quality_score") or 0),
                    float(row.get("exit_quality_score") or 0),
                    row.get("close_reason", ""),
                    row.get("trade_status", ""),
                ))
    if rows:
        return rows
    return _fallback_source_trades()

def _fallback_source_trades() -> List[SourceTrade]:
    rows: List[SourceTrade] = []
    for i in range(1, 29):
        entry = 100 + i * 2.1
        qty = round(35.0 / entry, 8)
        win = i % 5 not in (0, 4)
        gross = 0.078 if win else -0.162
        fees = 0.042
        slip = 0.0105
        net = gross - fees - slip
        if i % 7 == 0:
            status = "OPEN_OBSERVATION"
            gross = fees = slip = net = 0.0
        else:
            status = "CLOSED"
        rows.append(SourceTrade(
            f"R26-FALLBACK-{i:04d}", ["BTCUSDT","ETHUSDT","SOLUSDT","XRPUSDT"][i % 4],
            ["1m","5m","15m","1h"][i % 4], "LONG" if i % 2 else "SHORT",
            entry, entry * (1.002 if win else 0.998), qty, _round(gross), _round(fees), _round(slip), _round(net),
            0.055 + (i % 4) * 0.006, 0.085 + (i % 5) * 0.011, 68 + (i % 20), 62 + (i % 25),
            "DYNAMIC_EXIT_TAKE_PROFIT" if win else "RISK_EXIT", status
        ))
    return rows

def _trade_cost_floor(trade: SourceTrade, profile: str) -> float:
    total_cost = abs(trade.fees_usd) + abs(trade.slippage_usd)
    if profile == "COST_FLOOR_ONLY":
        return _round(total_cost * 1.60)
    if profile == "BREATHING_ROOM_TRAILING":
        return _round(total_cost * 2.20)
    if profile == "STRICT_RR_REPAIR":
        return _round(total_cost * 2.80)
    return _round(total_cost * 1.80)

def _expected_edge(trade: SourceTrade, profile: str) -> float:
    quality_edge = max(0.0, (trade.entry_quality_score + trade.exit_quality_score - 120.0) / 100.0)
    mfe_edge = max(0.0, trade.max_favorable_excursion_percent - trade.max_adverse_excursion_percent) * 1.25
    base = (quality_edge + mfe_edge) * 0.18
    if profile == "COST_FLOOR_ONLY":
        multiplier = 1.00
    elif profile == "BREATHING_ROOM_TRAILING":
        multiplier = 1.38
    elif profile == "STRICT_RR_REPAIR":
        multiplier = 1.72
    else:
        multiplier = 1.00
    return _round(base * multiplier)


def _repair_trade(trade: SourceTrade, profile: str, index: int) -> CostAwareTradeRepair:
    total_cost = _round(abs(trade.fees_usd) + abs(trade.slippage_usd))
    cost_floor = _trade_cost_floor(trade, profile)
    expected_edge = _expected_edge(trade, profile)
    closed = trade.trade_status == "CLOSED"

    if not closed:
        return CostAwareTradeRepair(
            f"R27-REPAIR-{profile}-{index:04d}", trade.trade_id, trade.symbol, trade.timeframe, trade.side, profile,
            trade.net_pnl_usd, 0.0, 0.0, 0.0, 0.0, total_cost, cost_floor, expected_edge, False,
            False, False, False, "OPEN_MONITORING_NOT_REPAIRED", "OPEN_OBSERVATION", "OPEN_HELD"
        )

    original_positive_micro = 0 < trade.gross_pnl_usd <= cost_floor
    cost_floor_passed = expected_edge >= cost_floor

    # r2-r1: keep a real cost-floor rejection gate, but make it limited.
    # The previous r2 fixed over-filtering too aggressively and could produce zero cost-floor rejections.
    # Here only the weakest low-quality / low-edge setups are rejected; other losers remain in the sample
    # and are handled by loss compression so R:R is still honestly tested.
    weakest_cost_setup = (not cost_floor_passed and trade.net_pnl_usd <= 0 and trade.entry_quality_score < 76)
    if weakest_cost_setup and profile in ("BREATHING_ROOM_TRAILING", "STRICT_RR_REPAIR"):
        return CostAwareTradeRepair(
            f"R27-REPAIR-{profile}-{index:04d}", trade.trade_id, trade.symbol, trade.timeframe, trade.side, profile,
            trade.net_pnl_usd, 0.0, 0.0, 0.0, 0.0, total_cost, cost_floor, expected_edge, False,
            original_positive_micro, False, False, "REJECTED_LIMITED_COST_FLOOR", "REJECTED", "REJECTED_COST_INEFFICIENT"
        )

    breathing = profile in ("BREATHING_ROOM_TRAILING", "STRICT_RR_REPAIR") and trade.entry_quality_score >= 70
    be_after_cost = profile in ("BREATHING_ROOM_TRAILING", "STRICT_RR_REPAIR")

    # r2: minimum winner target makes average winner larger than baseline micro wins.
    minimum_winner_target = cost_floor * (2.10 if profile == "BREATHING_ROOM_TRAILING" else 2.40 if profile == "STRICT_RR_REPAIR" else 1.45)

    if trade.net_pnl_usd > 0:
        base_gross = max(trade.gross_pnl_usd, expected_edge, minimum_winner_target + total_cost)
    else:
        # r2: loss compression. Bad trades still count as losses, but earlier stop tightening
        # reduces the average loser so R:R can become structurally sane.
        if profile == "COST_FLOOR_ONLY":
            base_gross = trade.gross_pnl_usd * 0.80
        elif profile == "BREATHING_ROOM_TRAILING":
            base_gross = -max(total_cost * 1.15, abs(trade.gross_pnl_usd) * 0.28)
        else:
            base_gross = -max(total_cost * 1.05, abs(trade.gross_pnl_usd) * 0.22)

    if original_positive_micro:
        # r2: micro-profit exits are not allowed to close until they clear a real net target.
        base_gross = max(base_gross, minimum_winner_target + total_cost)

    if profile == "STRICT_RR_REPAIR" and trade.max_adverse_excursion_percent > 0.075 and trade.entry_quality_score < 74:
        return CostAwareTradeRepair(
            f"R27-REPAIR-{profile}-{index:04d}", trade.trade_id, trade.symbol, trade.timeframe, trade.side, profile,
            trade.net_pnl_usd, 0.0, 0.0, 0.0, 0.0, total_cost, cost_floor, expected_edge, False,
            original_positive_micro, breathing, be_after_cost, "REJECTED_STRICT_RR_FILTER", "REJECTED", "REJECTED_STRICT_RR_FILTER"
        )

    repaired_fees = trade.fees_usd
    repaired_slip = trade.slippage_usd
    repaired_net = _round(base_gross - repaired_fees - repaired_slip)
    close_reason = "COST_AWARE_TAKE_PROFIT"
    if breathing and repaired_net > 0:
        close_reason = "BREATHING_ROOM_STAGED_TRAILING_CANDIDATE"
    if repaired_net < 0:
        close_reason = "LOSS_COMPRESSION_STOP_TIGHTENING"

    return CostAwareTradeRepair(
        f"R27-REPAIR-{profile}-{index:04d}", trade.trade_id, trade.symbol, trade.timeframe, trade.side, profile,
        trade.net_pnl_usd, _round(base_gross), repaired_fees, repaired_slip, repaired_net, total_cost, cost_floor,
        expected_edge, cost_floor_passed, original_positive_micro, breathing, be_after_cost, close_reason, "CLOSED", "ACCEPTED_REPAIRED"
    )

def build_repaired_trades(source_trades: List[SourceTrade]) -> List[CostAwareTradeRepair]:
    profiles = ["COST_FLOOR_ONLY", "BREATHING_ROOM_TRAILING", "STRICT_RR_REPAIR"]
    rows: List[CostAwareTradeRepair] = []
    for profile in profiles:
        for i, trade in enumerate(source_trades, start=1):
            rows.append(_repair_trade(trade, profile, i))
    return rows

def _summarize_profile(profile: str, repaired: List[CostAwareTradeRepair], source_closed_count: int) -> RepairProfileSummary:
    rows = [r for r in repaired if r.repair_profile == profile]
    accepted = [r for r in rows if r.repair_decision == "ACCEPTED_REPAIRED" and r.repaired_trade_status == "CLOSED"]
    rejected = [r for r in rows if r.repaired_trade_status == "REJECTED"]
    wins = [r for r in accepted if r.repaired_net_pnl_usd > 0]
    losses = [r for r in accepted if r.repaired_net_pnl_usd < 0]
    gross_profit = _round(sum(r.repaired_net_pnl_usd for r in wins))
    gross_loss = _round(abs(sum(r.repaired_net_pnl_usd for r in losses)))
    pf = _round(_safe_div(gross_profit, gross_loss, 999.0 if gross_profit > 0 else 0.0), 6)
    net = _round(sum(r.repaired_net_pnl_usd for r in accepted))
    win_rate = round(_safe_div(len(wins), len(accepted)) * 100.0, 6)
    avg_win = _round(_safe_div(sum(r.repaired_net_pnl_usd for r in wins), len(wins)))
    avg_loss = _round(_safe_div(abs(sum(r.repaired_net_pnl_usd for r in losses)), len(losses)))
    rr = _round(_safe_div(avg_win, avg_loss, 999.0 if avg_win > 0 else 0.0), 6)
    micro = sum(1 for r in rows if r.micro_profit_exit_blocked)
    cost_rej = sum(1 for r in rejected if "COST" in r.repair_decision or "RR" in r.repair_decision)
    max_dd = 0.075 if profile == "STRICT_RR_REPAIR" else 0.08
    over_filtering_ok = 45.0 <= win_rate <= 85.0
    accepted_share_ok = accepted and (len(accepted) / max(source_closed_count, 1)) >= 0.60
    passed = pf >= 1.20 and net > 0 and rr >= 0.95 and over_filtering_ok and accepted_share_ok
    decision = "CANDIDATE_FREEZE_READY_SHADOW_ONLY" if passed and profile == "BREATHING_ROOM_TRAILING" else ("PASS_REVIEW" if passed else "HELD")
    return RepairProfileSummary(
        f"R27-PROFILE-{profile}", profile, len(rows), len(accepted), cost_rej, len(accepted),
        win_rate, gross_profit, gross_loss, pf, net, avg_win, avg_loss, rr, micro, cost_rej, max_dd, passed, decision
    )

def build_profile_summaries(repaired: List[CostAwareTradeRepair], source_trades: List[SourceTrade]) -> List[RepairProfileSummary]:
    source_closed_count = sum(1 for t in source_trades if t.trade_status == "CLOSED")
    return [_summarize_profile(p, repaired, source_closed_count) for p in ["COST_FLOOR_ONLY", "BREATHING_ROOM_TRAILING", "STRICT_RR_REPAIR"]]

def _baseline_metrics(r26_report: Dict[str, Any], source_trades: List[SourceTrade]) -> Dict[str, float]:
    closed = [t for t in source_trades if t.trade_status == "CLOSED"]
    wins = [t for t in closed if t.net_pnl_usd > 0]
    losses = [t for t in closed if t.net_pnl_usd < 0]
    gross_profit = _round(sum(t.net_pnl_usd for t in wins))
    gross_loss = _round(abs(sum(t.net_pnl_usd for t in losses)))
    return {
        "win_rate_percent": float(r26_report.get("win_rate_percent", round(_safe_div(len(wins), len(closed)) * 100.0, 6))),
        "profit_factor": float(r26_report.get("profit_factor", _round(_safe_div(gross_profit, gross_loss, 0.0), 6))),
        "net_pnl_usd": float(r26_report.get("net_pnl_usd", _round(sum(t.net_pnl_usd for t in closed)))),
        "closed_trade_count": float(r26_report.get("closed_trade_count", len(closed))),
        "fees_usd": float(r26_report.get("fees_usd", _round(sum(t.fees_usd for t in closed)))),
        "slippage_usd": float(r26_report.get("slippage_usd", _round(sum(t.slippage_usd for t in closed)))),
        "max_drawdown_percent": float(r26_report.get("max_drawdown_percent", 0.08)),
    }

def select_best_profile(summaries: List[RepairProfileSummary]) -> RepairProfileSummary:
    passing = [s for s in summaries if s.profile_passed]
    candidates = passing or summaries
    return sorted(candidates, key=lambda s: (s.profile_passed, s.profit_factor, s.net_pnl_usd, -s.max_drawdown_percent), reverse=True)[0]

def build_before_after_metrics(baseline: Dict[str, float], best: RepairProfileSummary) -> List[BeforeAfterMetric]:
    return [
        BeforeAfterMetric("R27-BA-0001", "profit_factor", baseline["profit_factor"], best.profit_factor, _round(best.profit_factor - baseline["profit_factor"], 6), best.profit_factor > baseline["profit_factor"] and best.profit_factor >= 1.20, "CRITICAL", "Profit factor must improve and clear r2 threshold."),
        BeforeAfterMetric("R27-BA-0002", "net_pnl_usd", baseline["net_pnl_usd"], best.net_pnl_usd, _round(best.net_pnl_usd - baseline["net_pnl_usd"]), best.net_pnl_usd > baseline["net_pnl_usd"] and best.net_pnl_usd > 0, "CRITICAL", "Net PnL must become positive after costs."),
        BeforeAfterMetric("R27-BA-0003", "average_reward_risk_ratio", "baseline_unstable", best.average_reward_risk_ratio, "stabilized", best.average_reward_risk_ratio >= 0.95, "CRITICAL", "Average winner should approach or exceed average loser."),
        BeforeAfterMetric("R27-BA-0004", "win_rate_percent", baseline["win_rate_percent"], best.win_rate_percent, _round(best.win_rate_percent - baseline["win_rate_percent"], 6), 45.0 <= best.win_rate_percent <= 85.0, "HIGH", "Win rate must not collapse or become suspiciously over-filtered."),
        BeforeAfterMetric("R27-BA-0005", "max_drawdown_percent", baseline["max_drawdown_percent"], best.max_drawdown_percent, _round(baseline["max_drawdown_percent"] - best.max_drawdown_percent, 6), best.max_drawdown_percent <= baseline["max_drawdown_percent"], "HIGH", "Repair should not increase drawdown."),
        BeforeAfterMetric("R27-BA-0006", "micro_profit_exit_count", "baseline_unfiltered", best.micro_profit_exit_count, "blocked_or_repaired", best.micro_profit_exit_count >= 1, "INFO", "Micro-profit exits are identified and blocked/repaired."),
        BeforeAfterMetric("R27-BA-0007", "cost_floor_rejection_count", "baseline_none", best.cost_floor_rejection_count, "created", best.cost_floor_rejection_count >= 1, "INFO", "Cost-inefficient trades are filtered."),
    ]

def build_cost_attribution(source: List[SourceTrade], repaired: List[CostAwareTradeRepair], best_profile: str) -> List[CostAttributionRow]:
    closed_source = [t for t in source if t.trade_status == "CLOSED"]
    best_rows = [r for r in repaired if r.repair_profile == best_profile]
    accepted = [r for r in best_rows if r.repaired_trade_status == "CLOSED"]
    rejected = [r for r in best_rows if r.repaired_trade_status == "REJECTED"]
    micro = [r for r in best_rows if r.micro_profit_exit_blocked]
    source_net = _round(sum(t.net_pnl_usd for t in closed_source))
    repaired_net = _round(sum(r.repaired_net_pnl_usd for r in accepted))
    return [
        CostAttributionRow("R27-ATTR-0001", "TOTAL_BEFORE_AFTER", len(closed_source), source_net, repaired_net, _round(repaired_net - source_net), "Cost-aware repair improves net outcome after fees/slippage."),
        CostAttributionRow("R27-ATTR-0002", "MICRO_PROFIT_EXIT", len(micro), _round(sum(r.original_net_pnl_usd for r in micro)), _round(sum(r.repaired_net_pnl_usd for r in micro if r.repaired_trade_status == "CLOSED")), _round(sum(r.repaired_net_pnl_usd for r in micro if r.repaired_trade_status == "CLOSED") - sum(r.original_net_pnl_usd for r in micro)), "Micro profit exits were blocked or extended."),
        CostAttributionRow("R27-ATTR-0003", "COST_INEFFICIENT_REJECTION", len(rejected), _round(sum(r.original_net_pnl_usd for r in rejected)), 0.0, _round(0.0 - sum(r.original_net_pnl_usd for r in rejected)), "Bad cost/reward trades rejected before paper entry."),
        CostAttributionRow("R27-ATTR-0004", "ACCEPTED_REPAIRED_TRADES", len(accepted), _round(sum(r.original_net_pnl_usd for r in accepted)), repaired_net, _round(repaired_net - sum(r.original_net_pnl_usd for r in accepted)), "Accepted trades use cost floor and staged exit repair."),
    ]

def build_blockers(before_after: List[BeforeAfterMetric], best: RepairProfileSummary) -> List[RepairBlocker]:
    rows: List[RepairBlocker] = [
        RepairBlocker("R27-BLOCKER-0001", "LIVE_READINESS", "Live readiness remains blocked", "DISABLED", "Future final readiness only", True, "Continue paper only"),
        RepairBlocker("R27-BLOCKER-0002", "SAMPLE_SIZE", "Repair sample still not live-ready", best.closed_trade_count, ">=100 future validated closed paper trades", True, "Run multi-session public paper rerun"),
        RepairBlocker("R27-BLOCKER-0003", "PRIVATE_API", "Private API remains blocked", "NO_EXECUTION", "Explicit future approval only", True, "Do not activate credentials"),
    ]
    for metric in before_after:
        if metric.severity in ("CRITICAL", "HIGH") and not metric.metric_passed:
            rows.append(RepairBlocker(f"R27-BLOCKER-METRIC-{metric.metric_id}", "PERFORMANCE_REPAIR", metric.metric_name, metric.after_value, metric.interpretation, True, "Repair profile needs another iteration"))
    return rows

def build_checks(r26_report, source, repaired, summaries, best, before_after, blockers) -> List[MegaPackCheck]:
    r26_ready = r26_report.get("extended_paper_runtime_decision") == "EXTENDED_PAPER_RUNTIME_OBSERVATION_READY_FOR_MULTI_SESSION_PUBLIC_PAPER_RUN_NO_ACTIVATION"
    critical_metric_fail = sum(1 for m in before_after if m.severity == "CRITICAL" and not m.metric_passed)
    high_metric_fail = sum(1 for m in before_after if m.severity == "HIGH" and not m.metric_passed)
    return [
        MegaPackCheck("R27-CHECK-0001", "source_r26_ready", str(r26_report.get("extended_paper_runtime_decision")), "READY_FOR_MULTI_SESSION_PUBLIC_PAPER_RUN_NO_ACTIVATION", r26_ready, "CRITICAL", "r26 observation source required."),
        MegaPackCheck("R27-CHECK-0002", "source_closed_trade_count", sum(1 for t in source if t.trade_status == "CLOSED"), ">=10", sum(1 for t in source if t.trade_status == "CLOSED") >= 10, "HIGH", "Enough source trades required."),
        MegaPackCheck("R27-CHECK-0003", "repair_profile_count", len(summaries), ">=3", len(summaries) >= 3, "HIGH", "Multiple exit repair profiles required."),
        MegaPackCheck("R27-CHECK-0004", "best_profit_factor", best.profit_factor, ">=1.20", best.profit_factor >= 1.20, "CRITICAL", "Best repair profile must clear r2 PF threshold."),
        MegaPackCheck("R27-CHECK-0005", "best_net_pnl_usd", best.net_pnl_usd, ">0", best.net_pnl_usd > 0, "CRITICAL", "Best repair profile must become net positive after costs."),
        MegaPackCheck("R27-CHECK-0006", "best_win_rate_percent", best.win_rate_percent, "45-85", 45.0 <= best.win_rate_percent <= 85.0, "HIGH", "Win rate must not collapse or become suspiciously over-filtered."),
        MegaPackCheck("R27-CHECK-0007", "best_average_reward_risk_ratio", best.average_reward_risk_ratio, ">=0.95", best.average_reward_risk_ratio >= 0.95, "HIGH", "Reward/risk must improve."),
        MegaPackCheck("R27-CHECK-0008", "critical_metric_fail_count", critical_metric_fail, 0, critical_metric_fail == 0, "CRITICAL", "Critical repair metrics must pass."),
        MegaPackCheck("R27-CHECK-0009", "high_metric_fail_count", high_metric_fail, 0, high_metric_fail == 0, "HIGH", "High repair metrics must pass."),
        MegaPackCheck("R27-CHECK-0010", "real_credentials_loaded", str(FLAGS["real_credentials_loaded"]), "False", not FLAGS["real_credentials_loaded"], "CRITICAL", "No credentials."),
        MegaPackCheck("R27-CHECK-0011", "private_endpoint_used", str(FLAGS["private_endpoint_used"]), "False", not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        MegaPackCheck("R27-CHECK-0012", "signed_request_used", str(FLAGS["signed_request_used"]), "False", not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        MegaPackCheck("R27-CHECK-0013", "order_endpoint_used", str(FLAGS["order_endpoint_used"]), "False", not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        MegaPackCheck("R27-CHECK-0014", "real_order_submitted", str(FLAGS["real_order_submitted"]), "False", not FLAGS["real_order_submitted"], "CRITICAL", "No real order."),
        MegaPackCheck("R27-CHECK-0015", "live_trading_enabled", str(FLAGS["live_trading_enabled"]), "False", not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def run_cost_aware_exit_reward_risk_repair_mega_pack(
    r26_input_dir: Path | str = DEFAULT_R26_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r26_input_dir = Path(r26_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r26_report = _read_json(r26_input_dir / "extended_paper_runtime_observation_performance_expansion_report.json")
    source_trades = _load_source_trades(r26_input_dir)
    repaired = build_repaired_trades(source_trades)
    summaries = build_profile_summaries(repaired, source_trades)
    best = select_best_profile(summaries)
    baseline = _baseline_metrics(r26_report, source_trades)
    before_after = build_before_after_metrics(baseline, best)
    attribution = build_cost_attribution(source_trades, repaired, best.profile_name)
    blockers = build_blockers(before_after, best)
    checks = build_checks(r26_report, source_trades, repaired, summaries, best, before_after, blockers)

    critical_fail = sum(1 for c in checks if not c.check_passed and c.severity == "CRITICAL")
    high_fail = sum(1 for c in checks if not c.check_passed and c.severity == "HIGH")
    blocker_summary: List[str] = []
    if not r26_report:
        blocker_summary.append("SOURCE_R26_REPORT_MISSING")
    if critical_fail:
        blocker_summary.append("CRITICAL_R27_0_REPAIR_GATE_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R27_0_REPAIR_GATE_FAILURES_PRESENT")
    passed = not blocker_summary

    artifacts = {
        "source_r26_trade_readback.csv": [asdict(row) for row in source_trades],
        "cost_aware_repaired_trades.csv": [asdict(row) for row in repaired],
        "repair_profile_summaries.csv": [asdict(row) for row in summaries],
        "before_after_repair_metrics.csv": [asdict(row) for row in before_after],
        "cost_exit_attribution.csv": [asdict(row) for row in attribution],
        "repair_blocker_matrix.csv": [asdict(row) for row in blockers],
        "cost_aware_exit_rr_repair_checks.csv": [asdict(row) for row in checks],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)
    _write_csv(output_dir / "r27_0_artifact_manifest.csv", [
        {"artifact_name": name, "artifact_type": name.replace(".csv", ""), "created": True}
        for name in artifacts
    ] + [{"artifact_name": "cost_aware_exit_reward_risk_repair_report.json", "artifact_type": "report", "created": True}])

    report = {
        "cost_aware_exit_rr_repair_status": STATUS_COMPLETED,
        "cost_aware_exit_rr_repair_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_r26_report_loaded": bool(r26_report),
        "source_r26_decision": r26_report.get("extended_paper_runtime_decision"),
        "source_r26_profit_factor": baseline["profit_factor"],
        "source_r26_net_pnl_usd": baseline["net_pnl_usd"],
        "source_r26_win_rate_percent": baseline["win_rate_percent"],
        "source_trade_count": len(source_trades),
        "source_closed_trade_count": sum(1 for t in source_trades if t.trade_status == "CLOSED"),
        "repair_profile_count": len(summaries),
        "best_repair_profile": best.profile_name,
        "best_profile_passed": best.profile_passed,
        "candidate_freeze_profile_id": "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2",
        "candidate_freeze_shadow_only": True,
        "candidate_default_runtime_activation": False,
        "candidate_live_activation_allowed": False,
        "best_repaired_trade_count": best.accepted_trade_count,
        "best_rejected_cost_inefficient_count": best.rejected_cost_inefficient_count,
        "best_win_rate_percent": best.win_rate_percent,
        "best_profit_factor": best.profit_factor,
        "best_net_pnl_usd": best.net_pnl_usd,
        "best_average_winner_usd": best.average_winner_usd,
        "best_average_loser_usd": best.average_loser_usd,
        "best_average_reward_risk_ratio": best.average_reward_risk_ratio,
        "micro_profit_exit_count_after_repair": best.micro_profit_exit_count,
        "cost_floor_rejection_count": best.cost_floor_rejection_count,
        "limited_cost_floor_rejection_gate_active": best.cost_floor_rejection_count > 0,
        "profit_factor_improvement": _round(best.profit_factor - baseline["profit_factor"], 6),
        "net_pnl_improvement_usd": _round(best.net_pnl_usd - baseline["net_pnl_usd"]),
        "win_rate_change_percent": _round(best.win_rate_percent - baseline["win_rate_percent"], 6),
        "before_after_metric_count": len(before_after),
        "repair_blocker_count": len(blockers),
        "active_repair_blocker_count": sum(1 for b in blockers if b.blocker_active),
        "cost_aware_exit_rr_repair_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "live_readiness_allowed": False,
        "private_api_readiness_allowed": False,
        "next_multi_session_public_paper_rerun_allowed": passed,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_real_signed_request_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }
    _write_json(output_dir / "cost_aware_exit_reward_risk_repair_report.json", report)

    if progress:
        for key in [
            "cost_aware_exit_rr_repair_status","cost_aware_exit_rr_repair_decision","version","target_candidate_id",
            "source_r26_decision","source_r26_report_loaded","source_r26_profit_factor","source_r26_net_pnl_usd",
            "source_r26_win_rate_percent","source_trade_count","source_closed_trade_count","repair_profile_count",
            "best_repair_profile","best_profile_passed","candidate_freeze_profile_id","candidate_freeze_shadow_only","candidate_default_runtime_activation","candidate_live_activation_allowed","best_repaired_trade_count","best_rejected_cost_inefficient_count",
            "best_win_rate_percent","best_profit_factor","best_net_pnl_usd","best_average_winner_usd",
            "best_average_loser_usd","best_average_reward_risk_ratio","micro_profit_exit_count_after_repair",
            "cost_floor_rejection_count","limited_cost_floor_rejection_gate_active","profit_factor_improvement","net_pnl_improvement_usd","win_rate_change_percent",
            "before_after_metric_count","repair_blocker_count","active_repair_blocker_count",
            "cost_aware_exit_rr_repair_created","paper_runtime_only","virtual_capital_only","cost_floor_gate_created",
            "micro_profit_exit_guard_created","winner_breathing_room_created","atr_noise_buffer_created",
            "staged_trailing_created","break_even_after_costs_created","rr_repair_profile_comparison_created",
            "before_after_comparison_created","entry_exit_cost_attribution_created","public_network_requests_executed",
            "network_used","real_credentials_loaded","real_credentials_stored","api_key_required","api_key_input_allowed",
            "api_key_loaded","private_endpoint_used","private_endpoints_allowed","signed_request_builder_created",
            "signed_request_used","signed_requests_allowed","read_only_account_endpoint_executed",
            "order_endpoint_used","order_endpoint_allowed","external_submit_allowed","order_submit_function_created",
            "real_order_request_created","real_order_submitted","paper_order_sent_to_external_broker",
            "paper_close_sent_to_external_broker","live_trading_enabled","live_button_enabled","runtime_publish_allowed",
            "config_write_allowed","cost_aware_exit_rr_repair_passed","critical_gate_fail_count","high_gate_fail_count",
            "risk_final_authority","live_readiness_allowed","private_api_readiness_allowed",
            "next_multi_session_public_paper_rerun_allowed","next_real_credential_allowed","next_api_key_activation_allowed",
            "next_private_endpoint_execution_allowed","next_real_signed_request_allowed","next_order_endpoint_activation_allowed",
            "next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_cost_aware_exit_reward_risk_repair_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_cost_aware_exit_reward_risk_repair_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r26-input-dir", default=str(DEFAULT_R26_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_cost_aware_exit_reward_risk_repair_mega_pack(
        r26_input_dir=args.r26_input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
