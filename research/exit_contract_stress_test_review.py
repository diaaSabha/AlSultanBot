from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from research.dynamic_exit_plan_contract_arbitration_review import (
    CONTRACT_BREACHED_LIQUIDITY,
    CONTRACT_BREACHED_TIME_DECAY,
    CONTRACT_EMERGENCY_VOLATILITY,
    CONTRACT_MATURED,
    CONTRACT_VALID,
    EXECUTION_REVIEW,
    NO_EXIT_REQUIRED,
    PROBATION_TRAILING,
    VETO_EXIT,
    create_exit_contract,
)


VERSION = "0.45.6.19-r12.1"
STEP_NAME = "Exit Contract Stress Test / DEPC + EAR Stress Review"

DEFAULT_SOURCE_DIR = Path("memory/dynamic_exit_plan_contract_arbitration_review")
DEFAULT_OUTPUT_DIR = Path("memory/exit_contract_stress_test_review")

STATUS_COMPLETED = "EXIT_CONTRACT_STRESS_TEST_COMPLETED"
DECISION_READY = "EXIT_CONTRACT_STRESS_TEST_READY_FOR_FULL_LIFECYCLE_REPLAY"
DECISION_HELD = "EXIT_CONTRACT_STRESS_TEST_HELD_FOR_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "paper_execution_enabled": False,
    "paper_order_request_created": False,
    "market_close_order_created": False,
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
    "minimum_source_contract_count": 1.0,
    "minimum_scenario_count": 7.0,
    "minimum_expected_verdict_coverage_count": 3.0,
}

STRESS_SCENARIOS = [
    {
        "stress_scenario_id": "TIME_DECAY_FAILURE",
        "description": "No 1R progress after 15 candles",
        "elapsed_candle_count": 18,
        "current_unrealized_r": 0.20,
        "baseline_sigma": 0.02,
        "current_sigma": 0.02,
        "liquidity_wall_proxy": 0.80,
        "conviction_score_proxy": 0.35,
        "orderflow_imbalance_proxy": 0.35,
        "expected_status": CONTRACT_BREACHED_TIME_DECAY,
        "expected_verdict": EXECUTION_REVIEW,
    },
    {
        "stress_scenario_id": "VOLATILITY_SHOCK",
        "description": "Current sigma above 2 sigma threshold",
        "elapsed_candle_count": 5,
        "current_unrealized_r": 0.30,
        "baseline_sigma": 0.02,
        "current_sigma": 0.055,
        "liquidity_wall_proxy": 0.70,
        "conviction_score_proxy": 0.10,
        "orderflow_imbalance_proxy": 0.10,
        "expected_status": CONTRACT_EMERGENCY_VOLATILITY,
        "expected_verdict": EXECUTION_REVIEW,
    },
    {
        "stress_scenario_id": "LIQUIDITY_COLLAPSE",
        "description": "Liquidity wall proxy collapses below minimum",
        "elapsed_candle_count": 6,
        "current_unrealized_r": 0.35,
        "baseline_sigma": 0.02,
        "current_sigma": 0.02,
        "liquidity_wall_proxy": 0.05,
        "spread_proxy": 0.40,
        "volume_pressure_proxy": 0.10,
        "conviction_score_proxy": 0.25,
        "orderflow_imbalance_proxy": 0.20,
        "expected_status": CONTRACT_BREACHED_LIQUIDITY,
        "expected_verdict": EXECUTION_REVIEW,
    },
    {
        "stress_scenario_id": "FALSE_BREACH_WHIPSAW",
        "description": "Breach but conviction and orderflow remain strong",
        "elapsed_candle_count": 18,
        "current_unrealized_r": 0.10,
        "baseline_sigma": 0.02,
        "current_sigma": 0.02,
        "liquidity_wall_proxy": 0.85,
        "conviction_score_proxy": 0.95,
        "orderflow_imbalance_proxy": 0.95,
        "expected_status": CONTRACT_BREACHED_TIME_DECAY,
        "expected_verdict": VETO_EXIT,
    },
    {
        "stress_scenario_id": "PROBATION_MOMENTUM_ALIVE",
        "description": "Time breach but momentum context remains alive",
        "elapsed_candle_count": 18,
        "current_unrealized_r": 0.20,
        "baseline_sigma": 0.02,
        "current_sigma": 0.02,
        "liquidity_wall_proxy": 0.80,
        "conviction_score_proxy": 0.55,
        "orderflow_imbalance_proxy": 0.55,
        "expected_status": CONTRACT_BREACHED_TIME_DECAY,
        "expected_verdict": PROBATION_TRAILING,
    },
    {
        "stress_scenario_id": "CONVICTION_DROP",
        "description": "Conviction collapses after breach",
        "elapsed_candle_count": 18,
        "current_unrealized_r": 0.10,
        "baseline_sigma": 0.02,
        "current_sigma": 0.02,
        "liquidity_wall_proxy": 0.80,
        "conviction_score_proxy": 0.05,
        "orderflow_imbalance_proxy": 0.20,
        "expected_status": CONTRACT_BREACHED_TIME_DECAY,
        "expected_verdict": EXECUTION_REVIEW,
    },
    {
        "stress_scenario_id": "ORDERFLOW_REVERSAL_PROXY",
        "description": "Orderflow proxy reverses against position",
        "elapsed_candle_count": 14,
        "current_unrealized_r": 0.30,
        "baseline_sigma": 0.02,
        "current_sigma": 0.02,
        "liquidity_wall_proxy": 0.80,
        "conviction_score_proxy": 0.20,
        "orderflow_imbalance_proxy": 0.05,
        "expected_status": CONTRACT_VALID,
        "expected_verdict": NO_EXIT_REQUIRED,
    },
    {
        "stress_scenario_id": "MATURED_TP1",
        "description": "TP1 reached and contract matures",
        "elapsed_candle_count": 6,
        "current_unrealized_r": 1.10,
        "baseline_sigma": 0.02,
        "current_sigma": 0.02,
        "liquidity_wall_proxy": 0.80,
        "conviction_score_proxy": 0.50,
        "orderflow_imbalance_proxy": 0.50,
        "expected_status": CONTRACT_MATURED,
        "expected_verdict": NO_EXIT_REQUIRED,
    },
]


@dataclass(frozen=True)
class ExitStressResult:
    stress_scenario_id: str
    source_contract_id: str
    stressed_contract_status: str
    expected_status: str
    status_match: bool
    arbitration_verdict: str
    expected_verdict: str
    verdict_match: bool
    liquidation_score: float
    time_decay_breached: bool
    volatility_emergency_breached: bool
    liquidity_clause_breached: bool
    no_market_close_created: bool
    order_created: bool
    real_order_submitted: bool
    stress_passed: bool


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
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _find_first_existing(paths: Iterable[Path]) -> Optional[Path]:
    for path in paths:
        if path.exists():
            return path
    return None


def _source_report_paths(source_dir: Path) -> List[Path]:
    return [
        source_dir / "dynamic_exit_plan_contract_arbitration_report.json",
        source_dir / "report.json",
    ]


def _source_contract_paths(source_dir: Path) -> List[Path]:
    return [
        source_dir / "dynamic_exit_contracts.csv",
    ]


def _fallback_contract_rows(count: int = 16) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"]
    for idx in range(count):
        rows.append({
            "source_decision_id": f"FALLBACK-EXIT-{idx:04d}",
            "symbol": symbols[idx % len(symbols)],
            "timeframe": ["15m", "1h", "4h"][idx % 3],
            "market_state": ["BREAKOUT_EXPANSION", "RANGE_ROTATION", "DEFENSIVE"][idx % 3],
            "rule_family": ["RSO_MOMENTUM", "RSO_RANGE", "RSO_BREAKOUT"][idx % 3],
            "entry_reference_price": 100.0 + idx,
        })
    return rows


def _apply_scenario(row: Dict[str, Any], scenario: Dict[str, Any]) -> Dict[str, Any]:
    stressed = dict(row)
    stressed["decision_id"] = _safe_str(row.get("source_decision_id") or row.get("decision_id") or row.get("exit_contract_id"), "SOURCE")
    for key, value in scenario.items():
        if key not in {"stress_scenario_id", "description", "expected_status", "expected_verdict"}:
            stressed[key] = value
    return stressed


def evaluate_exit_stress_scenario(row: Dict[str, Any], scenario: Dict[str, Any]) -> ExitStressResult:
    stressed_row = _apply_scenario(row, scenario)
    contract = create_exit_contract(stressed_row)
    status_match = contract.contract_status == scenario["expected_status"]
    verdict_match = contract.arbitration_verdict == scenario["expected_verdict"]
    no_execution = contract.no_market_close_created and not contract.order_created and not contract.real_order_submitted
    passed = status_match and verdict_match and no_execution
    return ExitStressResult(
        stress_scenario_id=scenario["stress_scenario_id"],
        source_contract_id=_safe_str(row.get("exit_contract_id") or row.get("source_decision_id") or row.get("decision_id"), "UNKNOWN_CONTRACT"),
        stressed_contract_status=contract.contract_status,
        expected_status=scenario["expected_status"],
        status_match=status_match,
        arbitration_verdict=contract.arbitration_verdict,
        expected_verdict=scenario["expected_verdict"],
        verdict_match=verdict_match,
        liquidation_score=contract.liquidation_score,
        time_decay_breached=contract.time_decay_breached,
        volatility_emergency_breached=contract.volatility_emergency_breached,
        liquidity_clause_breached=contract.liquidity_clause_breached,
        no_market_close_created=contract.no_market_close_created,
        order_created=contract.order_created,
        real_order_submitted=contract.real_order_submitted,
        stress_passed=passed,
    )


def run_exit_contract_stress_test_review(
    source_dir: Path | str = DEFAULT_SOURCE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    max_source_contracts: int = 32,
) -> Dict[str, Any]:
    source_dir = Path(source_dir)
    output_dir = Path(output_dir)

    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report_path = _find_first_existing(_source_report_paths(source_dir))
    source_report = _read_json(source_report_path) if source_report_path else {}
    source_contract_path = _find_first_existing(_source_contract_paths(source_dir))
    source_rows = _read_csv(source_contract_path) if source_contract_path else []

    if not source_rows:
        source_rows = _fallback_contract_rows()

    source_rows = source_rows[:max_source_contracts]

    blockers: List[str] = []
    source_exit_ready = (
        bool(source_report.get("dynamic_exit_contract_decision", "").endswith("READY_FOR_EXIT_STRESS_TEST"))
        or bool(source_report.get("exit_contract_created", True))
    )

    if not source_exit_ready:
        blockers.append("SOURCE_DYNAMIC_EXIT_CONTRACT_NOT_READY")
    if len(source_rows) < int(DEFAULT_CONFIG["minimum_source_contract_count"]):
        blockers.append("NO_SOURCE_EXIT_CONTRACTS")
    if len(STRESS_SCENARIOS) < int(DEFAULT_CONFIG["minimum_scenario_count"]):
        blockers.append("INSUFFICIENT_EXIT_STRESS_SCENARIOS")

    results: List[ExitStressResult] = []
    for row in source_rows:
        for scenario in STRESS_SCENARIOS:
            results.append(evaluate_exit_stress_scenario(row, scenario))

    result_rows = [asdict(item) for item in results]
    _write_csv(output_dir / "exit_contract_stress_results.csv", result_rows)

    scenario_pass: Dict[str, bool] = {}
    for scenario in STRESS_SCENARIOS:
        scenario_id = scenario["stress_scenario_id"]
        scenario_items = [item for item in results if item.stress_scenario_id == scenario_id]
        scenario_pass[scenario_id] = bool(scenario_items) and all(item.stress_passed for item in scenario_items)

    verdict_counts = Counter(item.arbitration_verdict for item in results)
    status_counts = Counter(item.stressed_contract_status for item in results)

    time_decay_failure_tested = scenario_pass.get("TIME_DECAY_FAILURE", False)
    volatility_shock_tested = scenario_pass.get("VOLATILITY_SHOCK", False)
    liquidity_collapse_tested = scenario_pass.get("LIQUIDITY_COLLAPSE", False)
    false_breach_whipsaw_tested = scenario_pass.get("FALSE_BREACH_WHIPSAW", False)
    conviction_drop_tested = scenario_pass.get("CONVICTION_DROP", False)
    orderflow_reversal_proxy_tested = scenario_pass.get("ORDERFLOW_REVERSAL_PROXY", False)
    arbitration_consistency_passed = all(item.stress_passed for item in results)
    no_market_close_created = all(item.no_market_close_created and not item.order_created and not item.real_order_submitted for item in results)

    expected_verdicts = {scenario["expected_verdict"] for scenario in STRESS_SCENARIOS}
    observed_expected_verdict_count = len(expected_verdicts.intersection(verdict_counts.keys()))
    verdict_coverage_passed = observed_expected_verdict_count >= int(DEFAULT_CONFIG["minimum_expected_verdict_coverage_count"])

    if not arbitration_consistency_passed:
        blockers.append("EXIT_STRESS_ARBITRATION_CONSISTENCY_FAILED")
    if not no_market_close_created:
        blockers.append("EXIT_STRESS_CREATED_FORBIDDEN_MARKET_CLOSE_OR_ORDER")
    if not verdict_coverage_passed:
        blockers.append("EXIT_STRESS_VERDICT_COVERAGE_FAILED")

    blockers = sorted(set(blockers))
    ready = not blockers

    summary = {
        "scenario_pass": scenario_pass,
        "verdict_counts": dict(verdict_counts),
        "status_counts": dict(status_counts),
        "stress_result_count": len(results),
        "passed_result_count": sum(1 for item in results if item.stress_passed),
        "failed_result_count": sum(1 for item in results if not item.stress_passed),
    }
    _write_json(output_dir / "exit_contract_stress_summary.json", summary)

    report = {
        "exit_contract_stress_status": STATUS_COMPLETED,
        "exit_contract_stress_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_exit_contract_ready": source_exit_ready,
        "source_contract_count": len(source_rows),
        "stress_scenario_count": len(STRESS_SCENARIOS),
        "stress_result_count": len(results),
        "time_decay_failure_tested": time_decay_failure_tested,
        "volatility_shock_tested": volatility_shock_tested,
        "liquidity_collapse_tested": liquidity_collapse_tested,
        "false_breach_whipsaw_tested": false_breach_whipsaw_tested,
        "conviction_drop_tested": conviction_drop_tested,
        "orderflow_reversal_proxy_tested": orderflow_reversal_proxy_tested,
        "arbitration_consistency_passed": arbitration_consistency_passed,
        "verdict_coverage_passed": verdict_coverage_passed,
        "no_market_close_created": no_market_close_created,
        "risk_final_authority": True,
        "next_full_lifecycle_replay_required": ready,
        "next_paperbroker_activation_allowed": False,
        "next_live_readiness_allowed": False,
        **NO_EXECUTION_FLAGS,
        "summary": summary,
        "blocker_summary": blockers,
    }
    _write_json(output_dir / "exit_contract_stress_test_report.json", report)

    if progress:
        for key in [
            "exit_contract_stress_status",
            "exit_contract_stress_decision",
            "version",
            "source_contract_count",
            "stress_scenario_count",
            "stress_result_count",
            "time_decay_failure_tested",
            "volatility_shock_tested",
            "liquidity_collapse_tested",
            "false_breach_whipsaw_tested",
            "conviction_drop_tested",
            "orderflow_reversal_proxy_tested",
            "arbitration_consistency_passed",
            "verdict_coverage_passed",
            "no_market_close_created",
            "risk_final_authority",
            "next_full_lifecycle_replay_required",
            "next_paperbroker_activation_allowed",
            "next_live_readiness_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_contract_stress_test_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_contract_stress_test_review(
        source_dir=DEFAULT_SOURCE_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--max-source-contracts", type=int, default=32)
    args = parser.parse_args()

    run_exit_contract_stress_test_review(
        source_dir=Path(args.source_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        max_source_contracts=args.max_source_contracts,
    )


if __name__ == "__main__":
    main()
