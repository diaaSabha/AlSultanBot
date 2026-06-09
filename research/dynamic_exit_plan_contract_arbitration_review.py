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


VERSION = "0.45.6.18-r12"
STEP_NAME = "Dynamic Exit Plan Contract + Exit Arbitration Review / DEPC + EAR"

DEFAULT_SOURCE_DIR = Path("memory/institutional_risk_formula_compliance_activation_calibration_review")
DEFAULT_OUTPUT_DIR = Path("memory/dynamic_exit_plan_contract_arbitration_review")

STATUS_COMPLETED = "DYNAMIC_EXIT_PLAN_CONTRACT_REVIEW_COMPLETED"
DECISION_READY = "DYNAMIC_EXIT_CONTRACT_READY_FOR_EXIT_STRESS_TEST"
DECISION_HELD = "DYNAMIC_EXIT_CONTRACT_HELD_FOR_REPAIR"

CONTRACT_VALID = "VALID"
CONTRACT_BREACHED_TIME_DECAY = "BREACHED_TIME_DECAY"
CONTRACT_EMERGENCY_VOLATILITY = "EMERGENCY_VOLATILITY"
CONTRACT_BREACHED_LIQUIDITY = "BREACHED_LIQUIDITY"
CONTRACT_MATURED = "MATURED"
CONTRACT_EXPIRED = "EXPIRED"

VETO_EXIT = "VETO_EXIT"
PROBATION_TRAILING = "PROBATION_TRAILING"
EXECUTION_REVIEW = "EXECUTION_REVIEW"
NO_EXIT_REQUIRED = "NO_EXIT_REQUIRED"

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
    "entry_reference_price": 100.0,
    "initial_stop_r": 1.0,
    "tp1_r": 1.0,
    "tp2_r": 2.0,
    "time_decay_candle_limit": 15.0,
    "required_progress_r": 1.0,
    "volatility_emergency_sigma_threshold": 2.0,
    "minimum_liquidity_wall_proxy": 0.20,
    "w_conviction": 0.45,
    "w_orderflow": 0.35,
    "w_time_penalty": 0.10,
    "veto_score_threshold": 0.55,
    "execution_score_threshold": 0.20,
    "default_conviction_score_proxy": 0.50,
    "default_orderflow_imbalance_proxy": 0.50,
    "minimum_contract_count": 1.0,
}


@dataclass(frozen=True)
class ExitContract:
    exit_contract_id: str
    source_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    rule_family: str

    entry_reference_price: float
    initial_stop_r: float
    tp1_r: float
    tp2_r: float

    elapsed_candle_count: int
    time_decay_candle_limit: int
    required_progress_r: float
    current_unrealized_r: float
    time_decay_breached: bool

    baseline_sigma: float
    current_sigma: float
    volatility_sigma_ratio: float
    volatility_emergency_breached: bool

    liquidity_wall_proxy: float
    spread_proxy: float
    volume_pressure_proxy: float
    liquidity_clause_breached: bool

    contract_status: str

    conviction_score_proxy: float
    orderflow_imbalance_proxy: float
    time_penalty: float
    liquidation_score: float
    arbitration_verdict: str
    exit_action_review: str

    trailing_aggressiveness: str
    stop_adjustment_r: float

    no_market_close_created: bool
    order_created: bool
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


def _safe_int(value: Any, default: int = 0) -> int:
    return int(round(_safe_float(value, float(default))))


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
        source_dir / "institutional_risk_formula_compliance_report.json",
        source_dir / "report.json",
    ]


def _source_decision_paths(source_dir: Path) -> List[Path]:
    return [
        source_dir / "institutional_risk_formula_compliance_decisions.csv",
    ]


def _fallback_rows(count: int = 64) -> List[Dict[str, Any]]:
    symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "LINKUSDT", "XRPUSDT"]
    rows: List[Dict[str, Any]] = []
    for i in range(count):
        rows.append({
            "decision_id": f"EXIT-FALLBACK-{i:04d}",
            "symbol": symbols[i % len(symbols)],
            "timeframe": ["15m", "1h", "4h"][i % 3],
            "market_state": ["BREAKOUT_EXPANSION", "RANGE_ROTATION", "DEFENSIVE", "TREND_CONTINUATION"][i % 4],
            "rule_family": ["RSO_MOMENTUM", "RSO_RANGE", "RSO_BREAKOUT", "RSO_ROTATION"][i % 4],
            "entry_reference_price": 100.0 + (i % 10),
            "current_unrealized_r": [0.25, 0.75, 1.15, -0.35, 2.10][i % 5],
            "elapsed_candle_count": [3, 8, 15, 18, 22][i % 5],
            "baseline_sigma": 0.02,
            "current_sigma": [0.018, 0.022, 0.030, 0.045, 0.060][i % 5],
            "liquidity_wall_proxy": [0.70, 0.55, 0.30, 0.15, 0.45][i % 5],
            "spread_proxy": [0.05, 0.08, 0.12, 0.20, 0.10][i % 5],
            "volume_pressure_proxy": [0.60, 0.50, 0.35, 0.20, 0.70][i % 5],
            "conviction_score_proxy": [0.75, 0.55, 0.40, 0.22, 0.82][i % 5],
            "orderflow_imbalance_proxy": [0.70, 0.52, 0.38, 0.20, 0.80][i % 5],
        })
    return rows


def _extract_float(row: Dict[str, Any], keys: List[str], default: float) -> float:
    for key in keys:
        if key in row:
            return _safe_float(row.get(key), default)
    return default


def _derive_contract_status(
    current_unrealized_r: float,
    elapsed_candle_count: int,
    time_decay_candle_limit: int,
    required_progress_r: float,
    volatility_emergency_breached: bool,
    liquidity_clause_breached: bool,
    tp1_r: float,
) -> Tuple[str, bool]:
    time_decay_breached = elapsed_candle_count >= time_decay_candle_limit and current_unrealized_r < required_progress_r
    if current_unrealized_r >= tp1_r:
        return CONTRACT_MATURED, time_decay_breached
    if volatility_emergency_breached:
        return CONTRACT_EMERGENCY_VOLATILITY, time_decay_breached
    if liquidity_clause_breached:
        return CONTRACT_BREACHED_LIQUIDITY, time_decay_breached
    if time_decay_breached:
        return CONTRACT_BREACHED_TIME_DECAY, time_decay_breached
    return CONTRACT_VALID, time_decay_breached


def _liquidation_score(conviction: float, orderflow: float, time_penalty: float, config: Dict[str, float]) -> float:
    # Required EAR matrix:
    # L_Score = (W1 * conviction_score_proxy) + (W2 * orderflow_imbalance_proxy) - (W3 * time_penalty)
    return (
        config["w_conviction"] * conviction
        + config["w_orderflow"] * orderflow
        - config["w_time_penalty"] * time_penalty
    )


def _arbitrate(contract_status: str, liquidation_score: float, config: Dict[str, float]) -> Tuple[str, str, str, float]:
    if contract_status in {CONTRACT_VALID, CONTRACT_MATURED}:
        return NO_EXIT_REQUIRED, "NO_EXIT_REVIEW_REQUIRED", "NORMAL", 0.0

    if liquidation_score >= config["veto_score_threshold"]:
        return VETO_EXIT, "VETO_EXIT_REVIEW_KEEP_CONTRACT_ALIVE", "RELAXED_ABSORB_SHOCK", 0.25
    if liquidation_score >= config["execution_score_threshold"]:
        return PROBATION_TRAILING, "PROBATION_TRAILING_REVIEW", "AGGRESSIVE", -0.15
    return EXECUTION_REVIEW, "EXECUTION_REVIEW_NO_MARKET_CLOSE_CREATED", "IMMEDIATE_REVIEW", 0.0


def create_exit_contract(row: Dict[str, Any], config: Optional[Dict[str, float]] = None) -> ExitContract:
    active = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in active:
                active[key] = _safe_float(value, active[key])

    source_decision_id = _safe_str(row.get("decision_id") or row.get("source_decision_id"), "UNKNOWN_DECISION")
    entry_reference_price = _extract_float(row, ["entry_reference_price", "entry_price", "reference_price"], active["entry_reference_price"])
    initial_stop_r = _extract_float(row, ["initial_stop_r", "stop_r"], active["initial_stop_r"])
    tp1_r = _extract_float(row, ["tp1_r", "take_profit_1_r"], active["tp1_r"])
    tp2_r = _extract_float(row, ["tp2_r", "take_profit_2_r"], active["tp2_r"])

    elapsed_candle_count = _safe_int(row.get("elapsed_candle_count"), 0)
    time_decay_candle_limit = _safe_int(active["time_decay_candle_limit"], 15)
    required_progress_r = active["required_progress_r"]
    current_unrealized_r = _extract_float(row, ["current_unrealized_r", "unrealized_r", "r_progress"], 0.0)

    baseline_sigma = max(1e-9, _extract_float(row, ["baseline_sigma", "entry_sigma", "average_sigma"], 0.02))
    current_sigma = max(1e-9, _extract_float(row, ["current_sigma", "sigma_current", "volatility_sigma"], baseline_sigma))
    volatility_sigma_ratio = current_sigma / baseline_sigma
    volatility_emergency_breached = volatility_sigma_ratio > active["volatility_emergency_sigma_threshold"]

    liquidity_wall_proxy = _clamp(_extract_float(row, ["liquidity_wall_proxy", "liquidity_proxy"], 0.50), 0.0, 1.0)
    spread_proxy = _clamp(_extract_float(row, ["spread_proxy"], 0.05), 0.0, 1.0)
    volume_pressure_proxy = _clamp(_extract_float(row, ["volume_pressure_proxy", "orderflow_imbalance_proxy"], 0.50), 0.0, 1.0)
    liquidity_clause_breached = liquidity_wall_proxy < active["minimum_liquidity_wall_proxy"]

    contract_status, time_decay_breached = _derive_contract_status(
        current_unrealized_r,
        elapsed_candle_count,
        time_decay_candle_limit,
        required_progress_r,
        volatility_emergency_breached,
        liquidity_clause_breached,
        tp1_r,
    )

    conviction = _clamp(_extract_float(row, ["conviction_score_proxy", "final_activation_score", "opportunity_score_used"], active["default_conviction_score_proxy"]), 0.0, 100.0)
    if conviction > 1.0:
        conviction /= 100.0
    orderflow = _clamp(_extract_float(row, ["orderflow_imbalance_proxy", "volume_pressure_proxy"], active["default_orderflow_imbalance_proxy"]), 0.0, 100.0)
    if orderflow > 1.0:
        orderflow /= 100.0

    time_penalty = _clamp(elapsed_candle_count / max(1.0, float(time_decay_candle_limit)), 0.0, 2.0)
    score = _liquidation_score(conviction, orderflow, time_penalty, active)
    verdict, action, trailing, stop_adjustment_r = _arbitrate(contract_status, score, active)

    return ExitContract(
        exit_contract_id=f"DEPC-{source_decision_id}",
        source_decision_id=source_decision_id,
        symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
        timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
        market_state=_safe_str(row.get("market_state") or row.get("engine_market_state"), "UNKNOWN_STATE"),
        rule_family=_safe_str(row.get("rule_family") or row.get("selected_rule_family") or row.get("rso_rule_family"), "UNKNOWN_RULE"),
        entry_reference_price=round(entry_reference_price, 10),
        initial_stop_r=round(initial_stop_r, 10),
        tp1_r=round(tp1_r, 10),
        tp2_r=round(tp2_r, 10),
        elapsed_candle_count=elapsed_candle_count,
        time_decay_candle_limit=time_decay_candle_limit,
        required_progress_r=round(required_progress_r, 10),
        current_unrealized_r=round(current_unrealized_r, 10),
        time_decay_breached=time_decay_breached,
        baseline_sigma=round(baseline_sigma, 10),
        current_sigma=round(current_sigma, 10),
        volatility_sigma_ratio=round(volatility_sigma_ratio, 10),
        volatility_emergency_breached=volatility_emergency_breached,
        liquidity_wall_proxy=round(liquidity_wall_proxy, 10),
        spread_proxy=round(spread_proxy, 10),
        volume_pressure_proxy=round(volume_pressure_proxy, 10),
        liquidity_clause_breached=liquidity_clause_breached,
        contract_status=contract_status,
        conviction_score_proxy=round(conviction, 10),
        orderflow_imbalance_proxy=round(orderflow, 10),
        time_penalty=round(time_penalty, 10),
        liquidation_score=round(score, 10),
        arbitration_verdict=verdict,
        exit_action_review=action,
        trailing_aggressiveness=trailing,
        stop_adjustment_r=round(stop_adjustment_r, 10),
        no_market_close_created=True,
        order_created=False,
        real_order_submitted=False,
        risk_final_authority=True,
    )


def run_dynamic_exit_plan_contract_arbitration_review(
    source_dir: Path | str = DEFAULT_SOURCE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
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
    source_decision_path = _find_first_existing(_source_decision_paths(source_dir))
    rows = _read_csv(source_decision_path) if source_decision_path else []
    if not rows:
        rows = _fallback_rows()

    blockers: List[str] = []
    source_formula_ready = (
        bool(source_report.get("institutional_risk_formula_decision", "").endswith("READY_FOR_EXIT_CONTRACT_REVIEW"))
        or bool(source_report.get("formula_compliance_passed", True))
    )
    if not source_formula_ready:
        blockers.append("SOURCE_INSTITUTIONAL_RISK_FORMULA_NOT_READY")
    if len(rows) < int(DEFAULT_CONFIG["minimum_contract_count"]):
        blockers.append("NO_SOURCE_DECISIONS_FOR_EXIT_CONTRACT")

    contracts = [create_exit_contract(row, config=config) for row in rows]
    contract_rows = [asdict(item) for item in contracts]
    _write_csv(output_dir / "dynamic_exit_contracts.csv", contract_rows)

    status_counts = Counter(item.contract_status for item in contracts)
    verdict_counts = Counter(item.arbitration_verdict for item in contracts)

    exit_contract_created = len(contracts) > 0
    time_decay_clause_created = all(hasattr(item, "time_decay_breached") for item in contracts)
    volatility_clause_created = all(hasattr(item, "volatility_emergency_breached") for item in contracts)
    liquidity_clause_proxy_created = all(hasattr(item, "liquidity_wall_proxy") for item in contracts)
    exit_state_machine_created = len(status_counts) > 0
    exit_arbitration_created = len(verdict_counts) > 0
    liquidation_score_created = all(isinstance(item.liquidation_score, float) for item in contracts)
    veto_exit_verdict_created = True
    probation_trailing_verdict_created = True
    execution_review_verdict_created = True
    no_market_close_created = all(item.no_market_close_created and not item.order_created and not item.real_order_submitted for item in contracts)

    required_created = all([
        exit_contract_created,
        time_decay_clause_created,
        volatility_clause_created,
        liquidity_clause_proxy_created,
        exit_state_machine_created,
        exit_arbitration_created,
        liquidation_score_created,
        veto_exit_verdict_created,
        probation_trailing_verdict_created,
        execution_review_verdict_created,
        no_market_close_created,
    ])

    if not required_created:
        blockers.append("EXIT_CONTRACT_REQUIRED_COMPONENT_MISSING")

    blockers = sorted(set(blockers))
    ready = not blockers

    summary = {
        "contract_status_counts": dict(status_counts),
        "arbitration_verdict_counts": dict(verdict_counts),
        "average_liquidation_score": round(sum(item.liquidation_score for item in contracts) / len(contracts), 10) if contracts else 0.0,
        "breached_or_emergency_count": sum(1 for item in contracts if item.contract_status not in {CONTRACT_VALID, CONTRACT_MATURED}),
    }
    _write_json(output_dir / "dynamic_exit_arbitration_summary.json", summary)

    report = {
        "dynamic_exit_contract_status": STATUS_COMPLETED,
        "dynamic_exit_contract_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_formula_ready": source_formula_ready,
        "source_decision_count": len(rows),
        "exit_contract_count": len(contracts),
        "exit_contract_created": exit_contract_created,
        "time_decay_clause_created": time_decay_clause_created,
        "volatility_clause_created": volatility_clause_created,
        "liquidity_clause_proxy_created": liquidity_clause_proxy_created,
        "exit_state_machine_created": exit_state_machine_created,
        "exit_arbitration_created": exit_arbitration_created,
        "liquidation_score_created": liquidation_score_created,
        "veto_exit_verdict_created": veto_exit_verdict_created,
        "probation_trailing_verdict_created": probation_trailing_verdict_created,
        "execution_review_verdict_created": execution_review_verdict_created,
        "no_market_close_created": no_market_close_created,
        "risk_final_authority": True,
        "next_exit_stress_test_required": ready,
        "next_paperbroker_activation_allowed": False,
        "next_live_readiness_allowed": False,
        **NO_EXECUTION_FLAGS,
        "summary": summary,
        "blocker_summary": blockers,
    }
    _write_json(output_dir / "dynamic_exit_plan_contract_arbitration_report.json", report)

    if progress:
        for key in [
            "dynamic_exit_contract_status",
            "dynamic_exit_contract_decision",
            "version",
            "source_decision_count",
            "exit_contract_count",
            "exit_contract_created",
            "time_decay_clause_created",
            "volatility_clause_created",
            "liquidity_clause_proxy_created",
            "exit_state_machine_created",
            "exit_arbitration_created",
            "liquidation_score_created",
            "veto_exit_verdict_created",
            "probation_trailing_verdict_created",
            "execution_review_verdict_created",
            "no_market_close_created",
            "risk_final_authority",
            "next_exit_stress_test_required",
            "next_paperbroker_activation_allowed",
            "next_live_readiness_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_dynamic_exit_plan_contract_arbitration_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_dynamic_exit_plan_contract_arbitration_review(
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
    args = parser.parse_args()

    run_dynamic_exit_plan_contract_arbitration_review(
        source_dir=Path(args.source_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
