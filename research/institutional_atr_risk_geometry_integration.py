
"""
AlSultanBot r48.9-r7 — Institutional ATR Risk Geometry Integration Diagnostic
Version: 0.45.7.48-r48.9-r7

Purpose
-------
Diagnostic-only integration of r48.9-r6-r1 institutional ATR into risk geometry math.
This module recalculates risk distance, effective floor risk, cost_r, break-even win-rate,
and floor activation using:
  1) legacy simple high-low ATR baseline,
  2) institutional Wilder/RMA ATR from r48.9-r6-r1,
  3) institutional adaptive ATR from r48.9-r6-r1.

Strict exclusions
-----------------
No runtime publishing, no orders, no paper start, no entry changes, no exit changes,
no XGBoost changes, no sizing changes, no symbol filtering changes, no parameter tuning.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from statistics import mean, median
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
import csv
import json
import math

from research.institutional_atr_engine import (
    ATRConfig,
    ATRRow,
    Candle,
    compute_institutional_atr_rows,
    load_candles_from_csv,
)

VERSION = "0.45.7.48-r48.9-r7"
STEP_NAME = "Institutional ATR Risk Geometry Integration Diagnostic"

DEFAULT_SOURCE_REPORT_PATH = Path("memory/institutional_atr_engine_hardening/r48_9_r6_r1_institutional_atr_hardening_report.json")
DEFAULT_SOURCE_CANDLES_PATH = Path("memory/institutional_atr_engine_hardening/r48_9_r6_r1_source_live_public_candles.csv")
DEFAULT_OUTPUT_DIR = Path("memory/institutional_atr_risk_geometry_integration_diagnostic")

SAFETY_FLAGS = {
    "public_data_only": True,
    "diagnostic_only": True,
    "historical_file_replay_only": True,
    "network_used": False,
    "public_network_requests_executed": False,
    "api_key_required": False,
    "api_key_used": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "runtime_parameters_published": False,
    "runtime_publish_allowed": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "paper_start_suggested": False,
    "no_parameter_changes": True,
    "no_parameter_tuning": True,
    "no_repair_applied": True,
    "entry_logic_changed": False,
    "exit_logic_changed": False,
    "xgb_retrained": False,
    "sizing_modified": False,
    "symbol_filtering_changed": False,
    "risk_engine_final_authority": True,
}

@dataclass(frozen=True)
class RiskGeometryConfig:
    # These are diagnostic contract constants carried from the existing cost-geometry track.
    # They are not runtime parameters and are not published anywhere.
    round_trip_cost_bps: float = 20.0
    current_min_risk_pct_floor: float = 0.20
    target_reward_r: float = 1.35
    risk_atr_multiple: float = 1.0
    legacy_atr_lookback: int = 14
    preferred_interval: str = "1h"
    max_candidate_median_cost_r: float = 0.50
    max_candidate_floor_activation_percent: float = 10.0
    max_candidate_break_even_win_rate_percent: float = 65.0

@dataclass
class ATRModeMetrics:
    raw_risk_pct: Optional[float]
    effective_risk_pct: Optional[float]
    floor_activated: Optional[bool]
    cost_r: Optional[float]
    break_even_win_rate_percent: Optional[float]

@dataclass
class RiskGeometryRow:
    symbol: str
    interval: str
    open_time: int
    close: float
    volatility_state_final: str
    shock_flag: bool
    legacy_simple_hl_atr_price: Optional[float]
    legacy_raw_risk_pct: Optional[float]
    legacy_effective_risk_pct: Optional[float]
    legacy_floor_activated: Optional[bool]
    legacy_cost_r: Optional[float]
    legacy_break_even_win_rate_percent: Optional[float]
    institutional_rma_atr_price: Optional[float]
    institutional_rma_raw_risk_pct: Optional[float]
    institutional_rma_effective_risk_pct: Optional[float]
    institutional_rma_floor_activated: Optional[bool]
    institutional_rma_cost_r: Optional[float]
    institutional_rma_break_even_win_rate_percent: Optional[float]
    institutional_adaptive_atr_price: Optional[float]
    institutional_adaptive_raw_risk_pct: Optional[float]
    institutional_adaptive_effective_risk_pct: Optional[float]
    institutional_adaptive_floor_activated: Optional[bool]
    institutional_adaptive_cost_r: Optional[float]
    institutional_adaptive_break_even_win_rate_percent: Optional[float]
    source_institutional_warmup_complete: bool
    geometry_contract_ok: bool


def _round(value: Optional[float], ndigits: int = 10) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return round(float(value), ndigits)


def _percent(numerator: int, denominator: int) -> float:
    return round((numerator / denominator * 100.0), 6) if denominator else 0.0


def _median(values: Iterable[Optional[float]], ndigits: int = 10) -> Optional[float]:
    cleaned = [float(v) for v in values if v is not None and not math.isnan(float(v)) and not math.isinf(float(v))]
    return round(median(cleaned), ndigits) if cleaned else None


def _mean(values: Iterable[Optional[float]], ndigits: int = 10) -> Optional[float]:
    cleaned = [float(v) for v in values if v is not None and not math.isnan(float(v)) and not math.isinf(float(v))]
    return round(mean(cleaned), ndigits) if cleaned else None


def _read_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _write_json(data: Dict[str, object], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True)


def _write_dict_rows(rows: Sequence[Dict[str, object]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: List[str] = []
    for row in rows:
        for key in row.keys():
            if key not in fieldnames:
                fieldnames.append(key)
    if not fieldnames:
        fieldnames = ["empty"]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _write_dataclass_rows(rows: Sequence[RiskGeometryRow], path: Path) -> None:
    _write_dict_rows([asdict(row) for row in rows], path)


def _group_candles(candles: Sequence[Candle]) -> Dict[Tuple[str, str], List[Candle]]:
    groups: Dict[Tuple[str, str], List[Candle]] = {}
    for candle in candles:
        groups.setdefault((candle.symbol, candle.interval), []).append(candle)
    for key in groups:
        groups[key] = sorted(groups[key], key=lambda c: c.open_time)
    return groups


def compute_legacy_simple_high_low_atr(
    candles: Sequence[Candle],
    lookback: int = 14,
) -> Dict[Tuple[str, str, int], Optional[float]]:
    """Legacy diagnostic baseline: rolling mean of high-low only, no gaps, no capping."""
    out: Dict[Tuple[str, str, int], Optional[float]] = {}
    for (symbol, interval), group in _group_candles(candles).items():
        ranges: List[float] = []
        for candle in group:
            ranges.append(max(0.0, candle.high - candle.low))
            value = mean(ranges[-lookback:]) if len(ranges) >= lookback else None
            out[(symbol, interval, candle.open_time)] = value
    return out


def compute_mode_metrics(atr_price: Optional[float], close: float, cfg: RiskGeometryConfig) -> ATRModeMetrics:
    if atr_price is None or atr_price <= 0 or close <= 0:
        return ATRModeMetrics(None, None, None, None, None)
    raw_risk_pct = (atr_price * cfg.risk_atr_multiple / close) * 100.0
    floor_activated = raw_risk_pct < cfg.current_min_risk_pct_floor
    effective_risk_pct = max(raw_risk_pct, cfg.current_min_risk_pct_floor)
    effective_risk_bps = effective_risk_pct * 100.0
    cost_r = cfg.round_trip_cost_bps / effective_risk_bps if effective_risk_bps > 0 else None
    break_even = ((1.0 + cost_r) / (1.0 + cfg.target_reward_r)) * 100.0 if cost_r is not None else None
    return ATRModeMetrics(
        raw_risk_pct=_round(raw_risk_pct),
        effective_risk_pct=_round(effective_risk_pct),
        floor_activated=floor_activated,
        cost_r=_round(cost_r),
        break_even_win_rate_percent=_round(break_even, 6),
    )


def build_risk_geometry_rows(
    candles: Sequence[Candle],
    cfg: Optional[RiskGeometryConfig] = None,
    atr_cfg: Optional[ATRConfig] = None,
) -> List[RiskGeometryRow]:
    cfg = cfg or RiskGeometryConfig()
    institutional_rows = compute_institutional_atr_rows(candles, cfg=atr_cfg, cap_mode="hybrid")
    legacy_atr = compute_legacy_simple_high_low_atr(candles, lookback=cfg.legacy_atr_lookback)
    out: List[RiskGeometryRow] = []

    for atr_row in institutional_rows:
        key = (atr_row.symbol, atr_row.interval, atr_row.open_time)
        legacy_price = legacy_atr.get(key)
        legacy = compute_mode_metrics(legacy_price, atr_row.close, cfg)
        rma = compute_mode_metrics(atr_row.risk_scalar_atr_price, atr_row.close, cfg)
        adaptive = compute_mode_metrics(atr_row.adaptive_atr_price, atr_row.close, cfg)
        geometry_contract_ok = bool(
            atr_row.risk_scalar_contract_ok
            and (rma.raw_risk_pct is None or rma.raw_risk_pct >= 0)
            and (adaptive.raw_risk_pct is None or adaptive.raw_risk_pct >= 0)
        )
        out.append(RiskGeometryRow(
            symbol=atr_row.symbol,
            interval=atr_row.interval,
            open_time=atr_row.open_time,
            close=_round(atr_row.close, 8) or 0.0,
            volatility_state_final=atr_row.volatility_state_final,
            shock_flag=atr_row.shock_flag,
            legacy_simple_hl_atr_price=_round(legacy_price, 10),
            legacy_raw_risk_pct=legacy.raw_risk_pct,
            legacy_effective_risk_pct=legacy.effective_risk_pct,
            legacy_floor_activated=legacy.floor_activated,
            legacy_cost_r=legacy.cost_r,
            legacy_break_even_win_rate_percent=legacy.break_even_win_rate_percent,
            institutional_rma_atr_price=_round(atr_row.risk_scalar_atr_price, 10),
            institutional_rma_raw_risk_pct=rma.raw_risk_pct,
            institutional_rma_effective_risk_pct=rma.effective_risk_pct,
            institutional_rma_floor_activated=rma.floor_activated,
            institutional_rma_cost_r=rma.cost_r,
            institutional_rma_break_even_win_rate_percent=rma.break_even_win_rate_percent,
            institutional_adaptive_atr_price=_round(atr_row.adaptive_atr_price, 10),
            institutional_adaptive_raw_risk_pct=adaptive.raw_risk_pct,
            institutional_adaptive_effective_risk_pct=adaptive.effective_risk_pct,
            institutional_adaptive_floor_activated=adaptive.floor_activated,
            institutional_adaptive_cost_r=adaptive.cost_r,
            institutional_adaptive_break_even_win_rate_percent=adaptive.break_even_win_rate_percent,
            source_institutional_warmup_complete=atr_row.warmup_complete,
            geometry_contract_ok=geometry_contract_ok,
        ))
    return out


def summarize_mode_interval(
    rows: Sequence[RiskGeometryRow],
    mode: str,
    interval: str,
    cfg: RiskGeometryConfig,
) -> Dict[str, object]:
    prefix = {
        "legacy_simple_hl": "legacy",
        "institutional_rma": "institutional_rma",
        "institutional_adaptive": "institutional_adaptive",
    }[mode]
    selected = [r for r in rows if r.interval == interval and r.source_institutional_warmup_complete]
    if not selected:
        return {
            "atr_mode": mode,
            "interval": interval,
            "row_count": 0,
            "geometry_candidate_passed": False,
            "blocker_summary": ["NO_WARMUP_ROWS"],
        }

    raw_attr = f"{prefix}_raw_risk_pct"
    eff_attr = f"{prefix}_effective_risk_pct"
    floor_attr = f"{prefix}_floor_activated"
    cost_attr = f"{prefix}_cost_r"
    be_attr = f"{prefix}_break_even_win_rate_percent"

    valid = [r for r in selected if getattr(r, cost_attr) is not None]
    floor_count = sum(1 for r in valid if getattr(r, floor_attr) is True)
    contract_fail = sum(1 for r in valid if not r.geometry_contract_ok)
    median_cost = _median(getattr(r, cost_attr) for r in valid)
    median_be = _median((getattr(r, be_attr) for r in valid), ndigits=6)
    floor_activation = _percent(floor_count, len(valid))
    shock_count = sum(1 for r in valid if r.shock_flag)

    blockers: List[str] = []
    if not valid:
        blockers.append("NO_VALID_COST_R_ROWS")
    if contract_fail:
        blockers.append("GEOMETRY_CONTRACT_FAILURE")
    if median_cost is None or median_cost > cfg.max_candidate_median_cost_r:
        blockers.append("MEDIAN_COST_R_ABOVE_GATE")
    if median_be is None or median_be > cfg.max_candidate_break_even_win_rate_percent:
        blockers.append("BREAK_EVEN_WIN_RATE_ABOVE_GATE")
    if floor_activation > cfg.max_candidate_floor_activation_percent:
        blockers.append("FLOOR_ACTIVATION_ABOVE_GATE")

    return {
        "atr_mode": mode,
        "interval": interval,
        "row_count": len(valid),
        "symbol_count": len(set(r.symbol for r in valid)),
        "median_raw_risk_pct": _median(getattr(r, raw_attr) for r in valid),
        "median_effective_risk_pct": _median(getattr(r, eff_attr) for r in valid),
        "average_effective_risk_pct": _mean(getattr(r, eff_attr) for r in valid),
        "median_cost_r": median_cost,
        "average_cost_r": _mean(getattr(r, cost_attr) for r in valid),
        "median_break_even_win_rate_percent": median_be,
        "floor_activation_count": floor_count,
        "floor_activation_percent": floor_activation,
        "shock_flag_count": shock_count,
        "shock_flag_percent": _percent(shock_count, len(valid)),
        "geometry_contract_failure_count": contract_fail,
        "median_cost_r_gate": cfg.max_candidate_median_cost_r,
        "floor_activation_gate_percent": cfg.max_candidate_floor_activation_percent,
        "break_even_gate_percent": cfg.max_candidate_break_even_win_rate_percent,
        "geometry_candidate_passed": len(blockers) == 0,
        "blocker_summary": blockers,
    }


def build_summary(rows: Sequence[RiskGeometryRow], cfg: RiskGeometryConfig) -> List[Dict[str, object]]:
    intervals = sorted(set(r.interval for r in rows), key=lambda x: {"5m": 0, "15m": 1, "1h": 2}.get(x, 99))
    modes = ["legacy_simple_hl", "institutional_rma", "institutional_adaptive"]
    return [summarize_mode_interval(rows, mode, interval, cfg) for interval in intervals for mode in modes]


def build_mode_comparison(summary_rows: Sequence[Dict[str, object]], cfg: RiskGeometryConfig) -> List[Dict[str, object]]:
    by_key = {(str(r.get("interval")), str(r.get("atr_mode"))): r for r in summary_rows}
    out: List[Dict[str, object]] = []
    for interval in sorted(set(str(r.get("interval")) for r in summary_rows), key=lambda x: {"5m": 0, "15m": 1, "1h": 2}.get(x, 99)):
        legacy = by_key.get((interval, "legacy_simple_hl"), {})
        for mode in ["institutional_rma", "institutional_adaptive"]:
            inst = by_key.get((interval, mode), {})
            legacy_cost = legacy.get("median_cost_r")
            inst_cost = inst.get("median_cost_r")
            legacy_floor = legacy.get("floor_activation_percent")
            inst_floor = inst.get("floor_activation_percent")
            cost_delta = None
            floor_delta = None
            if isinstance(legacy_cost, (int, float)) and isinstance(inst_cost, (int, float)):
                cost_delta = round(float(inst_cost) - float(legacy_cost), 10)
            if isinstance(legacy_floor, (int, float)) and isinstance(inst_floor, (int, float)):
                floor_delta = round(float(inst_floor) - float(legacy_floor), 6)
            out.append({
                "interval": interval,
                "institutional_mode": mode,
                "legacy_median_cost_r": legacy_cost,
                "institutional_median_cost_r": inst_cost,
                "median_cost_r_delta_vs_legacy": cost_delta,
                "legacy_floor_activation_percent": legacy_floor,
                "institutional_floor_activation_percent": inst_floor,
                "floor_activation_delta_vs_legacy": floor_delta,
                "institutional_geometry_candidate_passed": bool(inst.get("geometry_candidate_passed")),
                "preferred_interval": interval == cfg.preferred_interval,
            })
    return out


def select_replay_candidate(summary_rows: Sequence[Dict[str, object]], cfg: RiskGeometryConfig) -> Dict[str, object]:
    candidates = [
        r for r in summary_rows
        if r.get("interval") == cfg.preferred_interval
        and r.get("atr_mode") in {"institutional_rma", "institutional_adaptive"}
        and r.get("geometry_candidate_passed") is True
    ]
    if not candidates:
        preferred_rows = [r for r in summary_rows if r.get("interval") == cfg.preferred_interval and str(r.get("atr_mode", "")).startswith("institutional")]
        blockers: List[str] = []
        for row in preferred_rows:
            for blocker in row.get("blocker_summary", []) or []:
                if blocker not in blockers:
                    blockers.append(str(blocker))
        if not blockers:
            blockers.append("NO_INSTITUTIONAL_PREFERRED_INTERVAL_CANDIDATE")
        return {
            "replay_validation_candidate_found": False,
            "candidate_interval": cfg.preferred_interval,
            "candidate_atr_mode": None,
            "candidate_selection_reason": "Preferred 1h institutional ATR geometry did not pass diagnostic gates.",
            "candidate_blockers": blockers,
        }
    candidates = sorted(candidates, key=lambda r: (
        float(r.get("median_cost_r") or 999.0),
        float(r.get("floor_activation_percent") or 999.0),
    ))
    best = candidates[0]
    return {
        "replay_validation_candidate_found": True,
        "candidate_interval": best.get("interval"),
        "candidate_atr_mode": best.get("atr_mode"),
        "candidate_median_cost_r": best.get("median_cost_r"),
        "candidate_floor_activation_percent": best.get("floor_activation_percent"),
        "candidate_break_even_win_rate_percent": best.get("median_break_even_win_rate_percent"),
        "candidate_selection_reason": "Diagnostic-only geometry candidate selected for later narrow replay validation; no runtime parameter was changed.",
        "candidate_blockers": [],
    }


def build_report(
    rows: Sequence[RiskGeometryRow],
    summary_rows: Sequence[Dict[str, object]],
    comparison_rows: Sequence[Dict[str, object]],
    source_report: Dict[str, object],
    cfg: RiskGeometryConfig,
    output_dir: Path,
) -> Dict[str, object]:
    source_decision = source_report.get("institutional_atr_hardening_decision")
    source_status = source_report.get("institutional_atr_hardening_status")
    source_loaded = bool(source_report)
    source_ready = source_decision == "INSTITUTIONAL_ATR_ENGINE_READY_FOR_RISK_GEOMETRY_INTEGRATION_DIAGNOSTIC_NO_RUNTIME_CHANGE"
    contract_fail_count = sum(1 for row in rows if not row.geometry_contract_ok)
    candidate = select_replay_candidate(summary_rows, cfg)

    blockers: List[str] = []
    if not source_loaded:
        blockers.append("SOURCE_R48_9_R6_R1_REPORT_NOT_LOADED")
    elif not source_ready:
        blockers.append("SOURCE_R48_9_R6_R1_NOT_READY_FOR_RISK_GEOMETRY_DIAGNOSTIC")
    if not rows:
        blockers.append("NO_RISK_GEOMETRY_ROWS_CREATED")
    if contract_fail_count:
        blockers.append("RISK_GEOMETRY_CONTRACT_FAILURE")
    if not candidate["replay_validation_candidate_found"]:
        for blocker in candidate.get("candidate_blockers", []):
            if blocker not in blockers:
                blockers.append(str(blocker))

    completed = source_loaded and bool(rows) and contract_fail_count == 0
    ready_for_replay_review = completed and bool(candidate["replay_validation_candidate_found"])
    decision = (
        "INSTITUTIONAL_ATR_RISK_GEOMETRY_READY_FOR_NARROW_REPLAY_VALIDATION_REVIEW_NO_RUNTIME_CHANGE"
        if ready_for_replay_review
        else "INSTITUTIONAL_ATR_RISK_GEOMETRY_DIAGNOSTIC_COMPLETED_REMEDIATION_OR_REVIEW_REQUIRED_NO_RUNTIME_CHANGE"
        if completed
        else "INSTITUTIONAL_ATR_RISK_GEOMETRY_DIAGNOSTIC_BLOCKED_NO_RUNTIME_CHANGE"
    )

    report = {
        "version": VERSION,
        "step_name": STEP_NAME,
        **SAFETY_FLAGS,
        "r48_9_r7_status": "INSTITUTIONAL_ATR_RISK_GEOMETRY_INTEGRATION_DIAGNOSTIC_COMPLETED" if completed else "INSTITUTIONAL_ATR_RISK_GEOMETRY_INTEGRATION_DIAGNOSTIC_BLOCKED",
        "r48_9_r7_decision": decision,
        "r48_9_r7_diagnostic_passed": completed,
        "r48_9_r7_ready_for_replay_validation_review": ready_for_replay_review,
        "source_r48_9_r6_r1_report_loaded": source_loaded,
        "source_r48_9_r6_r1_status": source_status,
        "source_r48_9_r6_r1_decision": source_decision,
        "source_r48_9_r6_r1_ready": source_ready,
        "source_live_public_market_data_used": source_report.get("live_public_market_data_used"),
        "source_binance_public_klines_only": source_report.get("binance_public_klines_only"),
        "source_request_count": source_report.get("request_count"),
        "source_successful_public_response_count": source_report.get("successful_public_response_count"),
        "source_fetch_failure_count": source_report.get("fetch_failure_count"),
        "risk_geometry_config": asdict(cfg),
        "risk_geometry_row_count": len(rows),
        "warmup_geometry_row_count": sum(1 for row in rows if row.source_institutional_warmup_complete),
        "symbol_count": len(set(row.symbol for row in rows)),
        "interval_count": len(set(row.interval for row in rows)),
        "summary_row_count": len(summary_rows),
        "comparison_row_count": len(comparison_rows),
        "geometry_contract_failure_count": contract_fail_count,
        "legacy_baseline_created": True,
        "institutional_rma_geometry_created": True,
        "institutional_adaptive_geometry_created": True,
        "floor_activation_recalculated": True,
        "cost_r_recalculated": True,
        "break_even_win_rate_recalculated": True,
        "entry_exit_xgb_sizing_symbol_filters_unchanged": True,
        **candidate,
        "blocker_summary": blockers,
        "output_dir": str(output_dir),
        "report_path": str(output_dir / "r48_9_r7_atr_risk_geometry_report.json"),
        "rows_path": str(output_dir / "r48_9_r7_atr_risk_geometry_rows.csv"),
        "summary_path": str(output_dir / "r48_9_r7_atr_risk_geometry_summary.csv"),
        "comparison_path": str(output_dir / "r48_9_r7_atr_mode_comparison.csv"),
    }
    return report


def run_institutional_atr_risk_geometry_integration_diagnostic(
    source_report_path: Path = DEFAULT_SOURCE_REPORT_PATH,
    source_candles_path: Path = DEFAULT_SOURCE_CANDLES_PATH,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    cfg: Optional[RiskGeometryConfig] = None,
    atr_cfg: Optional[ATRConfig] = None,
    overwrite_output: bool = False,
) -> Dict[str, object]:
    cfg = cfg or RiskGeometryConfig()
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite_output:
        for item in output_dir.glob("*"):
            if item.is_file():
                item.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report = _read_json(Path(source_report_path))
    candles = load_candles_from_csv(Path(source_candles_path))
    rows = build_risk_geometry_rows(candles, cfg=cfg, atr_cfg=atr_cfg)
    summary_rows = build_summary(rows, cfg)
    comparison_rows = build_mode_comparison(summary_rows, cfg)
    report = build_report(rows, summary_rows, comparison_rows, source_report, cfg, output_dir)

    _write_dataclass_rows(rows, output_dir / "r48_9_r7_atr_risk_geometry_rows.csv")
    _write_dict_rows(summary_rows, output_dir / "r48_9_r7_atr_risk_geometry_summary.csv")
    _write_dict_rows(comparison_rows, output_dir / "r48_9_r7_atr_mode_comparison.csv")
    _write_json(report, output_dir / "r48_9_r7_atr_risk_geometry_report.json")
    return report


def report_print_keys() -> List[str]:
    return [
        "r48_9_r7_status",
        "r48_9_r7_decision",
        "version",
        "source_r48_9_r6_r1_report_loaded",
        "source_r48_9_r6_r1_ready",
        "source_live_public_market_data_used",
        "network_used",
        "public_network_requests_executed",
        "risk_geometry_row_count",
        "warmup_geometry_row_count",
        "symbol_count",
        "interval_count",
        "legacy_baseline_created",
        "institutional_rma_geometry_created",
        "institutional_adaptive_geometry_created",
        "floor_activation_recalculated",
        "cost_r_recalculated",
        "break_even_win_rate_recalculated",
        "geometry_contract_failure_count",
        "replay_validation_candidate_found",
        "candidate_interval",
        "candidate_atr_mode",
        "candidate_median_cost_r",
        "candidate_floor_activation_percent",
        "candidate_break_even_win_rate_percent",
        "runtime_parameters_published",
        "paper_order_created",
        "real_order_created",
        "paper_trading_started",
        "live_trading",
        "entry_logic_changed",
        "exit_logic_changed",
        "xgb_retrained",
        "sizing_modified",
        "symbol_filtering_changed",
        "blocker_summary",
        "output_dir",
        "report_path",
        "summary_path",
        "comparison_path",
    ]
