
"""
AlSultanBot r48.9-r2 - Live Public Failure Attribution + Component Contribution Breakdown.

Purpose:
    Explain why r48.9-r1 live-public pre-paper profitability replay failed before
    any remediation, paper pilot start, parameter tuning, or order path is allowed.

This step is diagnostic only:
    - Reads r48.9-r1 replay report and replay trades.
    - Produces component-level failure attribution.
    - Recommends which component should be repaired first.
    - Does not change thresholds, retrain XGBoost, modify sizing, or start paper trading.

Hard boundaries:
    - No Parameter Changes.
    - No Tuning.
    - No Orders.
    - No Paper Start.
    - No API key.
    - No private endpoints.
    - No signed requests.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple
import csv
import json
import math
from collections import defaultdict

VERSION = "0.45.7.48-r48.9-r2"
PIPELINE_VERSION = "0.45.7.48"
STEP_NAME = "Live Public Failure Attribution + Component Contribution Breakdown"

DEFAULT_SOURCE_REPORT = Path("memory/live_public_pre_paper_profitability_replay_gate/r48_9_r1_live_public_replay_report.json")
DEFAULT_SOURCE_TRADES = Path("memory/live_public_pre_paper_profitability_replay_gate/r48_9_r1_replay_trades.csv")
DEFAULT_OUTPUT_DIR = Path("memory/live_public_failure_attribution_component_breakdown")

BOUNDARY_FLAGS = {
    "public_data_only": True,
    "live_public_market_data_used": True,
    "historical_file_replay_only": False,
    "no_parameter_changes": True,
    "no_parameter_tuning_during_attribution": True,
    "frozen_pipeline_preserved": True,
    "real_credentials_loaded": False,
    "api_key_required": False,
    "api_key_used": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "sizing_modified": False,
    "xgb_retrained": False,
    "parameter_tuning_during_replay": False,
}

FAILURE_TO_COMPONENT = {
    "PROFIT_FACTOR_GATE_FAILED": ("EXIT_INTELLIGENCE", 18),
    "EXPECTANCY_R_GATE_FAILED": ("ENTRY_QUALITY", 18),
    "WIN_RATE_GATE_FAILED": ("ENTRY_QUALITY", 14),
    "MAX_DRAWDOWN_GATE_FAILED": ("EXIT_INTELLIGENCE", 14),
    "FALSE_ENTRY_RATE_GATE_FAILED": ("ENTRY_QUALITY", 16),
    "SYMBOL_PROFIT_CONCENTRATION_GATE_FAILED": ("SYMBOL_SELECTION_CONCENTRATION", 12),
    "REGIME_PROFIT_CONCENTRATION_GATE_FAILED": ("REGIME_SPECIFIC_BEHAVIOR", 12),
    "SYMBOL_NON_NEGATIVE_RATE_GATE_FAILED": ("SYMBOL_SELECTION_CONCENTRATION", 12),
    "MINIMUM_TRADE_COUNT_GATE_FAILED": ("SAMPLE_COVERAGE", 10),
    "TOP_SYMBOL_TRADE_CONCENTRATION_GATE_FAILED": ("SYMBOL_SELECTION_CONCENTRATION", 10),
}

@dataclass(frozen=True)
class SourceReplayStatus:
    report_loaded: bool
    trades_loaded: bool
    report_path: str
    trades_path: str
    source_version: str
    source_replay_gate_passed: bool
    source_live_public_market_data_used: bool
    source_frozen_pipeline_used: bool
    source_no_parameter_tuning: bool
    closed_replay_trade_count: int
    blocker_summary: List[str] = field(default_factory=list)

@dataclass(frozen=True)
class TradeRow:
    trade_id: str
    symbol: str
    interval: str
    direction: str
    regime: str
    exit_reason: str
    net_r: float
    gross_r: float
    fee_r: float
    slippage_r: float
    entry_score: float
    probability_score: float
    no_trade_allowed: bool
    entry_time: str = ""
    exit_time: str = ""

@dataclass(frozen=True)
class AttributionRow:
    dimension: str
    bucket: str
    trade_count: int
    win_rate: float
    total_net_r: float
    expectancy_r: float
    gross_r: float
    cost_r: float
    false_entry_rate: float
    loss_share_percent: float
    diagnostic: str

@dataclass(frozen=True)
class ComponentContribution:
    component: str
    severity_score: float
    primary_evidence: str
    affected_gate_count: int
    related_blockers: List[str]
    suggested_next_action: str

@dataclass(frozen=True)
class FailureAttributionReport:
    r48_9_r2_status: str
    r48_9_r2_decision: str
    version: str
    pipeline_version: str
    source_r48_9_r1_report_loaded: bool
    source_r48_9_r1_trades_loaded: bool
    source_r48_9_r1_replay_gate_passed: bool
    source_live_public_market_data_used: bool
    source_frozen_pipeline_used: bool
    source_no_parameter_tuning: bool
    closed_replay_trade_count: int
    source_blocker_count: int
    source_blocker_summary: List[str]
    attribution_trade_count: int
    component_count: int
    top_failure_component: str
    top_failure_component_score: float
    entry_failure_score: float
    exit_failure_score: float
    probability_mapping_failure_score: float
    no_trade_failure_score: float
    regime_failure_score: float
    symbol_concentration_failure_score: float
    cost_failure_score: float
    sample_quality_failure_score: float
    failure_attribution_created: bool
    component_breakdown_created: bool
    symbol_breakdown_created: bool
    regime_breakdown_created: bool
    probability_bucket_breakdown_created: bool
    entry_score_bucket_breakdown_created: bool
    exit_reason_breakdown_created: bool
    cost_impact_breakdown_created: bool
    remediation_plan_created: bool
    next_repair_step_allowed: bool
    next_controlled_paper_pilot_start_package_allowed: bool
    no_parameter_changes: bool
    no_parameter_tuning_during_attribution: bool
    frozen_pipeline_preserved: bool
    public_data_only: bool
    live_public_market_data_used: bool
    historical_file_replay_only: bool
    real_credentials_loaded: bool
    api_key_required: bool
    api_key_used: bool
    private_endpoint_used: bool
    signed_request_used: bool
    account_endpoint_used: bool
    order_endpoint_used: bool
    withdrawal_endpoint_used: bool
    paper_order_created: bool
    real_order_created: bool
    paper_trading_started: bool
    live_trading: bool
    sizing_modified: bool
    xgb_retrained: bool
    parameter_tuning_during_replay: bool
    r48_9_r2_passed: bool
    blocker_summary: List[str]
    output_dir: str
    r48_9_r2_report_path: str


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y"}
    return bool(value)


def _to_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v) for v in value]
    if isinstance(value, tuple):
        return [str(v) for v in value]
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped or stripped == "[]":
            return []
        if stripped.startswith("[") and stripped.endswith("]"):
            try:
                parsed = json.loads(stripped.replace("'", '"'))
                if isinstance(parsed, list):
                    return [str(v) for v in parsed]
            except Exception:
                pass
        return [stripped]
    return [str(value)]


def load_source_replay_report(report_path: str | Path, trades_path: str | Path) -> SourceReplayStatus:
    report_path = Path(report_path)
    trades_path = Path(trades_path)
    blockers: List[str] = []
    if not report_path.exists():
        blockers.append("SOURCE_R48_9_R1_REPORT_NOT_FOUND")
        return SourceReplayStatus(False, trades_path.exists(), str(report_path), str(trades_path), "", False, False, False, False, 0, blockers)
    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
    except Exception as exc:
        blockers.append(f"SOURCE_R48_9_R1_REPORT_READ_FAILED:{type(exc).__name__}")
        return SourceReplayStatus(True, trades_path.exists(), str(report_path), str(trades_path), "", False, False, False, False, 0, blockers)
    source_blockers = _to_list(data.get("blocker_summary"))
    blockers.extend(source_blockers)
    return SourceReplayStatus(
        report_loaded=True,
        trades_loaded=trades_path.exists(),
        report_path=str(report_path),
        trades_path=str(trades_path),
        source_version=str(data.get("version", "")),
        source_replay_gate_passed=_to_bool(data.get("replay_gate_passed", False)),
        source_live_public_market_data_used=_to_bool(data.get("live_public_market_data_used", False)),
        source_frozen_pipeline_used=_to_bool(data.get("frozen_pipeline_used", False)),
        source_no_parameter_tuning=_to_bool(data.get("no_parameter_tuning_during_replay", False)) and not _to_bool(data.get("parameter_tuning_during_replay", False)),
        closed_replay_trade_count=int(_to_float(data.get("closed_replay_trade_count", 0), 0)),
        blocker_summary=blockers,
    )


def read_replay_trades(trades_path: str | Path) -> List[TradeRow]:
    path = Path(trades_path)
    if not path.exists() or path.stat().st_size == 0:
        return []
    rows: List[TradeRow] = []
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for i, row in enumerate(reader):
            rows.append(TradeRow(
                trade_id=str(row.get("trade_id") or f"TRADE-{i:06d}"),
                symbol=str(row.get("symbol") or "UNKNOWN"),
                interval=str(row.get("interval") or "UNKNOWN"),
                direction=str(row.get("direction") or "UNKNOWN"),
                regime=str(row.get("regime") or "UNKNOWN"),
                exit_reason=str(row.get("exit_reason") or "UNKNOWN"),
                net_r=_to_float(row.get("net_r")),
                gross_r=_to_float(row.get("gross_r")),
                fee_r=abs(_to_float(row.get("fee_r"))),
                slippage_r=abs(_to_float(row.get("slippage_r"))),
                entry_score=_to_float(row.get("entry_score")),
                probability_score=_to_float(row.get("probability_score")),
                no_trade_allowed=_to_bool(row.get("no_trade_allowed", True)),
                entry_time=str(row.get("entry_time") or ""),
                exit_time=str(row.get("exit_time") or ""),
            ))
    return rows


def _bucket_probability(p: float) -> str:
    if p < 0.45: return "P_LT_0_45"
    if p < 0.55: return "P_0_45_0_55"
    if p < 0.65: return "P_0_55_0_65"
    if p < 0.75: return "P_0_65_0_75"
    return "P_GE_0_75"


def _bucket_score(s: float) -> str:
    if s < 0.45: return "SCORE_LT_0_45"
    if s < 0.55: return "SCORE_0_45_0_55"
    if s < 0.65: return "SCORE_0_55_0_65"
    if s < 0.75: return "SCORE_0_65_0_75"
    return "SCORE_GE_0_75"


def _make_attribution(dimension: str, bucketed: Mapping[str, Sequence[TradeRow]], all_loss_abs: float) -> List[AttributionRow]:
    rows: List[AttributionRow] = []
    for bucket, trades in sorted(bucketed.items()):
        n = len(trades)
        if not n: continue
        wins = sum(1 for t in trades if t.net_r > 0)
        total = sum(t.net_r for t in trades)
        gross = sum(t.gross_r for t in trades)
        cost = sum(t.fee_r + t.slippage_r for t in trades)
        false_entries = sum(1 for t in trades if t.net_r <= 0)
        bucket_loss_abs = abs(sum(t.net_r for t in trades if t.net_r < 0))
        loss_share = (bucket_loss_abs / all_loss_abs * 100.0) if all_loss_abs > 0 else 0.0
        exp = total / n
        if exp < 0:
            diag = "NEGATIVE_EXPECTANCY_BUCKET"
        elif false_entries / n > 0.5:
            diag = "HIGH_FALSE_ENTRY_BUCKET"
        elif cost > max(0.001, abs(gross) * 0.35):
            diag = "HIGH_COST_DRAG_BUCKET"
        else:
            diag = "OBSERVE"
        rows.append(AttributionRow(dimension, bucket, n, round(wins/n, 8), round(total, 8), round(exp, 8), round(gross, 8), round(cost, 8), round(false_entries/n, 8), round(loss_share, 8), diag))
    rows.sort(key=lambda r: (r.expectancy_r, -r.trade_count))
    return rows


def build_attribution_rows(trades: Sequence[TradeRow]) -> Dict[str, List[AttributionRow]]:
    all_loss_abs = abs(sum(t.net_r for t in trades if t.net_r < 0))
    buckets: Dict[str, Dict[str, List[TradeRow]]] = {
        "symbol": defaultdict(list),
        "regime": defaultdict(list),
        "probability_bucket": defaultdict(list),
        "entry_score_bucket": defaultdict(list),
        "exit_reason": defaultdict(list),
        "direction": defaultdict(list),
    }
    for t in trades:
        buckets["symbol"][t.symbol].append(t)
        buckets["regime"][t.regime].append(t)
        buckets["probability_bucket"][_bucket_probability(t.probability_score)].append(t)
        buckets["entry_score_bucket"][_bucket_score(t.entry_score)].append(t)
        buckets["exit_reason"][t.exit_reason].append(t)
        buckets["direction"][t.direction].append(t)
    return {dim: _make_attribution(dim, mapping, all_loss_abs) for dim, mapping in buckets.items()}


def _score_from_rows(rows: Sequence[AttributionRow], target_dims: Sequence[str], multiplier: float = 1.0) -> float:
    score = 0.0
    for r in rows:
        if r.dimension in target_dims:
            if r.expectancy_r < 0:
                score += min(25.0, abs(r.expectancy_r) * 20.0) * min(1.0, r.trade_count / 20.0)
            if r.false_entry_rate > 0.45:
                score += (r.false_entry_rate - 0.45) * 25.0 * min(1.0, r.trade_count / 20.0)
            if r.loss_share_percent > 35:
                score += 8.0
    return round(score * multiplier, 6)


def build_component_contributions(status: SourceReplayStatus, trades: Sequence[TradeRow], attr: Mapping[str, Sequence[AttributionRow]]) -> List[ComponentContribution]:
    raw_scores: Dict[str, float] = defaultdict(float)
    blockers = list(status.blocker_summary)
    for b in blockers:
        component, score = FAILURE_TO_COMPONENT.get(b, ("UNKNOWN_COMPONENT", 4))
        raw_scores[component] += score
    all_attr = [r for rows in attr.values() for r in rows]
    raw_scores["ENTRY_QUALITY"] += _score_from_rows(all_attr, ["entry_score_bucket", "direction"], 1.15)
    raw_scores["PROBABILITY_TO_ACTION_MAPPING"] += _score_from_rows(all_attr, ["probability_bucket"], 1.30)
    raw_scores["REGIME_SPECIFIC_BEHAVIOR"] += _score_from_rows(all_attr, ["regime"], 1.20)
    raw_scores["SYMBOL_SELECTION_CONCENTRATION"] += _score_from_rows(all_attr, ["symbol"], 1.20)
    raw_scores["EXIT_INTELLIGENCE"] += _score_from_rows(all_attr, ["exit_reason"], 1.20)
    if trades:
        cost_total = sum(t.fee_r + t.slippage_r for t in trades)
        gross_abs = sum(abs(t.gross_r) for t in trades)
        cost_killed = sum(1 for t in trades if t.gross_r > 0 and t.net_r <= 0)
        if gross_abs and cost_total / gross_abs > 0.22:
            raw_scores["COST_SLIPPAGE_DRAG"] += 18
        if cost_killed:
            raw_scores["COST_SLIPPAGE_DRAG"] += min(20, cost_killed * 2)
        no_trade_missed = sum(1 for t in trades if t.no_trade_allowed and t.net_r < 0)
        if no_trade_missed / max(1, len(trades)) > 0.35:
            raw_scores["NO_TRADE_INTELLIGENCE"] += 16
        high_prob_losses = sum(1 for t in trades if t.probability_score >= 0.65 and t.net_r < 0)
        if high_prob_losses / max(1, len(trades)) > 0.20:
            raw_scores["PROBABILITY_TO_ACTION_MAPPING"] += 18
    if status.closed_replay_trade_count < 100:
        raw_scores["SAMPLE_COVERAGE"] += 12
    actions = {
        "ENTRY_QUALITY": "Build an entry failure drilldown before changing thresholds: compare losing entries by location, entry score bucket, and post-entry adverse excursion.",
        "EXIT_INTELLIGENCE": "Audit exits and R-multiple lifecycle first: identify whether stops, targets, max-hold, or drawdown expansion caused the negative expectancy.",
        "PROBABILITY_TO_ACTION_MAPPING": "Review XGB probability-to-action mapping: test high-probability buckets against realized R before allowing probability to approve entries.",
        "REGIME_SPECIFIC_BEHAVIOR": "Split policy by regime: block or isolate regimes with negative expectancy before any broad repair.",
        "SYMBOL_SELECTION_CONCENTRATION": "Restrict or re-rank symbols with persistent negative contribution and check whether profits are concentrated in one instrument.",
        "COST_SLIPPAGE_DRAG": "Measure gross-to-net edge decay and do not repair entry before verifying that costs are not killing marginal trades.",
        "NO_TRADE_INTELLIGENCE": "Analyze missed vetoes: losing trades that passed no-trade should become the first no-trade taxonomy repair set.",
        "SAMPLE_COVERAGE": "Extend live-public replay sample only; do not tune parameters to overcome insufficient sample.",
        "UNKNOWN_COMPONENT": "Inspect raw blockers and source report before remediation.",
    }
    rows: List[ComponentContribution] = []
    for comp, score in sorted(raw_scores.items(), key=lambda kv: kv[1], reverse=True):
        related = [b for b in blockers if FAILURE_TO_COMPONENT.get(b, (None,))[0] == comp]
        evidence = related[0] if related else "derived_from_trade_bucket_attribution"
        rows.append(ComponentContribution(comp, round(score, 6), evidence, len(related), related, actions.get(comp, actions["UNKNOWN_COMPONENT"])))
    return rows


def _write_csv(path: Path, rows: Sequence[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    first = rows[0]
    if hasattr(first, "__dataclass_fields__"):
        data = [asdict(r) for r in rows]
    elif isinstance(first, dict):
        data = list(rows)  # type: ignore[arg-type]
    else:
        data = [dict(r) for r in rows]  # type: ignore[arg-type]
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(data[0].keys()))
        writer.writeheader()
        writer.writerows(data)


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if hasattr(payload, "__dataclass_fields__"):
        obj = asdict(payload)
    else:
        obj = payload
    path.write_text(json.dumps(obj, indent=2, sort_keys=True), encoding="utf-8")


def run_live_public_failure_attribution_component_breakdown(
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    source_report_path: str | Path = DEFAULT_SOURCE_REPORT,
    source_trades_path: str | Path = DEFAULT_SOURCE_TRADES,
    overwrite_output: bool = False,
    progress: bool = False,
) -> FailureAttributionReport:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    report_path = out / "r48_9_r2_failure_attribution_report.json"
    status = load_source_replay_report(source_report_path, source_trades_path)
    if progress:
        print("r48_9_r2_progress=loaded_source_r48_9_r1")
    trades = read_replay_trades(source_trades_path) if status.trades_loaded else []
    if progress:
        print(f"r48_9_r2_progress=loaded_replay_trades:{len(trades)}")
    blockers: List[str] = []
    if not status.report_loaded:
        blockers.append("SOURCE_R48_9_R1_REPORT_REQUIRED")
    if not status.source_live_public_market_data_used:
        blockers.append("SOURCE_R48_9_R1_NOT_LIVE_PUBLIC")
    if not status.source_frozen_pipeline_used:
        blockers.append("SOURCE_R48_9_R1_NOT_FROZEN_PIPELINE")
    if not status.source_no_parameter_tuning:
        blockers.append("SOURCE_R48_9_R1_PARAMETER_TUNING_NOT_CLEAN")
    if not status.trades_loaded:
        blockers.append("SOURCE_R48_9_R1_REPLAY_TRADES_REQUIRED")
    if not trades:
        blockers.append("ATTRIBUTION_REPLAY_TRADES_EMPTY")

    attr = build_attribution_rows(trades) if trades else {"symbol": [], "regime": [], "probability_bucket": [], "entry_score_bucket": [], "exit_reason": [], "direction": []}
    components = build_component_contributions(status, trades, attr) if status.report_loaded else []
    top = components[0] if components else ComponentContribution("NONE", 0.0, "no_components", 0, [], "Run r48.9-r1 first.")
    component_scores = {c.component: c.severity_score for c in components}

    attribution_created = bool(status.report_loaded and trades and components)
    decision = "LIVE_PUBLIC_FAILURE_ATTRIBUTION_READY_FOR_REMEDIATION_PLANNING" if attribution_created else "LIVE_PUBLIC_FAILURE_ATTRIBUTION_HELD_SOURCE_REPLAY_REQUIRED"
    step_status = "LIVE_PUBLIC_FAILURE_ATTRIBUTION_COMPONENT_BREAKDOWN_COMPLETED" if attribution_created else "LIVE_PUBLIC_FAILURE_ATTRIBUTION_COMPONENT_BREAKDOWN_HELD"

    flat_rows = [r for rows in attr.values() for r in rows]
    _write_csv(out / "r48_9_r2_failure_component_contributions.csv", components)
    _write_csv(out / "r48_9_r2_failure_attribution_all_buckets.csv", flat_rows)
    _write_csv(out / "r48_9_r2_symbol_breakdown.csv", attr.get("symbol", []))
    _write_csv(out / "r48_9_r2_regime_breakdown.csv", attr.get("regime", []))
    _write_csv(out / "r48_9_r2_probability_bucket_breakdown.csv", attr.get("probability_bucket", []))
    _write_csv(out / "r48_9_r2_entry_score_bucket_breakdown.csv", attr.get("entry_score_bucket", []))
    _write_csv(out / "r48_9_r2_exit_reason_breakdown.csv", attr.get("exit_reason", []))
    cost_rows = [{
        "trade_count": len(trades),
        "total_gross_r": round(sum(t.gross_r for t in trades), 8),
        "total_net_r": round(sum(t.net_r for t in trades), 8),
        "total_fee_r": round(sum(t.fee_r for t in trades), 8),
        "total_slippage_r": round(sum(t.slippage_r for t in trades), 8),
        "gross_positive_net_negative_count": sum(1 for t in trades if t.gross_r > 0 and t.net_r <= 0),
    }]
    _write_csv(out / "r48_9_r2_cost_impact_breakdown.csv", cost_rows)
    remediation_rows = [{"priority_rank": i+1, **asdict(c)} for i, c in enumerate(components[:10])]
    _write_csv(out / "r48_9_r2_remediation_priority_plan.csv", remediation_rows)

    final_blockers = blockers
    report = FailureAttributionReport(
        r48_9_r2_status=step_status,
        r48_9_r2_decision=decision,
        version=VERSION,
        pipeline_version=PIPELINE_VERSION,
        source_r48_9_r1_report_loaded=status.report_loaded,
        source_r48_9_r1_trades_loaded=status.trades_loaded,
        source_r48_9_r1_replay_gate_passed=status.source_replay_gate_passed,
        source_live_public_market_data_used=status.source_live_public_market_data_used,
        source_frozen_pipeline_used=status.source_frozen_pipeline_used,
        source_no_parameter_tuning=status.source_no_parameter_tuning,
        closed_replay_trade_count=status.closed_replay_trade_count or len(trades),
        source_blocker_count=len(status.blocker_summary),
        source_blocker_summary=status.blocker_summary,
        attribution_trade_count=len(trades),
        component_count=len(components),
        top_failure_component=top.component,
        top_failure_component_score=top.severity_score,
        entry_failure_score=round(component_scores.get("ENTRY_QUALITY", 0.0), 6),
        exit_failure_score=round(component_scores.get("EXIT_INTELLIGENCE", 0.0), 6),
        probability_mapping_failure_score=round(component_scores.get("PROBABILITY_TO_ACTION_MAPPING", 0.0), 6),
        no_trade_failure_score=round(component_scores.get("NO_TRADE_INTELLIGENCE", 0.0), 6),
        regime_failure_score=round(component_scores.get("REGIME_SPECIFIC_BEHAVIOR", 0.0), 6),
        symbol_concentration_failure_score=round(component_scores.get("SYMBOL_SELECTION_CONCENTRATION", 0.0), 6),
        cost_failure_score=round(component_scores.get("COST_SLIPPAGE_DRAG", 0.0), 6),
        sample_quality_failure_score=round(component_scores.get("SAMPLE_COVERAGE", 0.0), 6),
        failure_attribution_created=attribution_created,
        component_breakdown_created=bool(components),
        symbol_breakdown_created=bool(attr.get("symbol")),
        regime_breakdown_created=bool(attr.get("regime")),
        probability_bucket_breakdown_created=bool(attr.get("probability_bucket")),
        entry_score_bucket_breakdown_created=bool(attr.get("entry_score_bucket")),
        exit_reason_breakdown_created=bool(attr.get("exit_reason")),
        cost_impact_breakdown_created=bool(trades),
        remediation_plan_created=bool(remediation_rows),
        next_repair_step_allowed=attribution_created,
        next_controlled_paper_pilot_start_package_allowed=False,
        r48_9_r2_passed=attribution_created,
        blocker_summary=final_blockers,
        output_dir=str(out),
        r48_9_r2_report_path=str(report_path),
        **BOUNDARY_FLAGS,
    )
    _write_json(report_path, report)
    if progress:
        print("r48_9_r2_progress=wrote_failure_attribution")
    return report


def report_to_cli_lines(report: FailureAttributionReport) -> List[str]:
    data = asdict(report)
    order = [
        "r48_9_r2_status", "r48_9_r2_decision", "version", "pipeline_version",
        "source_r48_9_r1_report_loaded", "source_r48_9_r1_trades_loaded", "source_r48_9_r1_replay_gate_passed",
        "source_live_public_market_data_used", "source_frozen_pipeline_used", "source_no_parameter_tuning",
        "closed_replay_trade_count", "source_blocker_count", "source_blocker_summary", "attribution_trade_count",
        "component_count", "top_failure_component", "top_failure_component_score", "entry_failure_score",
        "exit_failure_score", "probability_mapping_failure_score", "no_trade_failure_score", "regime_failure_score",
        "symbol_concentration_failure_score", "cost_failure_score", "sample_quality_failure_score",
        "failure_attribution_created", "component_breakdown_created", "symbol_breakdown_created", "regime_breakdown_created",
        "probability_bucket_breakdown_created", "entry_score_bucket_breakdown_created", "exit_reason_breakdown_created",
        "cost_impact_breakdown_created", "remediation_plan_created", "next_repair_step_allowed",
        "next_controlled_paper_pilot_start_package_allowed", "no_parameter_changes", "no_parameter_tuning_during_attribution",
        "frozen_pipeline_preserved", "public_data_only", "live_public_market_data_used", "historical_file_replay_only",
        "real_credentials_loaded", "api_key_required", "api_key_used", "private_endpoint_used", "signed_request_used",
        "account_endpoint_used", "order_endpoint_used", "withdrawal_endpoint_used", "paper_order_created", "real_order_created",
        "paper_trading_started", "live_trading", "sizing_modified", "xgb_retrained", "parameter_tuning_during_replay",
        "r48_9_r2_passed", "blocker_summary", "output_dir", "r48_9_r2_report_path",
    ]
    return [f"{key}={data[key]}" for key in order]
