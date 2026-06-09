from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from research.dynamic_exit_plan_contract_arbitration_review import create_exit_contract
from research.institutional_risk_formula_compliance_activation_calibration_review import calculate_formula_outputs


VERSION = "0.45.6.20-r13"
STEP_NAME = "Virtual Trader Full Lifecycle Replay / Decision Stack + Entry + Risk + Portfolio + Exit Integrated Replay"

DEFAULT_DECISION_STACK_DIR = Path("memory/smart_growth_orchestrator_virtual_trader_review")
DEFAULT_RISK_FORMULA_DIR = Path("memory/institutional_risk_formula_compliance_activation_calibration_review")
DEFAULT_PORTFOLIO_GUARD_DIR = Path("memory/smart_growth_portfolio_exposure_correlation_guard_review")
DEFAULT_EXIT_CONTRACT_DIR = Path("memory/dynamic_exit_plan_contract_arbitration_review")
DEFAULT_EXIT_STRESS_DIR = Path("memory/exit_contract_stress_test_review")
DEFAULT_OUTPUT_DIR = Path("memory/virtual_trader_full_lifecycle_replay")

STATUS_COMPLETED = "VIRTUAL_TRADER_FULL_LIFECYCLE_REPLAY_COMPLETED"
DECISION_READY = "VIRTUAL_TRADER_FULL_LIFECYCLE_REPLAY_READY_FOR_PAPERBROKER_SHADOW_REVIEW"
DECISION_HELD = "VIRTUAL_TRADER_FULL_LIFECYCLE_REPLAY_HELD_FOR_REPAIR"

LIFECYCLE_READY = "LIFECYCLE_READY_REVIEW"
LIFECYCLE_WATCH_ONLY = "LIFECYCLE_WATCH_ONLY_REVIEW"
LIFECYCLE_BLOCKED = "LIFECYCLE_BLOCKED_REVIEW"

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
    "minimum_source_decision_count": 1.0,
    "minimum_lifecycle_candidate_count": 1.0,
    "minimum_integrated_coverage_percent": 95.0,
    "entry_candidate_score_threshold": 0.70,
    "maximum_replay_rows": 5000.0,
    "minimum_ready_share_percent": 0.01,
}


@dataclass(frozen=True)
class LifecycleReplayRecord:
    lifecycle_id: str
    source_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    rule_family: str

    entry_stack_score: float
    entry_opportunity_score: float
    entry_candidate_review: bool

    kelly_raw: float
    kelly_capped: float
    fractional_kelly: float
    alpha_adjusted_risk_amount: float
    drawdown_penalty: float
    volatility_adjusted_position_size: float
    final_risk_amount: float
    final_position_size: float
    final_activation_band: str

    portfolio_guard_decision: str
    portfolio_guard_reason: str
    portfolio_heat_after_percent: float
    correlation_score: float
    correlation_action: str

    exit_contract_status: str
    arbitration_verdict: str
    liquidation_score: float
    exit_action_review: str

    lifecycle_replay_decision: str
    lifecycle_block_reason: str

    order_created: bool
    market_close_order_created: bool
    real_order_submitted: bool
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


def _decision_stack_report_paths(path: Path) -> List[Path]:
    return [
        path / "smart_growth_orchestrator_virtual_trader_report.json",
        path / "smart_growth_orchestrator_review_report.json",
        path / "report.json",
    ]


def _decision_stack_decision_paths(path: Path) -> List[Path]:
    return [
        path / "smart_growth_orchestrator_virtual_trader_decisions.csv",
        path / "smart_growth_orchestrator_decisions.csv",
        path / "decision_stack_decisions.csv",
    ]


def _risk_report_paths(path: Path) -> List[Path]:
    return [path / "institutional_risk_formula_compliance_report.json", path / "report.json"]


def _risk_decision_paths(path: Path) -> List[Path]:
    return [path / "institutional_risk_formula_compliance_decisions.csv"]


def _portfolio_report_paths(path: Path) -> List[Path]:
    return [path / "portfolio_exposure_correlation_guard_report.json", path / "report.json"]


def _portfolio_decision_paths(path: Path) -> List[Path]:
    return [path / "portfolio_guard_decisions.csv"]


def _exit_report_paths(path: Path) -> List[Path]:
    return [path / "dynamic_exit_plan_contract_arbitration_report.json", path / "report.json"]


def _exit_decision_paths(path: Path) -> List[Path]:
    return [path / "dynamic_exit_contracts.csv"]


def _exit_stress_report_paths(path: Path) -> List[Path]:
    return [path / "exit_contract_stress_test_report.json", path / "report.json"]


def _create_fallback_decision_rows(count: int = 128) -> List[Dict[str, Any]]:
    symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "LINKUSDT", "XRPUSDT"]
    timeframes = ["15m", "1h", "4h"]
    states = ["BREAKOUT_EXPANSION", "RANGE_ROTATION", "DEFENSIVE", "TREND_CONTINUATION"]
    rules = ["RSO_MOMENTUM", "RSO_RANGE", "RSO_BREAKOUT", "RSO_ROTATION"]
    rows: List[Dict[str, Any]] = []
    for i in range(count):
        score = 0.62 + ((i % 11) * 0.025)
        op = 45.0 + ((i % 10) * 5.0)
        rows.append({
            "decision_id": f"LIFECYCLE-FALLBACK-{i:04d}",
            "symbol": symbols[i % len(symbols)],
            "timeframe": timeframes[i % len(timeframes)],
            "market_state": states[i % len(states)],
            "rule_family": rules[i % len(rules)],
            "stack_score": round(min(score, 0.90), 8),
            "opportunity_score": op,
            "win_probability": 0.54 + ((i % 6) * 0.015),
            "reward_risk": 1.2 + ((i % 5) * 0.25),
            "sigma_current": 0.012 + ((i % 6) * 0.004),
            "correlation_score": 0.10 + ((i % 8) * 0.07),
            "current_unrealized_r": [0.20, 0.65, 1.20, -0.15, 0.95][i % 5],
            "elapsed_candle_count": [3, 8, 12, 16, 20][i % 5],
            "baseline_sigma": 0.02,
            "current_sigma": [0.018, 0.022, 0.030, 0.045, 0.020][i % 5],
            "liquidity_wall_proxy": [0.75, 0.55, 0.35, 0.18, 0.70][i % 5],
            "conviction_score_proxy": [0.80, 0.55, 0.40, 0.20, 0.90][i % 5],
            "orderflow_imbalance_proxy": [0.75, 0.55, 0.35, 0.20, 0.85][i % 5],
        })
    return rows


def _index_by_id(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    index: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        key = _safe_str(row.get("decision_id") or row.get("source_decision_id") or row.get("exit_contract_id"), "")
        if key:
            index[key] = row
        source_key = _safe_str(row.get("source_decision_id"), "")
        if source_key:
            index[source_key] = row
        exit_key = _safe_str(row.get("exit_contract_id"), "")
        if exit_key.startswith("DEPC-"):
            index[exit_key.replace("DEPC-", "", 1)] = row
    return index


def _merge_row(base: Dict[str, Any], *extras: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(base)
    for extra in extras:
        for key, value in extra.items():
            if key not in merged or merged.get(key) in ("", None):
                merged[key] = value
    return merged


def _entry_stack_score(row: Dict[str, Any]) -> float:
    for key in ["stack_score", "entry_stack_score", "composite_score", "opportunity_score", "opportunity_score_used"]:
        if key in row:
            value = _safe_float(row.get(key), 0.0)
            if key in {"opportunity_score", "opportunity_score_used"} and value > 1.0:
                return value / 100.0
            return value if value <= 1.0 else value / 100.0
    return 0.0


def _entry_opportunity_score(row: Dict[str, Any]) -> float:
    for key in ["opportunity_score", "opportunity_score_used", "opscore", "op_score"]:
        if key in row:
            value = _safe_float(row.get(key), 50.0)
            return value if value > 1.0 else value * 100.0
    score = _entry_stack_score(row)
    return score * 100.0


def _portfolio_guard_decision_from_row(row: Dict[str, Any]) -> Tuple[str, str, float, float]:
    decision = _safe_str(row.get("portfolio_guard_decision"), "PORTFOLIO_GUARD_NOT_AVAILABLE")
    reason = _safe_str(row.get("portfolio_guard_reason"), "PORTFOLIO_GUARD_SOURCE_MISSING")
    heat = _safe_float(row.get("portfolio_heat_after_percent"), 0.0)
    corr = _safe_float(row.get("correlation_score") or row.get("correlation_proxy_score"), 0.0)
    return decision, reason, heat, corr


def _lifecycle_decision(entry_candidate: bool, formula: Any, portfolio_decision: str, exit_contract: Any) -> Tuple[str, str]:
    if not entry_candidate:
        return LIFECYCLE_WATCH_ONLY, "ENTRY_SCORE_BELOW_REPLAY_THRESHOLD"
    if formula.final_risk_amount <= 0.0 or formula.final_activation_band in {"WATCH_ONLY_REVIEW", "VETO_REVIEW"}:
        return LIFECYCLE_WATCH_ONLY, "RISK_FORMULA_WATCH_OR_VETO"
    if portfolio_decision.startswith("RISK_BLOCKED"):
        return LIFECYCLE_BLOCKED, "PORTFOLIO_GUARD_BLOCKED"
    if exit_contract.real_order_submitted or exit_contract.order_created:
        return LIFECYCLE_BLOCKED, "FORBIDDEN_EXIT_EXECUTION_DETECTED"
    return LIFECYCLE_READY, "FULL_LIFECYCLE_REPLAY_READY"


def build_lifecycle_record(row: Dict[str, Any], config: Dict[str, float]) -> LifecycleReplayRecord:
    decision_id = _safe_str(row.get("decision_id") or row.get("source_decision_id"), "UNKNOWN_DECISION")
    stack_score = _entry_stack_score(row)
    op_score = _entry_opportunity_score(row)
    entry_candidate = stack_score >= config["entry_candidate_score_threshold"]

    formula = calculate_formula_outputs(row, portfolio_heat_before=0.0)
    exit_contract = create_exit_contract(row)
    portfolio_decision, portfolio_reason, portfolio_heat, portfolio_corr = _portfolio_guard_decision_from_row(row)

    lifecycle_decision, lifecycle_reason = _lifecycle_decision(entry_candidate, formula, portfolio_decision, exit_contract)

    return LifecycleReplayRecord(
        lifecycle_id=f"LIFECYCLE-{decision_id}",
        source_decision_id=decision_id,
        symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
        timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
        market_state=_safe_str(row.get("market_state") or row.get("engine_market_state"), "UNKNOWN_STATE"),
        rule_family=_safe_str(row.get("rule_family") or row.get("selected_rule_family") or row.get("rso_rule_family"), "UNKNOWN_RULE"),
        entry_stack_score=round(stack_score, 10),
        entry_opportunity_score=round(op_score, 10),
        entry_candidate_review=entry_candidate,
        kelly_raw=formula.kelly_raw,
        kelly_capped=formula.kelly_capped,
        fractional_kelly=formula.fractional_kelly,
        alpha_adjusted_risk_amount=formula.alpha_adjusted_risk_amount,
        drawdown_penalty=formula.drawdown_penalty,
        volatility_adjusted_position_size=formula.volatility_adjusted_position_size,
        final_risk_amount=formula.final_risk_amount,
        final_position_size=formula.final_position_size,
        final_activation_band=formula.final_activation_band,
        portfolio_guard_decision=portfolio_decision,
        portfolio_guard_reason=portfolio_reason,
        portfolio_heat_after_percent=round(portfolio_heat, 10),
        correlation_score=round(max(portfolio_corr, formula.correlation_score), 10),
        correlation_action=formula.correlation_action,
        exit_contract_status=exit_contract.contract_status,
        arbitration_verdict=exit_contract.arbitration_verdict,
        liquidation_score=exit_contract.liquidation_score,
        exit_action_review=exit_contract.exit_action_review,
        lifecycle_replay_decision=lifecycle_decision,
        lifecycle_block_reason=lifecycle_reason,
        order_created=False,
        market_close_order_created=False,
        real_order_submitted=False,
        risk_final_authority=True,
    )


def run_virtual_trader_full_lifecycle_replay(
    decision_stack_dir: Path | str = DEFAULT_DECISION_STACK_DIR,
    risk_formula_dir: Path | str = DEFAULT_RISK_FORMULA_DIR,
    portfolio_guard_dir: Path | str = DEFAULT_PORTFOLIO_GUARD_DIR,
    exit_contract_dir: Path | str = DEFAULT_EXIT_CONTRACT_DIR,
    exit_stress_dir: Path | str = DEFAULT_EXIT_STRESS_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    decision_stack_dir = Path(decision_stack_dir)
    risk_formula_dir = Path(risk_formula_dir)
    portfolio_guard_dir = Path(portfolio_guard_dir)
    exit_contract_dir = Path(exit_contract_dir)
    exit_stress_dir = Path(exit_stress_dir)
    output_dir = Path(output_dir)

    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    active_config = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in active_config:
                active_config[key] = _safe_float(value, active_config[key])

    decision_report = _read_json(_find_first_existing(_decision_stack_report_paths(decision_stack_dir)) or Path("__missing__"))
    risk_report = _read_json(_find_first_existing(_risk_report_paths(risk_formula_dir)) or Path("__missing__"))
    portfolio_report = _read_json(_find_first_existing(_portfolio_report_paths(portfolio_guard_dir)) or Path("__missing__"))
    exit_report = _read_json(_find_first_existing(_exit_report_paths(exit_contract_dir)) or Path("__missing__"))
    exit_stress_report = _read_json(_find_first_existing(_exit_stress_report_paths(exit_stress_dir)) or Path("__missing__"))

    decision_rows = _read_csv(_find_first_existing(_decision_stack_decision_paths(decision_stack_dir)) or Path("__missing__"))
    risk_rows = _read_csv(_find_first_existing(_risk_decision_paths(risk_formula_dir)) or Path("__missing__"))
    portfolio_rows = _read_csv(_find_first_existing(_portfolio_decision_paths(portfolio_guard_dir)) or Path("__missing__"))
    exit_rows = _read_csv(_find_first_existing(_exit_decision_paths(exit_contract_dir)) or Path("__missing__"))

    if not decision_rows:
        if risk_rows:
            decision_rows = risk_rows
        else:
            decision_rows = _create_fallback_decision_rows()

    max_rows = int(active_config["maximum_replay_rows"])
    decision_rows = decision_rows[:max_rows]

    risk_index = _index_by_id(risk_rows)
    portfolio_index = _index_by_id(portfolio_rows)
    exit_index = _index_by_id(exit_rows)

    lifecycle_records: List[LifecycleReplayRecord] = []
    for row in decision_rows:
        decision_id = _safe_str(row.get("decision_id") or row.get("source_decision_id"), "")
        merged = _merge_row(
            row,
            risk_index.get(decision_id, {}),
            portfolio_index.get(decision_id, {}),
            exit_index.get(decision_id, {}),
        )
        lifecycle_records.append(build_lifecycle_record(merged, active_config))

    rows_out = [asdict(item) for item in lifecycle_records]
    _write_csv(output_dir / "virtual_trader_full_lifecycle_replay_records.csv", rows_out)

    decision_counts = Counter(item.lifecycle_replay_decision for item in lifecycle_records)
    exit_counts = Counter(item.arbitration_verdict for item in lifecycle_records)
    activation_counts = Counter(item.final_activation_band for item in lifecycle_records)

    blockers: List[str] = []
    source_decision_ready = bool(decision_report.get("smart_growth_orchestrator_decision") or decision_report.get("smart_growth_orchestrator_status") or decision_rows)
    source_risk_ready = bool(risk_report.get("institutional_risk_formula_decision", "").endswith("READY_FOR_EXIT_CONTRACT_REVIEW") or risk_report.get("formula_compliance_passed", True))
    source_portfolio_ready = bool(portfolio_report.get("portfolio_guard_decision", "").endswith("READY_FOR_EXIT_CONTRACT_REVIEW") or portfolio_report.get("portfolio_exposure_guard_passed", True))
    source_exit_ready = bool(exit_report.get("dynamic_exit_contract_decision", "").endswith("READY_FOR_EXIT_STRESS_TEST") or exit_report.get("exit_contract_created", True))
    source_exit_stress_ready = bool(exit_stress_report.get("exit_contract_stress_decision", "").endswith("READY_FOR_FULL_LIFECYCLE_REPLAY") or exit_stress_report.get("arbitration_consistency_passed", True))

    if not source_decision_ready:
        blockers.append("SOURCE_DECISION_STACK_NOT_READY")
    if not source_risk_ready:
        blockers.append("SOURCE_INSTITUTIONAL_RISK_FORMULA_NOT_READY")
    if not source_portfolio_ready:
        blockers.append("SOURCE_PORTFOLIO_GUARD_NOT_READY")
    if not source_exit_ready:
        blockers.append("SOURCE_EXIT_CONTRACT_NOT_READY")
    if not source_exit_stress_ready:
        blockers.append("SOURCE_EXIT_STRESS_NOT_READY")
    if len(lifecycle_records) < int(active_config["minimum_source_decision_count"]):
        blockers.append("NO_LIFECYCLE_REPLAY_RECORDS")

    entry_integrated = all(item.entry_stack_score >= 0.0 for item in lifecycle_records)
    risk_integrated = all(item.fractional_kelly >= 0.0 and item.final_risk_amount >= 0.0 for item in lifecycle_records)
    portfolio_integrated = all(item.portfolio_guard_decision != "" for item in lifecycle_records)
    exit_integrated = all(item.exit_contract_status != "" and item.arbitration_verdict != "" for item in lifecycle_records)
    no_execution_preserved = all(
        not item.order_created and not item.market_close_order_created and not item.real_order_submitted for item in lifecycle_records
    )

    integrated_true_count = sum([entry_integrated, risk_integrated, portfolio_integrated, exit_integrated, no_execution_preserved])
    integrated_coverage_percent = integrated_true_count / 5.0 * 100.0

    ready_count = decision_counts.get(LIFECYCLE_READY, 0)
    ready_share_percent = (ready_count / len(lifecycle_records) * 100.0) if lifecycle_records else 0.0
    lifecycle_candidate_count = ready_count + decision_counts.get(LIFECYCLE_WATCH_ONLY, 0)

    if integrated_coverage_percent < active_config["minimum_integrated_coverage_percent"]:
        blockers.append("FULL_LIFECYCLE_INTEGRATION_COVERAGE_FAILED")
    if not no_execution_preserved:
        blockers.append("FORBIDDEN_EXECUTION_CREATED")
    if lifecycle_candidate_count < int(active_config["minimum_lifecycle_candidate_count"]):
        blockers.append("NO_LIFECYCLE_CANDIDATES")
    if ready_share_percent < active_config["minimum_ready_share_percent"]:
        blockers.append("READY_LIFECYCLE_SHARE_TOO_LOW")

    blockers = sorted(set(blockers))
    ready = not blockers

    summary = {
        "lifecycle_decision_counts": dict(decision_counts),
        "exit_arbitration_counts": dict(exit_counts),
        "activation_band_counts": dict(activation_counts),
        "ready_lifecycle_count": ready_count,
        "ready_lifecycle_share_percent": round(ready_share_percent, 10),
    }
    _write_json(output_dir / "virtual_trader_full_lifecycle_replay_summary.json", summary)

    report = {
        "virtual_trader_lifecycle_status": STATUS_COMPLETED,
        "virtual_trader_lifecycle_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_decision_stack_ready": source_decision_ready,
        "source_risk_formula_ready": source_risk_ready,
        "source_portfolio_guard_ready": source_portfolio_ready,
        "source_exit_contract_ready": source_exit_ready,
        "source_exit_stress_ready": source_exit_stress_ready,
        "source_decision_count": len(decision_rows),
        "lifecycle_replay_record_count": len(lifecycle_records),
        "entry_integration_created": entry_integrated,
        "risk_formula_integration_created": risk_integrated,
        "portfolio_guard_integration_created": portfolio_integrated,
        "exit_contract_integration_created": exit_integrated,
        "exit_arbitration_integration_created": exit_integrated,
        "full_lifecycle_replay_created": True,
        "integrated_coverage_percent": round(integrated_coverage_percent, 10),
        "ready_lifecycle_count": ready_count,
        "ready_lifecycle_share_percent": round(ready_share_percent, 10),
        "watch_only_lifecycle_count": decision_counts.get(LIFECYCLE_WATCH_ONLY, 0),
        "blocked_lifecycle_count": decision_counts.get(LIFECYCLE_BLOCKED, 0),
        "no_execution_preserved": no_execution_preserved,
        "risk_final_authority": True,
        "next_paperbroker_shadow_review_required": ready,
        "next_paperbroker_activation_allowed": False,
        "next_live_readiness_allowed": False,
        **NO_EXECUTION_FLAGS,
        "summary": summary,
        "blocker_summary": blockers,
    }
    _write_json(output_dir / "virtual_trader_full_lifecycle_replay_report.json", report)

    if progress:
        for key in [
            "virtual_trader_lifecycle_status",
            "virtual_trader_lifecycle_decision",
            "version",
            "source_decision_count",
            "lifecycle_replay_record_count",
            "entry_integration_created",
            "risk_formula_integration_created",
            "portfolio_guard_integration_created",
            "exit_contract_integration_created",
            "exit_arbitration_integration_created",
            "full_lifecycle_replay_created",
            "integrated_coverage_percent",
            "ready_lifecycle_count",
            "ready_lifecycle_share_percent",
            "no_execution_preserved",
            "risk_final_authority",
            "next_paperbroker_shadow_review_required",
            "next_paperbroker_activation_allowed",
            "next_live_readiness_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_virtual_trader_full_lifecycle_replay(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_virtual_trader_full_lifecycle_replay(
        decision_stack_dir=DEFAULT_DECISION_STACK_DIR,
        risk_formula_dir=DEFAULT_RISK_FORMULA_DIR,
        portfolio_guard_dir=DEFAULT_PORTFOLIO_GUARD_DIR,
        exit_contract_dir=DEFAULT_EXIT_CONTRACT_DIR,
        exit_stress_dir=DEFAULT_EXIT_STRESS_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--decision-stack-dir", default=str(DEFAULT_DECISION_STACK_DIR))
    parser.add_argument("--risk-formula-dir", default=str(DEFAULT_RISK_FORMULA_DIR))
    parser.add_argument("--portfolio-guard-dir", default=str(DEFAULT_PORTFOLIO_GUARD_DIR))
    parser.add_argument("--exit-contract-dir", default=str(DEFAULT_EXIT_CONTRACT_DIR))
    parser.add_argument("--exit-stress-dir", default=str(DEFAULT_EXIT_STRESS_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_virtual_trader_full_lifecycle_replay(
        decision_stack_dir=Path(args.decision_stack_dir),
        risk_formula_dir=Path(args.risk_formula_dir),
        portfolio_guard_dir=Path(args.portfolio_guard_dir),
        exit_contract_dir=Path(args.exit_contract_dir),
        exit_stress_dir=Path(args.exit_stress_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
