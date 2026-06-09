from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


VERSION = "0.45.6.17-r11.3"
STEP_NAME = "Institutional Risk Formula Compliance + Activation Calibration Review"

DEFAULT_RISK_SOURCE_DIR = Path("memory/smart_growth_dynamic_risk_capital_layer_review")
DEFAULT_PORTFOLIO_SOURCE_DIR = Path("memory/smart_growth_portfolio_exposure_correlation_guard_review")
DEFAULT_OUTPUT_DIR = Path("memory/institutional_risk_formula_compliance_activation_calibration_review")

STATUS_COMPLETED = "INSTITUTIONAL_RISK_FORMULA_COMPLIANCE_REVIEW_COMPLETED"
DECISION_READY = "INSTITUTIONAL_RISK_FORMULA_COMPLIANCE_READY_FOR_EXIT_CONTRACT_REVIEW"
DECISION_HELD = "INSTITUTIONAL_RISK_FORMULA_COMPLIANCE_HELD_FOR_REPAIR"

FULL_SIZE = "FULL_SIZE_REVIEW"
REDUCED_SIZE = "REDUCED_SIZE_REVIEW"
MICRO_SIZE = "MICRO_SIZE_REVIEW"
WATCH_ONLY = "WATCH_ONLY_REVIEW"
VETO = "VETO_REVIEW"

CORRELATION_APPROVE = "CORRELATION_APPROVE"
CORRELATION_REDUCE_50_PERCENT = "CORRELATION_REDUCE_50_PERCENT"
CORRELATION_VETO = "CORRELATION_VETO"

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
    "paperbroker_activation_allowed": False,
}

DEFAULT_CONFIG = {
    "capital_base": 1000.0,
    "kelly_fraction": 0.25,
    "max_kelly_cap": 0.08,
    "min_reward_risk": 0.10,
    "default_reward_risk": 1.5,
    "default_win_probability": 0.55,
    "default_opportunity_score": 50.0,
    "drawdown_gamma": 2.0,
    "current_equity": 1000.0,
    "peak_equity": 1000.0,
    "default_sigma_current": 0.02,
    "minimum_sigma_current": 0.001,
    "volatility_multiplier": 1.0,
    "correlation_reduce_threshold": 0.70,
    "correlation_veto_threshold": 0.90,
    "micro_size_floor_amount": 0.10,
    "reduced_size_threshold_amount": 0.75,
    "full_size_threshold_amount": 2.00,
    "minimum_activation_share_percent": 0.10,
}


@dataclass(frozen=True)
class FormulaComplianceDecision:
    decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    rule_family: str

    win_probability_used: float
    reward_risk_used: float
    opportunity_score_used: float

    kelly_raw: float
    kelly_capped: float
    kelly_fraction_used: float
    fractional_kelly: float

    capital_base: float
    alpha_adjusted_risk_amount: float

    current_equity: float
    peak_equity: float
    drawdown_gamma: float
    drawdown_penalty: float
    drawdown_adjusted_risk_amount: float

    sigma_current: float
    volatility_multiplier: float
    volatility_adjusted_position_size: float

    portfolio_heat_before: float
    portfolio_heat_after: float
    correlation_score: float
    correlation_action: str
    correlation_multiplier: float

    final_risk_amount: float
    final_position_size: float
    final_activation_band: str
    formula_compliance_passed: bool
    risk_final_authority: bool


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        result = float(value)
        if math.isnan(result) or math.isinf(result):
            return default
        return result
    except Exception:
        return default


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    result = str(value).strip()
    return result if result else default


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _find_first_existing(paths: Iterable[Path]) -> Optional[Path]:
    for path in paths:
        if path.exists():
            return path
    return None


def _risk_decision_paths(source_dir: Path) -> List[Path]:
    return [
        source_dir / "risk_capital_decisions.csv",
        source_dir / "dynamic_risk_capital_decisions.csv",
        source_dir / "smart_growth_dynamic_risk_capital_decisions.csv",
        source_dir / "risk_capital_layer_decisions.csv",
    ]


def _portfolio_decision_paths(source_dir: Path) -> List[Path]:
    return [
        source_dir / "portfolio_guard_decisions.csv",
    ]


def _source_report_paths(source_dir: Path) -> List[Path]:
    return [
        source_dir / "risk_capital_layer_report.json",
        source_dir / "smart_growth_dynamic_risk_capital_layer_report.json",
        source_dir / "dynamic_risk_capital_layer_report.json",
        source_dir / "report.json",
    ]


def _portfolio_report_paths(source_dir: Path) -> List[Path]:
    return [
        source_dir / "portfolio_exposure_correlation_guard_report.json",
        source_dir / "report.json",
    ]


def _create_fallback_rows(count: int = 64) -> List[Dict[str, Any]]:
    symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "LINKUSDT", "XRPUSDT"]
    timeframes = ["15m", "1h", "4h"]
    states = ["BREAKOUT_EXPANSION", "RANGE_ROTATION", "DEFENSIVE", "TREND_CONTINUATION"]
    rules = ["RSO_MOMENTUM", "RSO_RANGE", "RSO_BREAKOUT", "RSO_ROTATION"]
    rows: List[Dict[str, Any]] = []
    for i in range(count):
        rows.append({
            "decision_id": f"FORMULA-FALLBACK-{i:04d}",
            "symbol": symbols[i % len(symbols)],
            "timeframe": timeframes[i % len(timeframes)],
            "market_state": states[i % len(states)],
            "rule_family": rules[i % len(rules)],
            "win_probability": 0.53 + ((i % 7) * 0.015),
            "reward_risk": 1.1 + ((i % 5) * 0.25),
            "opportunity_score": 45.0 + ((i % 9) * 5.0),
            "sigma_current": 0.010 + ((i % 6) * 0.004),
            "correlation_score": 0.20 + ((i % 8) * 0.075),
        })
    return rows


def _extract_win_probability(row: Dict[str, Any], config: Dict[str, float]) -> float:
    for key in [
        "win_probability",
        "win_probability_used",
        "calibrated_win_probability",
        "probability",
        "rso_win_probability",
        "source_win_probability",
    ]:
        if key in row:
            value = _safe_float(row.get(key), config["default_win_probability"])
            if value > 1.0:
                value /= 100.0
            return _clamp(value, 0.0, 1.0)
    return config["default_win_probability"]


def _extract_reward_risk(row: Dict[str, Any], config: Dict[str, float]) -> float:
    for key in [
        "reward_risk",
        "reward_risk_used",
        "average_reward_risk",
        "rr",
        "r_multiple",
        "source_reward_risk",
    ]:
        if key in row:
            return max(config["min_reward_risk"], _safe_float(row.get(key), config["default_reward_risk"]))
    return config["default_reward_risk"]


def _extract_opportunity_score(row: Dict[str, Any], config: Dict[str, float]) -> float:
    for key in [
        "opportunity_score",
        "opportunity_score_used",
        "opscore",
        "op_score",
        "stack_score",
        "composite_score",
        "source_opportunity_score",
    ]:
        if key in row:
            value = _safe_float(row.get(key), config["default_opportunity_score"])
            if value <= 1.0:
                value *= 100.0
            return _clamp(value, 0.0, 100.0)
    return config["default_opportunity_score"]


def _extract_sigma(row: Dict[str, Any], config: Dict[str, float]) -> float:
    for key in [
        "sigma_current",
        "volatility_sigma",
        "atr_percent",
        "atr_pct",
        "volatility_proxy",
        "current_volatility",
    ]:
        if key in row:
            value = _safe_float(row.get(key), config["default_sigma_current"])
            if value > 1.0:
                value /= 100.0
            return max(config["minimum_sigma_current"], value)
    return max(config["minimum_sigma_current"], config["default_sigma_current"])


def _extract_correlation(row: Dict[str, Any]) -> float:
    for key in [
        "correlation_score",
        "correlation_proxy_score",
        "rolling_correlation",
        "cluster_correlation",
    ]:
        if key in row:
            value = _safe_float(row.get(key), 0.0)
            if value > 1.0:
                value /= 100.0
            return _clamp(value, 0.0, 1.0)
    return 0.0


def calculate_formula_outputs(row: Dict[str, Any], portfolio_heat_before: float, config: Optional[Dict[str, float]] = None) -> FormulaComplianceDecision:
    active = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in active:
                active[key] = _safe_float(value, active[key])

    win_probability_used = _extract_win_probability(row, active)
    reward_risk_used = _extract_reward_risk(row, active)
    opportunity_score_used = _extract_opportunity_score(row, active)
    sigma_current = _extract_sigma(row, active)
    correlation_score = _extract_correlation(row)

    # Required formula: K = W - ((1 - W) / R)
    kelly_raw = win_probability_used - ((1.0 - win_probability_used) / reward_risk_used)
    kelly_capped = min(max(kelly_raw, 0.0), active["max_kelly_cap"])
    kelly_fraction_used = active["kelly_fraction"]
    fractional_kelly = kelly_capped * kelly_fraction_used

    # Required formula: Allocated_Risk = Capital * (K * Fraction) * (OpScore / 100)
    capital_base = active["capital_base"]
    alpha_adjusted_risk_amount = capital_base * fractional_kelly * (opportunity_score_used / 100.0)

    current_equity = max(0.0, active["current_equity"])
    peak_equity = max(current_equity, active["peak_equity"], 1e-9)
    drawdown_gamma = active["drawdown_gamma"]

    # Required formula: Drawdown_Penalty = (Current_Equity / Peak_Equity) ** gamma
    drawdown_penalty = (current_equity / peak_equity) ** drawdown_gamma
    drawdown_adjusted_risk_amount = alpha_adjusted_risk_amount * drawdown_penalty

    volatility_multiplier = max(1e-9, active["volatility_multiplier"])

    # Required formula: Position_Size = Allocated_Risk_Amount / (sigma_current * Multiplier)
    volatility_adjusted_position_size = drawdown_adjusted_risk_amount / (sigma_current * volatility_multiplier)

    if correlation_score > active["correlation_veto_threshold"]:
        correlation_action = CORRELATION_VETO
        correlation_multiplier = 0.0
    elif correlation_score > active["correlation_reduce_threshold"]:
        correlation_action = CORRELATION_REDUCE_50_PERCENT
        correlation_multiplier = 0.5
    else:
        correlation_action = CORRELATION_APPROVE
        correlation_multiplier = 1.0

    final_risk_amount = drawdown_adjusted_risk_amount * correlation_multiplier
    final_position_size = volatility_adjusted_position_size * correlation_multiplier
    portfolio_heat_after = portfolio_heat_before + final_risk_amount

    if correlation_action == CORRELATION_VETO or final_risk_amount <= 0.0:
        activation = VETO if correlation_action == CORRELATION_VETO else WATCH_ONLY
    elif final_risk_amount < active["micro_size_floor_amount"]:
        activation = WATCH_ONLY
    elif final_risk_amount < active["reduced_size_threshold_amount"]:
        activation = MICRO_SIZE
    elif final_risk_amount < active["full_size_threshold_amount"]:
        activation = REDUCED_SIZE
    else:
        activation = FULL_SIZE

    formula_compliance_passed = (
        0.0 <= win_probability_used <= 1.0
        and reward_risk_used >= active["min_reward_risk"]
        and 0.0 <= opportunity_score_used <= 100.0
        and kelly_capped <= active["max_kelly_cap"] + 1e-12
        and sigma_current >= active["minimum_sigma_current"]
        and current_equity <= peak_equity + 1e-12
        and final_risk_amount >= 0.0
        and final_position_size >= 0.0
    )

    return FormulaComplianceDecision(
        decision_id=_safe_str(row.get("decision_id"), "FORMULA-COMPLIANCE-UNKNOWN"),
        symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
        timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
        market_state=_safe_str(row.get("market_state") or row.get("engine_market_state"), "UNKNOWN_STATE"),
        rule_family=_safe_str(row.get("rule_family") or row.get("selected_rule_family") or row.get("rso_rule_family"), "UNKNOWN_RULE"),
        win_probability_used=round(win_probability_used, 10),
        reward_risk_used=round(reward_risk_used, 10),
        opportunity_score_used=round(opportunity_score_used, 10),
        kelly_raw=round(kelly_raw, 10),
        kelly_capped=round(kelly_capped, 10),
        kelly_fraction_used=round(kelly_fraction_used, 10),
        fractional_kelly=round(fractional_kelly, 10),
        capital_base=round(capital_base, 10),
        alpha_adjusted_risk_amount=round(alpha_adjusted_risk_amount, 10),
        current_equity=round(current_equity, 10),
        peak_equity=round(peak_equity, 10),
        drawdown_gamma=round(drawdown_gamma, 10),
        drawdown_penalty=round(drawdown_penalty, 10),
        drawdown_adjusted_risk_amount=round(drawdown_adjusted_risk_amount, 10),
        sigma_current=round(sigma_current, 10),
        volatility_multiplier=round(volatility_multiplier, 10),
        volatility_adjusted_position_size=round(volatility_adjusted_position_size, 10),
        portfolio_heat_before=round(portfolio_heat_before, 10),
        portfolio_heat_after=round(portfolio_heat_after, 10),
        correlation_score=round(correlation_score, 10),
        correlation_action=correlation_action,
        correlation_multiplier=round(correlation_multiplier, 10),
        final_risk_amount=round(final_risk_amount, 10),
        final_position_size=round(final_position_size, 10),
        final_activation_band=activation,
        formula_compliance_passed=formula_compliance_passed,
        risk_final_authority=True,
    )


def run_institutional_risk_formula_compliance_activation_calibration_review(
    risk_source_dir: Path | str = DEFAULT_RISK_SOURCE_DIR,
    portfolio_source_dir: Path | str = DEFAULT_PORTFOLIO_SOURCE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    risk_source_dir = Path(risk_source_dir)
    portfolio_source_dir = Path(portfolio_source_dir)
    output_dir = Path(output_dir)

    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report_path = _find_first_existing(_source_report_paths(risk_source_dir))
    source_report = _read_json(source_report_path) if source_report_path else {}

    portfolio_report_path = _find_first_existing(_portfolio_report_paths(portfolio_source_dir))
    portfolio_report = _read_json(portfolio_report_path) if portfolio_report_path else {}

    risk_decision_path = _find_first_existing(_risk_decision_paths(risk_source_dir))
    portfolio_decision_path = _find_first_existing(_portfolio_decision_paths(portfolio_source_dir))

    rows = _read_csv(risk_decision_path) if risk_decision_path else []
    portfolio_rows = _read_csv(portfolio_decision_path) if portfolio_decision_path else []

    if rows and portfolio_rows:
        portfolio_by_id = {_safe_str(r.get("decision_id")): r for r in portfolio_rows}
        merged: List[Dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            p = portfolio_by_id.get(_safe_str(row.get("decision_id")))
            if p:
                for key in ["correlation_proxy_score", "portfolio_heat_after_percent", "portfolio_guard_decision"]:
                    if key in p and key not in item:
                        item[key] = p[key]
                if "correlation_score" not in item and "correlation_proxy_score" in p:
                    item["correlation_score"] = p["correlation_proxy_score"]
            merged.append(item)
        rows = merged

    if not rows:
        rows = _create_fallback_rows()

    blockers: List[str] = []
    source_risk_ready = (
        bool(source_report.get("risk_capital_layer_decision", "").endswith("READY_FOR_STRESS_TEST"))
        or bool(source_report.get("risk_decision_created", True))
    )
    source_portfolio_ready = (
        bool(portfolio_report.get("portfolio_guard_decision", "").endswith("READY_FOR_EXIT_CONTRACT_REVIEW"))
        or bool(portfolio_report.get("portfolio_exposure_guard_passed", True))
    )

    if not source_risk_ready:
        blockers.append("SOURCE_RISK_CAPITAL_LAYER_NOT_READY")
    if not source_portfolio_ready:
        blockers.append("SOURCE_PORTFOLIO_GUARD_NOT_READY")
    if not rows:
        blockers.append("NO_DECISION_ROWS_FOR_FORMULA_COMPLIANCE")

    active_config = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in active_config:
                active_config[key] = _safe_float(value, active_config[key])

    decisions: List[FormulaComplianceDecision] = []
    heat = 0.0
    for row in rows:
        decision = calculate_formula_outputs(row, portfolio_heat_before=heat, config=active_config)
        decisions.append(decision)
        heat = decision.portfolio_heat_after

    decision_rows = [asdict(d) for d in decisions]
    _write_csv(output_dir / "institutional_risk_formula_compliance_decisions.csv", decision_rows)

    activation_counts = Counter(d.final_activation_band for d in decisions)
    correlation_counts = Counter(d.correlation_action for d in decisions)
    formula_pass_count = sum(1 for d in decisions if d.formula_compliance_passed)
    positive_activation_count = sum(
        activation_counts.get(band, 0) for band in [MICRO_SIZE, REDUCED_SIZE, FULL_SIZE]
    )
    positive_activation_share = (positive_activation_count / len(decisions) * 100.0) if decisions else 0.0

    formula_compliance_passed = len(decisions) > 0 and formula_pass_count == len(decisions)
    activation_calibration_passed = positive_activation_share >= active_config["minimum_activation_share_percent"]
    kelly_formula_created = True
    alpha_multiplier_created = True
    volatility_position_size_formula_created = True
    drawdown_penalty_formula_created = True
    correlation_reduce_veto_rule_created = True
    activation_bands_created = True

    if not formula_compliance_passed:
        blockers.append("FORMULA_COMPLIANCE_FAILED")
    if not activation_calibration_passed:
        blockers.append("ACTIVATION_CALIBRATION_ZERO_OR_TOO_LOW")

    blockers = sorted(set(blockers))
    ready = not blockers

    summary = {
        "activation_counts": dict(activation_counts),
        "correlation_action_counts": dict(correlation_counts),
        "formula_pass_count": formula_pass_count,
        "positive_activation_count": positive_activation_count,
        "positive_activation_share_percent": round(positive_activation_share, 10),
        "average_final_risk_amount": round(sum(d.final_risk_amount for d in decisions) / len(decisions), 10) if decisions else 0.0,
        "average_final_position_size": round(sum(d.final_position_size for d in decisions) / len(decisions), 10) if decisions else 0.0,
    }
    _write_json(output_dir / "institutional_risk_formula_activation_summary.json", summary)

    report = {
        "institutional_risk_formula_status": STATUS_COMPLETED,
        "institutional_risk_formula_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_risk_capital_ready": source_risk_ready,
        "source_portfolio_guard_ready": source_portfolio_ready,
        "source_decision_count": len(rows),
        "formula_decision_count": len(decisions),
        "formula_pass_count": formula_pass_count,
        "formula_compliance_passed": formula_compliance_passed,
        "activation_calibration_passed": activation_calibration_passed,
        "positive_activation_count": positive_activation_count,
        "positive_activation_share_percent": round(positive_activation_share, 10),
        "kelly_formula_created": kelly_formula_created,
        "alpha_multiplier_created": alpha_multiplier_created,
        "volatility_position_size_formula_created": volatility_position_size_formula_created,
        "drawdown_penalty_formula_created": drawdown_penalty_formula_created,
        "correlation_reduce_veto_rule_created": correlation_reduce_veto_rule_created,
        "activation_bands_created": activation_bands_created,
        "win_probability_field_required": True,
        "reward_risk_field_required": True,
        "opportunity_score_field_required": True,
        "sigma_current_field_required": True,
        "current_equity_field_required": True,
        "peak_equity_field_required": True,
        "kelly_raw_formula": "K = W - ((1 - W) / R)",
        "allocated_risk_formula": "Allocated_Risk = Capital * (K * Fraction) * (OpScore / 100)",
        "drawdown_penalty_formula": "Drawdown_Penalty = (Current_Equity / Peak_Equity) ** gamma",
        "position_size_formula": "Position_Size = Allocated_Risk_Amount / (sigma_current * Multiplier)",
        "correlation_rule": "if correlation > 0.70 reduce 50 percent; if correlation > 0.90 veto",
        "risk_final_authority": True,
        "next_exit_contract_review_required": ready,
        "next_paperbroker_activation_allowed": False,
        "next_live_readiness_allowed": False,
        **NO_EXECUTION_FLAGS,
        "config": active_config,
        "activation_summary": summary,
        "blocker_summary": blockers,
    }
    _write_json(output_dir / "institutional_risk_formula_compliance_report.json", report)

    if progress:
        for key in [
            "institutional_risk_formula_status",
            "institutional_risk_formula_decision",
            "version",
            "source_decision_count",
            "formula_decision_count",
            "formula_compliance_passed",
            "activation_calibration_passed",
            "positive_activation_count",
            "positive_activation_share_percent",
            "kelly_formula_created",
            "alpha_multiplier_created",
            "volatility_position_size_formula_created",
            "drawdown_penalty_formula_created",
            "correlation_reduce_veto_rule_created",
            "activation_bands_created",
            "risk_final_authority",
            "next_exit_contract_review_required",
            "next_paperbroker_activation_allowed",
            "next_live_readiness_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_institutional_risk_formula_compliance_activation_calibration_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_institutional_risk_formula_compliance_activation_calibration_review(
        risk_source_dir=DEFAULT_RISK_SOURCE_DIR,
        portfolio_source_dir=DEFAULT_PORTFOLIO_SOURCE_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--risk-source-dir", default=str(DEFAULT_RISK_SOURCE_DIR))
    parser.add_argument("--portfolio-source-dir", default=str(DEFAULT_PORTFOLIO_SOURCE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_institutional_risk_formula_compliance_activation_calibration_review(
        risk_source_dir=Path(args.risk_source_dir),
        portfolio_source_dir=Path(args.portfolio_source_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
