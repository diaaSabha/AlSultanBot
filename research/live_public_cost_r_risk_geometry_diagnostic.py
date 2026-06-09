"""
AlSultanBot r48.9-r3 - Live Public Cost-R / Risk Geometry Diagnostic.

Purpose:
    Diagnose whether r48.9-r1 live-public replay failed because the replay's
    risk geometry makes fees/slippage too large in R terms. This step reads the
    frozen r48.9-r1 replay trades and live public candles, reconstructs ATR and
    per-trade risk geometry, and writes diagnostic artifacts only.

Hard boundaries:
    - No repair.
    - No parameter changes.
    - No tuning.
    - No entry/exit/XGB/sizing changes.
    - No orders.
    - No paper start.
    - No live trading.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple
import csv
import json
import math

VERSION = "0.45.7.48-r48.9-r3"
PIPELINE_VERSION = "0.45.7.48"
STEP_NAME = "Live Public Cost-R / Risk Geometry Diagnostic"

# These reproduce r48.9-r1 frozen geometry for diagnosis only.
ROUND_TRIP_FEE_BPS = 20.0
SLIPPAGE_BPS_PER_SIDE = 2.0
TOTAL_COST_BPS = ROUND_TRIP_FEE_BPS + (SLIPPAGE_BPS_PER_SIDE * 2.0)
STOP_ATR_MULTIPLIER = 1.10
TARGET_R_MULTIPLIER = 1.35
MIN_STOP_PCT = 0.0025
ATR_PERIOD = 14

DEFAULT_SOURCE_DIR = Path("memory/live_public_pre_paper_profitability_replay_gate")
DEFAULT_R2_DIR = Path("memory/live_public_failure_attribution_component_breakdown")
DEFAULT_OUTPUT_DIR = Path("memory/live_public_cost_r_risk_geometry_diagnostic")

BOUNDARY_FLAGS = {
    "public_data_only": True,
    "live_public_market_data_used": True,
    "historical_file_replay_only": False,
    "frozen_pipeline_preserved": True,
    "no_repair_applied": True,
    "no_parameter_changes": True,
    "no_parameter_tuning_during_diagnostic": True,
    "parameter_tuning_during_replay": False,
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
}

@dataclass(frozen=True)
class CostRiskTradeDiagnostic:
    trade_id: str
    symbol: str
    interval: str
    entry_index: int
    exit_index: int
    entry_time: str
    exit_time: str
    direction: str
    regime: str
    entry_price: float
    exit_price: float
    stop_price: float
    target_price: float
    atr_value: float
    atr_pct_of_price: float
    risk: float
    risk_pct_of_price: float
    risk_source: str
    floor_risk: float
    atr_risk: float
    gross_r: float
    fee_r: float
    slippage_r: float
    cost_r: float
    net_r: float
    target_r: float
    stop_r: float
    win_net_r_if_target: float
    loss_net_r_if_stop: float
    required_break_even_win_rate: float
    cost_to_target_r_ratio: float
    exit_reason: str
    cost_r_bucket: str
    break_even_bucket: str
    diagnostic: str

@dataclass(frozen=True)
class SymbolCostRiskSummary:
    symbol: str
    trade_count: int
    floor_activated_count: int
    floor_activated_percent: float
    avg_atr_pct_of_price: float
    median_atr_pct_of_price: float
    avg_risk_pct_of_price: float
    median_risk_pct_of_price: float
    avg_cost_r: float
    median_cost_r: float
    p90_cost_r: float
    avg_required_break_even_win_rate: float
    total_gross_r: float
    total_cost_r: float
    total_net_r: float
    diagnostic: str

@dataclass(frozen=True)
class CostRiskGeometryReport:
    r48_9_r3_status: str
    r48_9_r3_decision: str
    version: str
    pipeline_version: str
    source_r48_9_r1_report_loaded: bool
    source_r48_9_r1_trades_loaded: bool
    source_r48_9_r1_candles_loaded: bool
    source_r48_9_r2_report_loaded: bool
    source_r48_9_r1_replay_gate_passed: bool
    source_r48_9_r1_blocker_count: int
    source_r48_9_r1_blocker_summary: List[str]
    attribution_trade_count: int
    diagnostic_trade_count: int
    candle_count: int
    symbol_count: int
    interval_count: int
    floor_activated_trade_count: int
    floor_activated_percent: float
    atr_based_trade_count: int
    atr_based_trade_percent: float
    average_cost_r: float
    median_cost_r: float
    p75_cost_r: float
    p90_cost_r: float
    max_cost_r: float
    cost_r_above_0_25_percent: float
    cost_r_above_0_50_percent: float
    cost_r_above_0_75_percent: float
    cost_r_above_0_90_percent: float
    average_required_break_even_win_rate: float
    median_required_break_even_win_rate: float
    p90_required_break_even_win_rate: float
    break_even_win_rate_above_0_60_percent: float
    break_even_win_rate_above_0_70_percent: float
    break_even_win_rate_above_0_80_percent: float
    average_atr_pct_of_price: float
    median_atr_pct_of_price: float
    average_risk_pct_of_price: float
    median_risk_pct_of_price: float
    cost_r_geometry_diagnostic_created: bool
    symbol_cost_r_summary_created: bool
    cost_r_bucket_summary_created: bool
    risk_source_summary_created: bool
    floor_dominant_risk_geometry_detected: bool
    cost_r_excessive_geometry_detected: bool
    break_even_math_unfavorable_detected: bool
    atr_unit_anomaly_detected: bool
    primary_diagnostic: str
    next_repair_step_allowed: bool
    next_controlled_paper_pilot_start_package_allowed: bool
    blocker_summary: List[str]
    output_dir: str
    r48_9_r3_report_path: str
    # hard boundaries
    public_data_only: bool
    live_public_market_data_used: bool
    historical_file_replay_only: bool
    frozen_pipeline_preserved: bool
    no_repair_applied: bool
    no_parameter_changes: bool
    no_parameter_tuning_during_diagnostic: bool
    parameter_tuning_during_replay: bool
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


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value in (None, ""):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value in (None, ""):
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _safe_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "pass", "passed", "approved"}
    return bool(value)


def _read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _write_csv(path: Path, rows: Sequence[Mapping[str, Any]] | Sequence[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    first = rows[0]
    if hasattr(first, "__dataclass_fields__"):
        dict_rows = [asdict(row) for row in rows]  # type: ignore[arg-type]
    else:
        dict_rows = [dict(row) for row in rows]  # type: ignore[arg-type]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(dict_rows[0].keys()))
        writer.writeheader()
        writer.writerows(dict_rows)


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = asdict(data) if hasattr(data, "__dataclass_fields__") else data
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)


def _percentile(values: Sequence[float], q: float) -> float:
    clean = sorted(v for v in values if math.isfinite(v))
    if not clean:
        return 0.0
    if len(clean) == 1:
        return clean[0]
    pos = (len(clean) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return clean[lo]
    return clean[lo] + (clean[hi] - clean[lo]) * (pos - lo)


def _avg(values: Sequence[float]) -> float:
    clean = [v for v in values if math.isfinite(v)]
    return sum(clean) / len(clean) if clean else 0.0


def _share(values: Sequence[float], predicate) -> float:
    clean = [v for v in values if math.isfinite(v)]
    if not clean:
        return 0.0
    return sum(1 for v in clean if predicate(v)) / len(clean)


def _atr_from_candle_rows(rows: Sequence[Mapping[str, str]], period: int = ATR_PERIOD) -> Dict[Tuple[str, str, int], float]:
    grouped: Dict[Tuple[str, str], List[Dict[str, str]]] = {}
    for row in rows:
        symbol = str(row.get("symbol", "")).upper()
        interval = str(row.get("interval", ""))
        if not symbol or not interval:
            continue
        grouped.setdefault((symbol, interval), []).append(dict(row))
    out: Dict[Tuple[str, str, int], float] = {}
    for (symbol, interval), items in grouped.items():
        ordered = sorted(items, key=lambda r: _safe_int(r.get("open_time_ms")))
        trs: List[float] = []
        prev_close: Optional[float] = None
        for row in ordered:
            high = _safe_float(row.get("high"))
            low = _safe_float(row.get("low"))
            close = _safe_float(row.get("close"))
            tr = max(high - low, 0.0)
            if prev_close is not None:
                tr = max(tr, abs(high - prev_close), abs(low - prev_close))
            trs.append(tr)
            prev_close = close
        atrs: List[float] = []
        for idx, tr in enumerate(trs):
            if idx == 0:
                atrs.append(tr)
            elif idx < period:
                atrs.append(sum(trs[: idx + 1]) / (idx + 1))
            else:
                atrs.append((atrs[-1] * (period - 1) + tr) / period)
        for idx, atr in enumerate(atrs):
            out[(symbol, interval, idx)] = atr
    return out


def _cost_bucket(cost_r: float) -> str:
    if cost_r >= 0.90:
        return "COST_R_GE_0_90"
    if cost_r >= 0.75:
        return "COST_R_0_75_TO_0_90"
    if cost_r >= 0.50:
        return "COST_R_0_50_TO_0_75"
    if cost_r >= 0.25:
        return "COST_R_0_25_TO_0_50"
    return "COST_R_LT_0_25"


def _be_bucket(be: float) -> str:
    if be >= 0.80:
        return "BE_WIN_RATE_GE_80"
    if be >= 0.70:
        return "BE_WIN_RATE_70_TO_80"
    if be >= 0.60:
        return "BE_WIN_RATE_60_TO_70"
    return "BE_WIN_RATE_LT_60"


def _diagnostic_label(cost_r: float, required_be: float, risk_source: str, atr_pct: float) -> str:
    labels: List[str] = []
    if risk_source == "FLOOR_BASED":
        labels.append("FLOOR_BASED_RISK")
    if cost_r >= 0.90:
        labels.append("COST_R_EXTREME")
    elif cost_r >= 0.50:
        labels.append("COST_R_HIGH")
    if required_be >= 0.80:
        labels.append("BREAK_EVEN_UNREALISTIC")
    elif required_be >= 0.70:
        labels.append("BREAK_EVEN_STRESSED")
    if atr_pct <= 0.00001:
        labels.append("ATR_UNIT_OR_ZERO_ANOMALY")
    return "+".join(labels) if labels else "GEOMETRY_ACCEPTABLE_FOR_DIAGNOSTIC"


def build_trade_diagnostics(trade_rows: Sequence[Mapping[str, str]], candle_rows: Sequence[Mapping[str, str]]) -> List[CostRiskTradeDiagnostic]:
    atr_map = _atr_from_candle_rows(candle_rows)
    diagnostics: List[CostRiskTradeDiagnostic] = []
    for row in trade_rows:
        symbol = str(row.get("symbol", "")).upper()
        interval = str(row.get("interval", ""))
        entry_index = _safe_int(row.get("entry_index"))
        entry_price = _safe_float(row.get("entry_price"))
        stop_price = _safe_float(row.get("stop_price"))
        target_price = _safe_float(row.get("target_price"))
        risk = _safe_float(row.get("risk_per_unit"), abs(entry_price - stop_price))
        if risk <= 0 or entry_price <= 0:
            continue
        atr_value = atr_map.get((symbol, interval, entry_index), 0.0)
        floor_risk = entry_price * MIN_STOP_PCT
        atr_risk = atr_value * STOP_ATR_MULTIPLIER
        # Tolerance avoids false labels caused by r48.9-r1 CSV rounding.
        risk_source = "FLOOR_BASED" if floor_risk >= atr_risk - max(1e-12, entry_price * 1e-10) else "ATR_BASED"
        gross_r = _safe_float(row.get("gross_r"))
        fee_r = _safe_float(row.get("fee_r"))
        slippage_r = _safe_float(row.get("slippage_r"))
        cost_r = fee_r + slippage_r
        # Reconstruct if absent.
        if cost_r <= 0:
            cost_r = (entry_price * (TOTAL_COST_BPS / 10000.0)) / risk
            fee_r = (entry_price * (ROUND_TRIP_FEE_BPS / 10000.0)) / risk
            slippage_r = (entry_price * ((SLIPPAGE_BPS_PER_SIDE * 2.0) / 10000.0)) / risk
        net_r = _safe_float(row.get("net_r"), gross_r - cost_r)
        target_r = abs(target_price - entry_price) / risk if risk > 0 else TARGET_R_MULTIPLIER
        stop_r = abs(entry_price - stop_price) / risk if risk > 0 else 1.0
        win_net_r_if_target = target_r - cost_r
        loss_net_r_if_stop = stop_r + cost_r
        denom = win_net_r_if_target + loss_net_r_if_stop
        required_be = (loss_net_r_if_stop / denom) if denom > 0 and win_net_r_if_target > 0 else 1.0
        atr_pct = atr_value / entry_price if entry_price > 0 else 0.0
        risk_pct = risk / entry_price if entry_price > 0 else 0.0
        diagnostics.append(CostRiskTradeDiagnostic(
            trade_id=str(row.get("trade_id", f"{symbol}-{entry_index}")),
            symbol=symbol,
            interval=interval,
            entry_index=entry_index,
            exit_index=_safe_int(row.get("exit_index")),
            entry_time=str(row.get("entry_time", "")),
            exit_time=str(row.get("exit_time", "")),
            direction=str(row.get("direction", "")),
            regime=str(row.get("regime", "")),
            entry_price=round(entry_price, 10),
            exit_price=round(_safe_float(row.get("exit_price")), 10),
            stop_price=round(stop_price, 10),
            target_price=round(target_price, 10),
            atr_value=round(atr_value, 10),
            atr_pct_of_price=round(atr_pct, 10),
            risk=round(risk, 10),
            risk_pct_of_price=round(risk_pct, 10),
            risk_source=risk_source,
            floor_risk=round(floor_risk, 10),
            atr_risk=round(atr_risk, 10),
            gross_r=round(gross_r, 8),
            fee_r=round(fee_r, 8),
            slippage_r=round(slippage_r, 8),
            cost_r=round(cost_r, 8),
            net_r=round(net_r, 8),
            target_r=round(target_r, 8),
            stop_r=round(stop_r, 8),
            win_net_r_if_target=round(win_net_r_if_target, 8),
            loss_net_r_if_stop=round(loss_net_r_if_stop, 8),
            required_break_even_win_rate=round(required_be, 8),
            cost_to_target_r_ratio=round((cost_r / target_r) if target_r > 0 else 0.0, 8),
            exit_reason=str(row.get("exit_reason", "")),
            cost_r_bucket=_cost_bucket(cost_r),
            break_even_bucket=_be_bucket(required_be),
            diagnostic=_diagnostic_label(cost_r, required_be, risk_source, atr_pct),
        ))
    return diagnostics


def _summary_by_bucket(items: Sequence[CostRiskTradeDiagnostic], field: str) -> List[Dict[str, Any]]:
    groups: Dict[str, List[CostRiskTradeDiagnostic]] = {}
    for item in items:
        groups.setdefault(str(getattr(item, field)), []).append(item)
    rows: List[Dict[str, Any]] = []
    for bucket, group in sorted(groups.items()):
        rows.append({
            "dimension": field,
            "bucket": bucket,
            "trade_count": len(group),
            "trade_share_percent": round(len(group) / len(items) * 100.0, 6) if items else 0.0,
            "avg_cost_r": round(_avg([g.cost_r for g in group]), 8),
            "median_cost_r": round(_percentile([g.cost_r for g in group], 0.5), 8),
            "avg_required_break_even_win_rate": round(_avg([g.required_break_even_win_rate for g in group]), 8),
            "total_gross_r": round(sum(g.gross_r for g in group), 8),
            "total_cost_r": round(sum(g.cost_r for g in group), 8),
            "total_net_r": round(sum(g.net_r for g in group), 8),
        })
    return rows


def symbol_summary(items: Sequence[CostRiskTradeDiagnostic]) -> List[SymbolCostRiskSummary]:
    groups: Dict[str, List[CostRiskTradeDiagnostic]] = {}
    for item in items:
        groups.setdefault(item.symbol, []).append(item)
    rows: List[SymbolCostRiskSummary] = []
    for symbol, group in sorted(groups.items()):
        cost_rs = [g.cost_r for g in group]
        atr_pcts = [g.atr_pct_of_price for g in group]
        risk_pcts = [g.risk_pct_of_price for g in group]
        floor_count = sum(1 for g in group if g.risk_source == "FLOOR_BASED")
        avg_cost = _avg(cost_rs)
        avg_be = _avg([g.required_break_even_win_rate for g in group])
        diagnostic = "SYMBOL_COST_R_EXTREME" if avg_cost >= 0.75 else ("SYMBOL_COST_R_HIGH" if avg_cost >= 0.50 else "SYMBOL_COST_R_MODERATE")
        rows.append(SymbolCostRiskSummary(
            symbol=symbol,
            trade_count=len(group),
            floor_activated_count=floor_count,
            floor_activated_percent=round(floor_count / len(group) * 100.0, 6),
            avg_atr_pct_of_price=round(_avg(atr_pcts), 10),
            median_atr_pct_of_price=round(_percentile(atr_pcts, 0.5), 10),
            avg_risk_pct_of_price=round(_avg(risk_pcts), 10),
            median_risk_pct_of_price=round(_percentile(risk_pcts, 0.5), 10),
            avg_cost_r=round(avg_cost, 8),
            median_cost_r=round(_percentile(cost_rs, 0.5), 8),
            p90_cost_r=round(_percentile(cost_rs, 0.9), 8),
            avg_required_break_even_win_rate=round(avg_be, 8),
            total_gross_r=round(sum(g.gross_r for g in group), 8),
            total_cost_r=round(sum(g.cost_r for g in group), 8),
            total_net_r=round(sum(g.net_r for g in group), 8),
            diagnostic=diagnostic,
        ))
    return rows


def _build_report(source_report: Dict[str, Any], r2_report: Dict[str, Any], trade_rows: Sequence[Mapping[str, str]], candle_rows: Sequence[Mapping[str, str]], diagnostics: Sequence[CostRiskTradeDiagnostic], out: Path, blockers: List[str]) -> CostRiskGeometryReport:
    cost_rs = [d.cost_r for d in diagnostics]
    be_rates = [d.required_break_even_win_rate for d in diagnostics]
    atr_pcts = [d.atr_pct_of_price for d in diagnostics]
    risk_pcts = [d.risk_pct_of_price for d in diagnostics]
    floor_count = sum(1 for d in diagnostics if d.risk_source == "FLOOR_BASED")
    diag_count = len(diagnostics)
    floor_pct = (floor_count / diag_count) if diag_count else 0.0
    atr_based_count = diag_count - floor_count
    cost_ge_50 = _share(cost_rs, lambda v: v >= 0.50)
    cost_ge_75 = _share(cost_rs, lambda v: v >= 0.75)
    cost_ge_90 = _share(cost_rs, lambda v: v >= 0.90)
    be_ge_70 = _share(be_rates, lambda v: v >= 0.70)
    be_ge_80 = _share(be_rates, lambda v: v >= 0.80)
    # ATR unit anomaly: not an automatic failure if ATR is small, but very close to zero across many trades is suspicious.
    atr_unit_anomaly = diag_count > 0 and _percentile(atr_pcts, 0.5) <= 0.00001
    floor_dominant = floor_pct >= 0.60
    cost_excessive = cost_ge_50 >= 0.50 or _percentile(cost_rs, 0.5) >= 0.50
    be_unfavorable = be_ge_70 >= 0.50 or _avg(be_rates) >= 0.70
    if atr_unit_anomaly:
        primary = "ATR_UNIT_ANOMALY_DETECTED"
    elif floor_dominant and cost_excessive and be_unfavorable:
        primary = "FLOOR_DOMINANT_COST_R_GEOMETRY_CONFIRMED"
    elif cost_excessive and be_unfavorable:
        primary = "COST_R_GEOMETRY_CONFIRMED_AS_PRIMARY_FAILURE_CANDIDATE"
    elif cost_excessive:
        primary = "COST_R_ELEVATED_REQUIRES_REPAIR_REVIEW"
    else:
        primary = "COST_R_NOT_PRIMARY_ENTRY_OR_EXIT_REPAIR_REQUIRED"
    source_blockers = source_report.get("blocker_summary", []) if isinstance(source_report.get("blocker_summary", []), list) else []
    source_r48_9_r1_loaded = bool(source_report)
    report_path = out / "r48_9_r3_cost_r_risk_geometry_report.json"
    passed = bool(diag_count > 0 and not blockers)
    return CostRiskGeometryReport(
        r48_9_r3_status="LIVE_PUBLIC_COST_R_RISK_GEOMETRY_DIAGNOSTIC_COMPLETED" if passed else "LIVE_PUBLIC_COST_R_RISK_GEOMETRY_DIAGNOSTIC_HELD_SOURCE_DATA_REQUIRED",
        r48_9_r3_decision="COST_R_RISK_GEOMETRY_DIAGNOSTIC_READY_FOR_REVIEW_NO_REPAIR_APPLIED" if passed else "SOURCE_R48_9_R1_TRADES_AND_CANDLES_REQUIRED",
        version=VERSION,
        pipeline_version=PIPELINE_VERSION,
        source_r48_9_r1_report_loaded=source_r48_9_r1_loaded,
        source_r48_9_r1_trades_loaded=bool(trade_rows),
        source_r48_9_r1_candles_loaded=bool(candle_rows),
        source_r48_9_r2_report_loaded=bool(r2_report),
        source_r48_9_r1_replay_gate_passed=_safe_bool(source_report.get("replay_gate_passed")),
        source_r48_9_r1_blocker_count=len(source_blockers),
        source_r48_9_r1_blocker_summary=[str(x) for x in source_blockers],
        attribution_trade_count=len(trade_rows),
        diagnostic_trade_count=diag_count,
        candle_count=len(candle_rows),
        symbol_count=len({d.symbol for d in diagnostics}),
        interval_count=len({d.interval for d in diagnostics}),
        floor_activated_trade_count=floor_count,
        floor_activated_percent=round(floor_pct * 100.0, 6),
        atr_based_trade_count=atr_based_count,
        atr_based_trade_percent=round((atr_based_count / diag_count * 100.0) if diag_count else 0.0, 6),
        average_cost_r=round(_avg(cost_rs), 8),
        median_cost_r=round(_percentile(cost_rs, 0.5), 8),
        p75_cost_r=round(_percentile(cost_rs, 0.75), 8),
        p90_cost_r=round(_percentile(cost_rs, 0.90), 8),
        max_cost_r=round(max(cost_rs) if cost_rs else 0.0, 8),
        cost_r_above_0_25_percent=round(_share(cost_rs, lambda v: v >= 0.25) * 100.0, 6),
        cost_r_above_0_50_percent=round(cost_ge_50 * 100.0, 6),
        cost_r_above_0_75_percent=round(cost_ge_75 * 100.0, 6),
        cost_r_above_0_90_percent=round(cost_ge_90 * 100.0, 6),
        average_required_break_even_win_rate=round(_avg(be_rates), 8),
        median_required_break_even_win_rate=round(_percentile(be_rates, 0.5), 8),
        p90_required_break_even_win_rate=round(_percentile(be_rates, 0.90), 8),
        break_even_win_rate_above_0_60_percent=round(_share(be_rates, lambda v: v >= 0.60) * 100.0, 6),
        break_even_win_rate_above_0_70_percent=round(be_ge_70 * 100.0, 6),
        break_even_win_rate_above_0_80_percent=round(be_ge_80 * 100.0, 6),
        average_atr_pct_of_price=round(_avg(atr_pcts), 10),
        median_atr_pct_of_price=round(_percentile(atr_pcts, 0.5), 10),
        average_risk_pct_of_price=round(_avg(risk_pcts), 10),
        median_risk_pct_of_price=round(_percentile(risk_pcts, 0.5), 10),
        cost_r_geometry_diagnostic_created=bool(diagnostics),
        symbol_cost_r_summary_created=bool(diagnostics),
        cost_r_bucket_summary_created=bool(diagnostics),
        risk_source_summary_created=bool(diagnostics),
        floor_dominant_risk_geometry_detected=floor_dominant,
        cost_r_excessive_geometry_detected=cost_excessive,
        break_even_math_unfavorable_detected=be_unfavorable,
        atr_unit_anomaly_detected=atr_unit_anomaly,
        primary_diagnostic=primary,
        next_repair_step_allowed=passed,
        next_controlled_paper_pilot_start_package_allowed=False,
        blocker_summary=blockers,
        output_dir=str(out),
        r48_9_r3_report_path=str(report_path),
        **BOUNDARY_FLAGS,
    )


def run_live_public_cost_r_risk_geometry_diagnostic(
    source_dir: str | Path = DEFAULT_SOURCE_DIR,
    source_r2_dir: str | Path = DEFAULT_R2_DIR,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> CostRiskGeometryReport:
    source = Path(source_dir)
    source_r2 = Path(source_r2_dir)
    out = Path(output_dir)
    if out.exists() and any(out.iterdir()) and not overwrite_output:
        raise FileExistsError(f"Output directory already contains files: {out}")
    out.mkdir(parents=True, exist_ok=True)
    report_path = source / "r48_9_r1_live_public_replay_report.json"
    trades_path = source / "r48_9_r1_replay_trades.csv"
    candles_path = source / "r48_9_r1_live_public_candles.csv"
    r2_report_path = source_r2 / "r48_9_r2_failure_attribution_report.json"
    blockers: List[str] = []
    source_report: Dict[str, Any] = {}
    r2_report: Dict[str, Any] = {}
    if report_path.exists():
        source_report = _read_json(report_path)
    else:
        blockers.append("SOURCE_R48_9_R1_REPORT_NOT_FOUND")
    if r2_report_path.exists():
        r2_report = _read_json(r2_report_path)
    # r2 is useful context, not required.
    trade_rows = _read_csv(trades_path)
    candle_rows = _read_csv(candles_path)
    if not trade_rows:
        blockers.append("SOURCE_R48_9_R1_TRADES_NOT_FOUND")
    if not candle_rows:
        blockers.append("SOURCE_R48_9_R1_LIVE_PUBLIC_CANDLES_NOT_FOUND")
    diagnostics = build_trade_diagnostics(trade_rows, candle_rows) if trade_rows and candle_rows else []
    if trade_rows and candle_rows and not diagnostics:
        blockers.append("COST_R_GEOMETRY_DIAGNOSTICS_EMPTY")
    if progress:
        print(f"r48_9_r3_progress=loaded_trades:{len(trade_rows)}")
        print(f"r48_9_r3_progress=loaded_candles:{len(candle_rows)}")
        print(f"r48_9_r3_progress=diagnostic_trades:{len(diagnostics)}")
    _write_csv(out / "r48_9_r3_trade_cost_r_geometry.csv", diagnostics)
    _write_csv(out / "r48_9_r3_symbol_cost_r_summary.csv", symbol_summary(diagnostics))
    _write_csv(out / "r48_9_r3_cost_r_bucket_summary.csv", _summary_by_bucket(diagnostics, "cost_r_bucket"))
    _write_csv(out / "r48_9_r3_risk_source_summary.csv", _summary_by_bucket(diagnostics, "risk_source"))
    _write_csv(out / "r48_9_r3_break_even_bucket_summary.csv", _summary_by_bucket(diagnostics, "break_even_bucket"))
    report = _build_report(source_report, r2_report, trade_rows, candle_rows, diagnostics, out, blockers)
    _write_json(out / "r48_9_r3_cost_r_risk_geometry_report.json", report)
    if progress:
        for key, value in asdict(report).items():
            print(f"{key}={value}")
    return report
