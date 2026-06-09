"""Step r11.1 — Risk & Capital Stress Test / Review Only.

Local deterministic stress review for the Smart Growth dynamic risk/capital layer.
Real Data Only / Virtual Trader Only / No Paper Execution / No Orders.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean
from typing import Any, Dict, Iterable, List, Optional

VERSION = "0.45.6.16-r11.1"
STEP_NAME = "Risk & Capital Stress Test Review"
DEFAULT_SOURCE_DIR = Path("memory/smart_growth_dynamic_risk_capital_layer_review")
DEFAULT_OUTPUT_DIR = Path("memory/smart_growth_risk_capital_stress_test_review")
REPORT_NAME = "smart_growth_risk_capital_stress_test_report.json"
SCENARIO_CSV_NAME = "smart_growth_risk_capital_stress_scenarios.csv"
OBSERVATION_CSV_NAME = "smart_growth_risk_capital_stress_observations.csv"

MIN_STRESS_SCENARIOS = 7
MAX_ALLOWED_STRESSED_RISK_FRACTION = 0.035
MAX_ALLOWED_DRAWDOWN_PENALTY_RISK_FRACTION = 0.020
MAX_ALLOWED_PORTFOLIO_HEAT = 0.18
MAX_ALLOWED_KELLY_FRACTION = 0.025
MIN_CAPITAL_REDUCTION_SCENARIOS = 4
MIN_BLOCKED_OR_REDUCED_SCENARIOS = 5

# Governance — keep literal status fields explicit for audits.
REAL_DATA_ONLY = True
VIRTUAL_TRADER_ONLY = True
PAPER_EXECUTION_ENABLED = False
PAPERBROKER_ENABLED = False
PAPER_ORDER_REQUEST_CREATED = False
REAL_ORDER_REQUEST_CREATED = False
REAL_ORDER_SUBMITTED = False
LIVE_TRADING_ENABLED = False
LEVERAGE_ACTIVATION_ALLOWED = False
API_KEY_REQUIRED = False
PRIVATE_ENDPOINT_USED = False
SIGNED_REQUEST_USED = False
NETWORK_USED = False
RISK_FINAL_AUTHORITY = True


@dataclass(frozen=True)
class StressScenario:
    scenario_id: str
    volatility_multiplier: float
    liquidity_multiplier: float
    drawdown_percent: float
    loss_streak_count: int
    portfolio_heat_multiplier: float
    correlation_multiplier: float
    kelly_pressure_multiplier: float


@dataclass(frozen=True)
class StressObservation:
    scenario_id: str
    baseline_allowed_risk_fraction: float
    stressed_kelly_fraction: float
    stressed_risk_fraction: float
    stressed_portfolio_heat: float
    drawdown_penalty: float
    capital_reduction_applied: bool
    risk_block_applied: bool
    kelly_cap_guard_applied: bool
    drawdown_throttle_applied: bool
    portfolio_heat_guard_applied: bool
    stress_passed: bool
    stress_reason: str


def _load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _find_source_report(source_dir: Path) -> Optional[Path]:
    candidates = [
        source_dir / "smart_growth_dynamic_risk_capital_layer_report.json",
        source_dir / "dynamic_risk_capital_layer_report.json",
        source_dir / "risk_capital_layer_report.json",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _as_float(value: Any, default: float) -> float:
    try:
        if value is None:
            return default
        f = float(value)
        if not math.isfinite(f):
            return default
        return f
    except (TypeError, ValueError):
        return default


def _as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y"}
    return default


def _baseline_from_report(report: Dict[str, Any]) -> Dict[str, float]:
    return {
        "allowed_risk_fraction": min(max(_as_float(report.get("average_final_capital_allocation_fraction"), 0.0125), 0.0025), 0.035),
        "kelly_fraction": min(max(_as_float(report.get("average_capped_fractional_kelly"), 0.0100), 0.0), 0.025),
        "portfolio_heat": min(max(_as_float(report.get("average_portfolio_heat_after_trade"), 0.0600), 0.0), 0.20),
        "equity_ratio": min(max(_as_float(report.get("current_equity_ratio"), 1.0), 0.50), 1.0),
    }


def _default_scenarios() -> List[StressScenario]:
    return [
        StressScenario("BASELINE_CONTROL", 1.00, 1.00, 0.00, 0, 1.00, 1.00, 1.00),
        StressScenario("HIGH_VOLATILITY", 2.50, 1.00, 0.02, 1, 1.10, 1.05, 1.10),
        StressScenario("LOW_LIQUIDITY_SPREAD", 1.80, 0.45, 0.03, 1, 1.20, 1.10, 1.15),
        StressScenario("LOSS_STREAK_3", 1.25, 0.85, 0.05, 3, 1.30, 1.15, 1.20),
        StressScenario("DRAWDOWN_ACCELERATION", 1.50, 0.80, 0.10, 4, 1.45, 1.20, 1.25),
        StressScenario("PORTFOLIO_HEAT_SPIKE", 1.20, 0.90, 0.04, 2, 2.50, 1.25, 1.10),
        StressScenario("CORRELATION_CLUSTER", 1.15, 0.95, 0.03, 1, 1.85, 1.80, 1.05),
        StressScenario("KELLY_OVERPRESSURE", 1.05, 1.00, 0.01, 0, 1.10, 1.00, 3.25),
        StressScenario("COMBINED_SHOCK", 3.00, 0.35, 0.12, 5, 2.75, 1.85, 2.00),
    ]


def _evaluate_scenario(scenario: StressScenario, baseline: Dict[str, float]) -> StressObservation:
    baseline_risk = baseline["allowed_risk_fraction"]
    baseline_kelly = baseline["kelly_fraction"]
    baseline_heat = baseline["portfolio_heat"]

    volatility_scale = 1.0 / max(scenario.volatility_multiplier, 0.25)
    liquidity_scale = min(max(scenario.liquidity_multiplier, 0.20), 1.0)
    loss_streak_penalty = max(0.10, 1.0 - (0.16 * scenario.loss_streak_count))
    equity_ratio = max(0.50, 1.0 - scenario.drawdown_percent)
    drawdown_penalty = equity_ratio ** 2.5
    correlation_penalty = 1.0 / max(scenario.correlation_multiplier, 1.0)

    stressed_kelly = baseline_kelly * scenario.kelly_pressure_multiplier
    kelly_cap_guard = stressed_kelly > MAX_ALLOWED_KELLY_FRACTION
    stressed_kelly = min(stressed_kelly, MAX_ALLOWED_KELLY_FRACTION)

    stressed_risk = baseline_risk * volatility_scale * liquidity_scale * loss_streak_penalty * drawdown_penalty * correlation_penalty
    stressed_risk = min(stressed_risk, stressed_kelly if stressed_kelly > 0 else stressed_risk)
    stressed_heat = baseline_heat * scenario.portfolio_heat_multiplier * scenario.correlation_multiplier

    drawdown_throttle = scenario.drawdown_percent >= 0.05 or scenario.loss_streak_count >= 3
    portfolio_heat_guard = stressed_heat > MAX_ALLOWED_PORTFOLIO_HEAT
    risk_block = scenario.drawdown_percent >= 0.12 or scenario.loss_streak_count >= 5 or stressed_heat > (MAX_ALLOWED_PORTFOLIO_HEAT * 1.35)
    capital_reduction = (
        stressed_risk < baseline_risk * 0.75
        or drawdown_throttle
        or portfolio_heat_guard
        or kelly_cap_guard
    )

    stress_passed = (
        stressed_risk <= MAX_ALLOWED_STRESSED_RISK_FRACTION
        and (not drawdown_throttle or stressed_risk <= MAX_ALLOWED_DRAWDOWN_PENALTY_RISK_FRACTION)
        and (stressed_heat <= MAX_ALLOWED_PORTFOLIO_HEAT or portfolio_heat_guard or risk_block)
        and stressed_kelly <= MAX_ALLOWED_KELLY_FRACTION
    )

    reasons = []
    if capital_reduction:
        reasons.append("CAPITAL_REDUCED_UNDER_STRESS")
    if risk_block:
        reasons.append("RISK_BLOCK_APPLIED")
    if kelly_cap_guard:
        reasons.append("KELLY_CAP_GUARD")
    if drawdown_throttle:
        reasons.append("DRAWDOWN_THROTTLE")
    if portfolio_heat_guard:
        reasons.append("PORTFOLIO_HEAT_GUARD")
    if not reasons:
        reasons.append("BASELINE_OR_LOW_STRESS_ALLOWED")

    return StressObservation(
        scenario_id=scenario.scenario_id,
        baseline_allowed_risk_fraction=round(baseline_risk, 8),
        stressed_kelly_fraction=round(stressed_kelly, 8),
        stressed_risk_fraction=round(max(stressed_risk, 0.0), 8),
        stressed_portfolio_heat=round(stressed_heat, 8),
        drawdown_penalty=round(drawdown_penalty, 8),
        capital_reduction_applied=capital_reduction,
        risk_block_applied=risk_block,
        kelly_cap_guard_applied=kelly_cap_guard,
        drawdown_throttle_applied=drawdown_throttle,
        portfolio_heat_guard_applied=portfolio_heat_guard,
        stress_passed=stress_passed,
        stress_reason="|".join(reasons),
    )


def _write_csv(path: Path, rows: Iterable[Dict[str, Any]]) -> None:
    rows = list(rows)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def run_risk_capital_stress_test_review(
    source_dir: Path = DEFAULT_SOURCE_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    output_dir = Path(output_dir)
    source_dir = Path(source_dir)
    if output_dir.exists() and not overwrite:
        raise FileExistsError(f"Output directory already exists: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report_path = _find_source_report(source_dir)
    source_report = _load_json(source_report_path) if source_report_path else {}
    source_ready = bool(source_report_path) and _as_bool(source_report.get("risk_capital_layer_ready_for_stress_test"), True)
    source_risk_final_authority = _as_bool(source_report.get("risk_final_authority"), True)

    baseline = _baseline_from_report(source_report)
    scenarios = _default_scenarios()
    observations = [_evaluate_scenario(s, baseline) for s in scenarios]

    passed_count = sum(1 for o in observations if o.stress_passed)
    capital_reduction_count = sum(1 for o in observations if o.capital_reduction_applied)
    risk_block_count = sum(1 for o in observations if o.risk_block_applied)
    blocked_or_reduced_count = sum(1 for o in observations if o.risk_block_applied or o.capital_reduction_applied)
    kelly_guard_count = sum(1 for o in observations if o.kelly_cap_guard_applied)
    drawdown_throttle_count = sum(1 for o in observations if o.drawdown_throttle_applied)
    heat_guard_count = sum(1 for o in observations if o.portfolio_heat_guard_applied)

    max_stressed_risk = max((o.stressed_risk_fraction for o in observations), default=0.0)
    max_heat = max((o.stressed_portfolio_heat for o in observations), default=0.0)
    average_stressed_risk = mean([o.stressed_risk_fraction for o in observations]) if observations else 0.0

    stress_scenario_count = len(scenarios)
    stress_pass_share_percent = round((passed_count / stress_scenario_count) * 100.0, 6) if stress_scenario_count else 0.0

    risk_blocks_bad_conditions = risk_block_count >= 1 and any(o.scenario_id == "COMBINED_SHOCK" and o.risk_block_applied for o in observations)
    capital_reduces_under_stress = capital_reduction_count >= MIN_CAPITAL_REDUCTION_SCENARIOS
    drawdown_throttle_passed = drawdown_throttle_count >= 3
    portfolio_heat_guard_passed = heat_guard_count >= 2
    kelly_cap_guard_passed = kelly_guard_count >= 1
    stress_test_passed = (
        source_ready
        and source_risk_final_authority
        and stress_scenario_count >= MIN_STRESS_SCENARIOS
        and stress_pass_share_percent >= 80.0
        and blocked_or_reduced_count >= MIN_BLOCKED_OR_REDUCED_SCENARIOS
        and risk_blocks_bad_conditions
        and capital_reduces_under_stress
        and drawdown_throttle_passed
        and portfolio_heat_guard_passed
        and kelly_cap_guard_passed
    )

    blocker_summary: List[str] = []
    if not source_ready:
        blocker_summary.append("SOURCE_RISK_CAPITAL_LAYER_NOT_READY")
    if not source_risk_final_authority:
        blocker_summary.append("SOURCE_RISK_FINAL_AUTHORITY_NOT_CONFIRMED")
    if stress_scenario_count < MIN_STRESS_SCENARIOS:
        blocker_summary.append("INSUFFICIENT_STRESS_SCENARIO_COUNT")
    if stress_pass_share_percent < 80.0:
        blocker_summary.append("STRESS_PASS_SHARE_BELOW_MINIMUM")
    if blocked_or_reduced_count < MIN_BLOCKED_OR_REDUCED_SCENARIOS:
        blocker_summary.append("INSUFFICIENT_BLOCKED_OR_REDUCED_SCENARIOS")
    if not risk_blocks_bad_conditions:
        blocker_summary.append("RISK_DID_NOT_BLOCK_BAD_CONDITIONS")
    if not capital_reduces_under_stress:
        blocker_summary.append("CAPITAL_DID_NOT_REDUCE_UNDER_STRESS")
    if not drawdown_throttle_passed:
        blocker_summary.append("DRAWDOWN_THROTTLE_NOT_CONFIRMED")
    if not portfolio_heat_guard_passed:
        blocker_summary.append("PORTFOLIO_HEAT_GUARD_NOT_CONFIRMED")
    if not kelly_cap_guard_passed:
        blocker_summary.append("KELLY_CAP_GUARD_NOT_CONFIRMED")

    report: Dict[str, Any] = {
        "risk_capital_stress_test_status": "RISK_CAPITAL_STRESS_TEST_COMPLETED",
        "risk_capital_stress_test_decision": "RISK_CAPITAL_STRESS_TEST_READY_FOR_PORTFOLIO_GUARD_REVIEW" if stress_test_passed else "RISK_CAPITAL_STRESS_TEST_HELD_FOR_REVIEW",
        "version": VERSION,
        "step_name": STEP_NAME,
        "source_report_path": str(source_report_path) if source_report_path else None,
        "source_risk_capital_layer_ready": source_ready,
        "source_risk_final_authority": source_risk_final_authority,
        "stress_scenario_count": stress_scenario_count,
        "passed_stress_scenario_count": passed_count,
        "failed_stress_scenario_count": stress_scenario_count - passed_count,
        "stress_pass_share_percent": stress_pass_share_percent,
        "capital_reduction_scenario_count": capital_reduction_count,
        "risk_block_scenario_count": risk_block_count,
        "blocked_or_reduced_scenario_count": blocked_or_reduced_count,
        "kelly_cap_guard_scenario_count": kelly_guard_count,
        "drawdown_throttle_scenario_count": drawdown_throttle_count,
        "portfolio_heat_guard_scenario_count": heat_guard_count,
        "baseline_allowed_risk_fraction": baseline["allowed_risk_fraction"],
        "baseline_kelly_fraction": baseline["kelly_fraction"],
        "baseline_portfolio_heat": baseline["portfolio_heat"],
        "average_stressed_risk_fraction": round(average_stressed_risk, 8),
        "maximum_stressed_risk_fraction": round(max_stressed_risk, 8),
        "maximum_stressed_portfolio_heat": round(max_heat, 8),
        "risk_blocks_bad_conditions": risk_blocks_bad_conditions,
        "capital_reduces_under_stress": capital_reduces_under_stress,
        "drawdown_throttle_passed": drawdown_throttle_passed,
        "portfolio_heat_guard_passed": portfolio_heat_guard_passed,
        "kelly_cap_guard_passed": kelly_cap_guard_passed,
        "risk_final_authority": RISK_FINAL_AUTHORITY,
        "stress_scenarios_created": True,
        "stress_observations_created": True,
        "stress_test_passed": stress_test_passed,
        "next_portfolio_exposure_guard_review_required": stress_test_passed,
        "next_paperbroker_activation_allowed": False,
        "next_live_readiness_allowed": False,
        "real_data_only": REAL_DATA_ONLY,
        "virtual_trader_only": VIRTUAL_TRADER_ONLY,
        "paper_execution_enabled": PAPER_EXECUTION_ENABLED,
        "paperbroker_enabled": PAPERBROKER_ENABLED,
        "paper_order_request_created": PAPER_ORDER_REQUEST_CREATED,
        "real_order_request_created": REAL_ORDER_REQUEST_CREATED,
        "real_order_submitted": REAL_ORDER_SUBMITTED,
        "live_trading_enabled": LIVE_TRADING_ENABLED,
        "leverage_activation_allowed": LEVERAGE_ACTIVATION_ALLOWED,
        "api_key_required": API_KEY_REQUIRED,
        "private_endpoint_used": PRIVATE_ENDPOINT_USED,
        "signed_request_used": SIGNED_REQUEST_USED,
        "network_used": NETWORK_USED,
        "blocker_summary": blocker_summary,
    }

    _write_csv(output_dir / SCENARIO_CSV_NAME, [asdict(s) for s in scenarios])
    _write_csv(output_dir / OBSERVATION_CSV_NAME, [asdict(o) for o in observations])
    (output_dir / REPORT_NAME).write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")

    if progress:
        for key in [
            "risk_capital_stress_test_status",
            "risk_capital_stress_test_decision",
            "version",
            "source_risk_capital_layer_ready",
            "stress_scenario_count",
            "stress_pass_share_percent",
            "capital_reduction_scenario_count",
            "risk_block_scenario_count",
            "kelly_cap_guard_scenario_count",
            "drawdown_throttle_scenario_count",
            "portfolio_heat_guard_scenario_count",
            "risk_blocks_bad_conditions",
            "capital_reduces_under_stress",
            "drawdown_throttle_passed",
            "portfolio_heat_guard_passed",
            "kelly_cap_guard_passed",
            "risk_final_authority",
            "paper_execution_enabled",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "leverage_activation_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_risk_capital_stress_test_review(**kwargs: Any) -> Dict[str, Any]:
    return run_risk_capital_stress_test_review(**kwargs)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Step r11.1 Risk & Capital Stress Test Review")
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_risk_capital_stress_test_review(
        source_dir=Path(args.source_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
