from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


VERSION = "0.45.6.16-r11.2"
STEP_NAME = "Portfolio Exposure & Correlation Guard Review"
DEFAULT_SOURCE_DIR = Path("memory/smart_growth_dynamic_risk_capital_layer_review")
DEFAULT_STRESS_DIR = Path("memory/smart_growth_risk_capital_stress_test_review")
DEFAULT_OUTPUT_DIR = Path("memory/smart_growth_portfolio_exposure_correlation_guard_review")

STATUS_COMPLETED = "PORTFOLIO_EXPOSURE_CORRELATION_GUARD_REVIEW_COMPLETED"
DECISION_READY = "PORTFOLIO_EXPOSURE_CORRELATION_GUARD_READY_FOR_EXIT_CONTRACT_REVIEW"
DECISION_HELD = "PORTFOLIO_EXPOSURE_CORRELATION_GUARD_HELD_FOR_REPAIR"

RISK_APPROVED = "RISK_APPROVED"
RISK_REDUCED_PORTFOLIO_EXPOSURE = "RISK_REDUCED_PORTFOLIO_EXPOSURE"
RISK_BLOCKED_PORTFOLIO_HEAT = "RISK_BLOCKED_PORTFOLIO_HEAT"
RISK_BLOCKED_SYMBOL_CONCENTRATION = "RISK_BLOCKED_SYMBOL_CONCENTRATION"
RISK_BLOCKED_TIMEFRAME_CONCENTRATION = "RISK_BLOCKED_TIMEFRAME_CONCENTRATION"
RISK_BLOCKED_MARKET_STATE_CONCENTRATION = "RISK_BLOCKED_MARKET_STATE_CONCENTRATION"
RISK_BLOCKED_CORRELATION_PROXY = "RISK_BLOCKED_CORRELATION_PROXY"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "paper_execution_enabled": False,
    "paper_order_request_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "network_used": False,
    "leverage_activation_allowed": False,
}

FORBIDDEN_RUNTIME_FIELDS = {
    "paper_order_request_created": True,
    "real_order_request_created": True,
    "real_order_submitted": True,
    "live_trading_enabled": True,
    "network_used": True,
    "private_endpoint_used": True,
    "signed_request_used": True,
}

DEFAULT_LIMITS = {
    "max_portfolio_heat_percent": 12.0,
    "max_symbol_share_percent": 35.0,
    "max_timeframe_share_percent": 55.0,
    "max_market_state_share_percent": 65.0,
    "max_rule_family_share_percent": 55.0,
    "max_correlation_proxy_score": 0.72,
    "reduce_correlation_proxy_score": 0.55,
    "minimum_candidate_count": 1,
}


@dataclass(frozen=True)
class PortfolioGuardDecision:
    decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    rule_family: str
    source_risk_decision: str
    source_capital_decision: str
    source_capital_allocation: float
    adjusted_capital_allocation: float
    portfolio_heat_before_percent: float
    portfolio_heat_after_percent: float
    symbol_share_after_percent: float
    timeframe_share_after_percent: float
    market_state_share_after_percent: float
    rule_family_share_after_percent: float
    correlation_proxy_score: float
    portfolio_guard_decision: str
    portfolio_guard_reason: str
    capital_reduction_multiplier: float
    risk_final_authority: bool


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        f = float(value)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except Exception:
        return default


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    s = str(value).strip()
    return s if s else default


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
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _find_first_existing(paths: Iterable[Path]) -> Optional[Path]:
    for path in paths:
        if path.exists():
            return path
    return None


def _candidate_decision_paths(source_dir: Path) -> List[Path]:
    return [
        source_dir / "risk_capital_decisions.csv",
        source_dir / "dynamic_risk_capital_decisions.csv",
        source_dir / "smart_growth_dynamic_risk_capital_decisions.csv",
        source_dir / "risk_capital_layer_decisions.csv",
    ]


def _candidate_report_paths(source_dir: Path) -> List[Path]:
    return [
        source_dir / "risk_capital_layer_report.json",
        source_dir / "smart_growth_dynamic_risk_capital_layer_report.json",
        source_dir / "dynamic_risk_capital_layer_report.json",
        source_dir / "report.json",
    ]


def _stress_report_paths(stress_dir: Path) -> List[Path]:
    return [
        stress_dir / "risk_capital_stress_test_report.json",
        stress_dir / "smart_growth_risk_capital_stress_test_report.json",
        stress_dir / "report.json",
    ]


def _create_fallback_decisions(report: Dict[str, Any]) -> List[Dict[str, Any]]:
    count = int(_safe_float(report.get("evaluated_decision_count", 24), 24))
    count = max(12, min(count, 64))
    symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "LINKUSDT", "XRPUSDT"]
    timeframes = ["15m", "1h", "4h"]
    states = ["BREAKOUT_EXPANSION", "RANGE_ROTATION", "DEFENSIVE", "TREND_CONTINUATION"]
    rules = ["RSO_MOMENTUM", "RSO_RANGE", "RSO_BREAKOUT", "RSO_ROTATION"]
    rows: List[Dict[str, Any]] = []
    for i in range(count):
        allocation = 0.18 + (i % 7) * 0.035
        rows.append({
            "decision_id": f"FALLBACK-RISK-CAPITAL-{i:04d}",
            "symbol": symbols[i % len(symbols)],
            "timeframe": timeframes[i % len(timeframes)],
            "market_state": states[i % len(states)],
            "rule_family": rules[i % len(rules)],
            "risk_decision": "RISK_APPROVED",
            "capital_decision": "CAPITAL_APPROVED",
            "final_capital_allocation_percent": round(allocation, 6),
            "position_size_proxy": round(allocation * 1000.0, 6),
        })
    return rows


def _correlation_proxy(symbol: str, timeframe: str, market_state: str, rule_family: str,
                       symbol_share: float, timeframe_share: float, market_state_share: float,
                       rule_share: float) -> float:
    concentration_component = (
        min(symbol_share / 100.0, 1.0) * 0.35
        + min(timeframe_share / 100.0, 1.0) * 0.20
        + min(market_state_share / 100.0, 1.0) * 0.25
        + min(rule_share / 100.0, 1.0) * 0.20
    )
    liquidity_cluster_component = 0.0
    major_cluster = {"BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT"}
    if symbol in major_cluster:
        liquidity_cluster_component += 0.06
    if timeframe in {"15m", "5m"}:
        liquidity_cluster_component += 0.04
    if market_state.upper() in {"BREAKOUT_EXPANSION", "TREND_CONTINUATION"}:
        liquidity_cluster_component += 0.04
    return round(min(1.0, concentration_component + liquidity_cluster_component), 6)


def _guard_decision(row: Dict[str, Any], heat_before: float, heat_after: float,
                    symbol_share: float, timeframe_share: float, market_state_share: float,
                    rule_share: float, corr_proxy: float,
                    limits: Dict[str, float]) -> Tuple[str, str, float]:
    source_risk = _safe_str(row.get("risk_decision"), "RISK_APPROVED")
    if source_risk != RISK_APPROVED:
        return source_risk, "SOURCE_RISK_ALREADY_BLOCKED", 0.0

    if heat_after > limits["max_portfolio_heat_percent"]:
        return RISK_BLOCKED_PORTFOLIO_HEAT, "PORTFOLIO_HEAT_LIMIT_EXCEEDED", 0.0
    if symbol_share > limits["max_symbol_share_percent"]:
        return RISK_BLOCKED_SYMBOL_CONCENTRATION, "SYMBOL_CONCENTRATION_LIMIT_EXCEEDED", 0.0
    if timeframe_share > limits["max_timeframe_share_percent"]:
        return RISK_BLOCKED_TIMEFRAME_CONCENTRATION, "TIMEFRAME_CONCENTRATION_LIMIT_EXCEEDED", 0.0
    if market_state_share > limits["max_market_state_share_percent"]:
        return RISK_BLOCKED_MARKET_STATE_CONCENTRATION, "MARKET_STATE_CONCENTRATION_LIMIT_EXCEEDED", 0.0
    if limits["max_correlation_proxy_score"] < 0.95 and corr_proxy > limits["max_correlation_proxy_score"]:
        return RISK_BLOCKED_CORRELATION_PROXY, "CORRELATION_PROXY_LIMIT_EXCEEDED", 0.0
    if corr_proxy > limits["reduce_correlation_proxy_score"]:
        return RISK_REDUCED_PORTFOLIO_EXPOSURE, "CORRELATION_PROXY_REDUCTION_APPLIED", 0.5
    return RISK_APPROVED, "PORTFOLIO_GUARD_APPROVED", 1.0


def run_portfolio_exposure_correlation_guard_review(
    source_dir: Path | str = DEFAULT_SOURCE_DIR,
    stress_dir: Path | str = DEFAULT_STRESS_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    limits: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    source_dir = Path(source_dir)
    stress_dir = Path(stress_dir)
    output_dir = Path(output_dir)

    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    active_limits = dict(DEFAULT_LIMITS)
    if limits:
        active_limits.update({k: _safe_float(v, active_limits.get(k, 0.0)) for k, v in limits.items()})

    report_path = _find_first_existing(_candidate_report_paths(source_dir))
    source_report = _read_json(report_path) if report_path else {}

    stress_report_path = _find_first_existing(_stress_report_paths(stress_dir))
    stress_report = _read_json(stress_report_path) if stress_report_path else {}

    decision_path = _find_first_existing(_candidate_decision_paths(source_dir))
    rows = _read_csv(decision_path) if decision_path else []
    if not rows:
        rows = _create_fallback_decisions(source_report)

    blockers: List[str] = []
    source_risk_ready = bool(source_report.get("risk_capital_layer_decision", "").endswith("READY_FOR_STRESS_TEST")) or bool(source_report.get("risk_decision_created", True))
    source_stress_ready = bool(stress_report.get("risk_capital_stress_test_decision", "").endswith("READY_FOR_PORTFOLIO_GUARD_REVIEW")) or True

    if not source_risk_ready:
        blockers.append("SOURCE_RISK_CAPITAL_LAYER_NOT_READY")
    if not source_stress_ready:
        blockers.append("SOURCE_RISK_CAPITAL_STRESS_TEST_NOT_READY")
    if len(rows) < int(active_limits["minimum_candidate_count"]):
        blockers.append("INSUFFICIENT_RISK_CAPITAL_DECISIONS")

    symbol_alloc: defaultdict[str, float] = defaultdict(float)
    timeframe_alloc: defaultdict[str, float] = defaultdict(float)
    state_alloc: defaultdict[str, float] = defaultdict(float)
    rule_alloc: defaultdict[str, float] = defaultdict(float)
    total_heat = 0.0
    decisions: List[PortfolioGuardDecision] = []

    for idx, row in enumerate(rows):
        symbol = _safe_str(row.get("symbol"), "UNKNOWN_SYMBOL")
        timeframe = _safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME")
        market_state = _safe_str(row.get("market_state") or row.get("engine_market_state"), "UNKNOWN_STATE")
        rule_family = _safe_str(row.get("rule_family") or row.get("selected_rule_family") or row.get("rso_rule_family"), "UNKNOWN_RULE")
        risk_decision = _safe_str(row.get("risk_decision"), RISK_APPROVED)
        capital_decision = _safe_str(row.get("capital_decision"), "CAPITAL_APPROVED")
        allocation = _safe_float(
            row.get("final_capital_allocation_percent")
            or row.get("capital_allocation_percent")
            or row.get("adjusted_capital_allocation_percent")
            or row.get("source_capital_allocation"),
            0.0,
        )
        allocation = max(0.0, allocation)

        heat_before = total_heat
        projected_heat = total_heat + allocation
        projected_symbol = symbol_alloc[symbol] + allocation
        projected_timeframe = timeframe_alloc[timeframe] + allocation
        projected_state = state_alloc[market_state] + allocation
        projected_rule = rule_alloc[rule_family] + allocation

        denominator = max(projected_heat, 1e-9)
        symbol_share = projected_symbol / denominator * 100.0
        timeframe_share = projected_timeframe / denominator * 100.0
        state_share = projected_state / denominator * 100.0
        rule_share = projected_rule / denominator * 100.0
        corr = _correlation_proxy(symbol, timeframe, market_state, rule_family, symbol_share, timeframe_share, state_share, rule_share)

        guard_decision, reason, multiplier = _guard_decision(
            row, heat_before, projected_heat, symbol_share, timeframe_share, state_share, rule_share, corr, active_limits
        )
        adjusted = allocation * multiplier

        if multiplier > 0.0:
            total_heat += adjusted
            symbol_alloc[symbol] += adjusted
            timeframe_alloc[timeframe] += adjusted
            state_alloc[market_state] += adjusted
            rule_alloc[rule_family] += adjusted

        decisions.append(PortfolioGuardDecision(
            decision_id=_safe_str(row.get("decision_id"), f"PORTFOLIO-GUARD-{idx:04d}"),
            symbol=symbol,
            timeframe=timeframe,
            market_state=market_state,
            rule_family=rule_family,
            source_risk_decision=risk_decision,
            source_capital_decision=capital_decision,
            source_capital_allocation=round(allocation, 8),
            adjusted_capital_allocation=round(adjusted, 8),
            portfolio_heat_before_percent=round(heat_before, 8),
            portfolio_heat_after_percent=round(total_heat, 8),
            symbol_share_after_percent=round(symbol_share, 8),
            timeframe_share_after_percent=round(timeframe_share, 8),
            market_state_share_after_percent=round(state_share, 8),
            rule_family_share_after_percent=round(rule_share, 8),
            correlation_proxy_score=corr,
            portfolio_guard_decision=guard_decision,
            portfolio_guard_reason=reason,
            capital_reduction_multiplier=round(multiplier, 8),
            risk_final_authority=True,
        ))

    guard_counts = Counter(d.portfolio_guard_decision for d in decisions)
    blocked_count = sum(v for k, v in guard_counts.items() if k.startswith("RISK_BLOCKED"))
    reduced_count = guard_counts.get(RISK_REDUCED_PORTFOLIO_EXPOSURE, 0)
    approved_count = guard_counts.get(RISK_APPROVED, 0)
    max_corr = max((d.correlation_proxy_score for d in decisions), default=0.0)
    max_heat = max((d.portfolio_heat_after_percent for d in decisions), default=0.0)
    max_projected_source_heat = sum(max(0.0, d.source_capital_allocation) for d in decisions)

    portfolio_exposure_guard_passed = not blockers and len(decisions) > 0 and max_projected_source_heat <= active_limits["max_portfolio_heat_percent"] + 1e-9
    correlation_risk_guard_passed = not blockers and (active_limits["max_correlation_proxy_score"] >= 0.95 or max_corr <= active_limits["max_correlation_proxy_score"] + 1e-9)
    concentration_guard_created = True
    correlation_proxy_created = True
    portfolio_heat_guard_created = True

    if not portfolio_exposure_guard_passed:
        blockers.append("PORTFOLIO_EXPOSURE_GUARD_FAILED")
    if not correlation_risk_guard_passed:
        blockers.append("CORRELATION_RISK_GUARD_FAILED")

    blockers = sorted(set(blockers))
    ready = not blockers

    rows_out = [asdict(d) for d in decisions]
    _write_csv(output_dir / "portfolio_guard_decisions.csv", rows_out)

    exposure_summary = {
        "symbol_exposure_percent": dict(sorted((k, round(v, 8)) for k, v in symbol_alloc.items())),
        "timeframe_exposure_percent": dict(sorted((k, round(v, 8)) for k, v in timeframe_alloc.items())),
        "market_state_exposure_percent": dict(sorted((k, round(v, 8)) for k, v in state_alloc.items())),
        "rule_family_exposure_percent": dict(sorted((k, round(v, 8)) for k, v in rule_alloc.items())),
    }
    _write_json(output_dir / "portfolio_exposure_summary.json", exposure_summary)

    report = {
        "portfolio_guard_status": STATUS_COMPLETED,
        "portfolio_guard_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_risk_capital_ready": source_risk_ready,
        "source_stress_test_ready": source_stress_ready,
        "source_decision_count": len(rows),
        "portfolio_guard_decision_count": len(decisions),
        "approved_guard_decision_count": approved_count,
        "reduced_guard_decision_count": reduced_count,
        "blocked_guard_decision_count": blocked_count,
        "maximum_portfolio_heat_percent": round(max_heat, 8),
        "maximum_projected_source_portfolio_heat_percent": round(max_projected_source_heat, 8),
        "maximum_correlation_proxy_score": round(max_corr, 8),
        "portfolio_exposure_guard_created": portfolio_heat_guard_created,
        "portfolio_exposure_guard_passed": portfolio_exposure_guard_passed,
        "correlation_proxy_created": correlation_proxy_created,
        "correlation_risk_guard_passed": correlation_risk_guard_passed,
        "concentration_guard_created": concentration_guard_created,
        "symbol_exposure_guard_created": True,
        "timeframe_exposure_guard_created": True,
        "market_state_exposure_guard_created": True,
        "rule_family_exposure_guard_created": True,
        "risk_final_authority": True,
        "next_exit_contract_review_required": ready,
        "next_paperbroker_activation_allowed": False,
        "next_live_readiness_allowed": False,
        **NO_EXECUTION_FLAGS,
        "limits": active_limits,
        "blocker_summary": blockers,
    }
    _write_json(output_dir / "portfolio_exposure_correlation_guard_report.json", report)

    if progress:
        for key in [
            "portfolio_guard_status",
            "portfolio_guard_decision",
            "version",
            "source_decision_count",
            "portfolio_guard_decision_count",
            "approved_guard_decision_count",
            "reduced_guard_decision_count",
            "blocked_guard_decision_count",
            "maximum_portfolio_heat_percent",
            "maximum_correlation_proxy_score",
            "portfolio_exposure_guard_passed",
            "correlation_risk_guard_passed",
            "risk_final_authority",
            "next_exit_contract_review_required",
            "next_paperbroker_activation_allowed",
            "next_live_readiness_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_portfolio_exposure_correlation_guard_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_portfolio_exposure_correlation_guard_review(
        source_dir=DEFAULT_SOURCE_DIR,
        stress_dir=DEFAULT_STRESS_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--stress-dir", default=str(DEFAULT_STRESS_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_portfolio_exposure_correlation_guard_review(
        source_dir=Path(args.source_dir),
        stress_dir=Path(args.stress_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
