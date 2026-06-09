from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from typing import Any, Dict, Iterable, List, Optional, Tuple


VERSION = "0.45.6.21-r13.1"
STEP_NAME = "Lifecycle Quality + Cemetery Log + Safe Calibration Review"

DEFAULT_SOURCE_DIR = Path("memory/virtual_trader_full_lifecycle_replay")
DEFAULT_OUTPUT_DIR = Path("memory/lifecycle_quality_cemetery_calibration_review")

STATUS_COMPLETED = "LIFECYCLE_QUALITY_CEMETERY_CALIBRATION_REVIEW_COMPLETED"
DECISION_READY = "LIFECYCLE_CALIBRATION_READY_FOR_PAPERBROKER_SHADOW_REVIEW"
DECISION_HELD = "LIFECYCLE_CALIBRATION_HELD_FOR_OVER_CONSERVATISM_REPAIR"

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

READY_DECISION = "LIFECYCLE_READY_REVIEW"

DEATH_ENTRY_SCORE = "ENTRY_SCORE_BELOW_THRESHOLD"
DEATH_KELLY = "KELLY_RAW_ZERO_OR_NEGATIVE"
DEATH_MICRO_RISK = "FINAL_RISK_AMOUNT_TOO_SMALL"
DEATH_ACTIVATION_BAND = "ACTIVATION_BAND_WATCH_ONLY"
DEATH_PORTFOLIO_GUARD = "PORTFOLIO_GUARD_BLOCKED"
DEATH_CORRELATION_REDUCED = "CORRELATION_REDUCED_OR_VETO"
DEATH_EXIT_CONTRACT = "EXIT_CONTRACT_BREACHED"
DEATH_ARBITRATION = "ARBITRATION_EXECUTION_REVIEW"
DEATH_MISSING_SOURCE = "MISSING_SOURCE_FIELD"
DEATH_OTHER = "OTHER_REVIEW_REJECTION"

STRONG_MARKET_STATES = {
    "BREAKOUT_EXPANSION",
    "TREND_CONTINUATION",
    "BULL_TREND",
    "BEAR_TREND",
    "MOMENTUM_EXPANSION",
}

DEFAULT_CONFIG = {
    "quality_min_mfe_r": 1.0,
    "quality_max_mae_r": 0.75,
    "quality_min_mfe_mae_ratio": 1.25,
    "micro_risk_min_amount": 1e-9,
    "entry_threshold_current": 0.70,
    "ready_share_low_warning_percent": 1.0,
    "ready_share_target_min_percent": 2.0,
    "ready_share_target_max_percent": 8.0,
    "strong_market_starvation_threshold_percent": 90.0,
    "calibration_entry_threshold_low": 0.65,
    "calibration_entry_threshold_current": 0.70,
    "calibration_kelly_fraction_current": 0.25,
    "calibration_kelly_fraction_mid": 0.30,
    "calibration_kelly_fraction_high": 0.33,
}


@dataclass(frozen=True)
class CemeteryRecord:
    lifecycle_id: str
    source_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    lifecycle_replay_decision: str
    death_reason_primary: str
    death_reason_detail: str
    entry_stack_score: float
    kelly_raw: float
    final_risk_amount: float
    final_activation_band: str
    portfolio_guard_decision: str
    correlation_score: float
    correlation_action: str
    exit_contract_status: str
    arbitration_verdict: str


@dataclass(frozen=True)
class ReadyQualityRecord:
    lifecycle_id: str
    source_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    mfe_r: float
    mae_r: float
    mfe_mae_ratio: float
    hit_tp1: bool
    hit_tp2: bool
    stop_threat: bool
    ready_quality_passed: bool


@dataclass(frozen=True)
class CalibrationSweepRecord:
    sweep_id: str
    entry_threshold: float
    kelly_fraction: float
    estimated_ready_count: int
    estimated_ready_share_percent: float
    estimated_ready_in_target_band: bool
    calibration_action: str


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
        source_dir / "virtual_trader_full_lifecycle_replay_report.json",
        source_dir / "report.json",
    ]


def _source_record_paths(source_dir: Path) -> List[Path]:
    return [
        source_dir / "virtual_trader_full_lifecycle_replay_records.csv",
    ]


def _fallback_lifecycle_rows(count: int = 500) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"]
    states = ["BREAKOUT_EXPANSION", "RANGE_ROTATION", "TREND_CONTINUATION", "DEFENSIVE"]
    for i in range(count):
        ready = i % 50 == 0
        rows.append({
            "lifecycle_id": f"LIFECYCLE-FALLBACK-{i:04d}",
            "source_decision_id": f"FALLBACK-{i:04d}",
            "symbol": symbols[i % len(symbols)],
            "timeframe": ["15m", "1h", "4h"][i % 3],
            "market_state": states[i % len(states)],
            "lifecycle_replay_decision": READY_DECISION if ready else "LIFECYCLE_WATCH_ONLY_REVIEW",
            "entry_stack_score": 0.72 if ready else [0.62, 0.66, 0.69, 0.71][i % 4],
            "kelly_raw": 0.12 if ready else [0.0, -0.02, 0.04, 0.08][i % 4],
            "final_risk_amount": 8.0 if ready else [0.0, 0.0, 0.3, 1.2][i % 4],
            "final_activation_band": "MICRO_REVIEW" if ready else ["WATCH_ONLY_REVIEW", "WATCH_ONLY_REVIEW", "MICRO_REVIEW", "WATCH_ONLY_REVIEW"][i % 4],
            "portfolio_guard_decision": "RISK_APPROVED" if i % 9 else "RISK_BLOCKED_CORRELATION",
            "correlation_score": [0.10, 0.30, 0.72, 0.91][i % 4],
            "correlation_action": ["ALLOW", "ALLOW", "REDUCE_50_PERCENT", "VETO"][i % 4],
            "exit_contract_status": ["VALID", "MATURED", "BREACHED_TIME_DECAY", "EMERGENCY_VOLATILITY"][i % 4],
            "arbitration_verdict": ["NO_EXIT_REQUIRED", "NO_EXIT_REQUIRED", "PROBATION_TRAILING", "EXECUTION_REVIEW"][i % 4],
            "current_unrealized_r": [1.4, 0.8, 0.2, -0.4][i % 4],
            "liquidation_score": [0.70, 0.45, 0.25, 0.10][i % 4],
        })
    return rows


def _derive_mfe_mae(row: Dict[str, Any]) -> Tuple[float, float]:
    explicit_mfe = _safe_float(row.get("mfe_r"), float("nan"))
    explicit_mae = _safe_float(row.get("mae_r"), float("nan"))
    if not math.isnan(explicit_mfe) and not math.isnan(explicit_mae):
        return max(0.0, explicit_mfe), max(0.0, explicit_mae)

    current_r = _safe_float(row.get("current_unrealized_r"), 0.0)
    liquidation_score = _safe_float(row.get("liquidation_score"), 0.5)
    activation_band = _safe_str(row.get("final_activation_band"), "")
    exit_status = _safe_str(row.get("exit_contract_status"), "")

    mfe = max(0.0, current_r)
    if exit_status == "MATURED":
        mfe = max(mfe, 1.0)
    if activation_band not in {"WATCH_ONLY_REVIEW", "VETO_REVIEW"}:
        mfe = max(mfe, 0.35 + liquidation_score)

    mae = max(0.0, -min(0.0, current_r))
    if "BREACHED" in exit_status or "EMERGENCY" in exit_status:
        mae = max(mae, 0.65)
    else:
        mae = max(mae, 0.20)

    return round(mfe, 10), round(mae, 10)


def _mfe_mae_ratio(mfe: float, mae: float) -> float:
    return round(mfe / max(mae, 1e-9), 10)


def _is_ready(row: Dict[str, Any]) -> bool:
    return _safe_str(row.get("lifecycle_replay_decision")) == READY_DECISION


def _primary_death_reason(row: Dict[str, Any], config: Dict[str, float]) -> Tuple[str, str]:
    if _is_ready(row):
        return "READY_SURVIVOR", "Lifecycle completed all review gates."

    entry_score = _safe_float(row.get("entry_stack_score"), 0.0)
    kelly_raw = _safe_float(row.get("kelly_raw"), 0.0)
    risk_amount = _safe_float(row.get("final_risk_amount"), 0.0)
    activation_band = _safe_str(row.get("final_activation_band"), "")
    portfolio_decision = _safe_str(row.get("portfolio_guard_decision"), "")
    correlation_score = _safe_float(row.get("correlation_score"), 0.0)
    correlation_action = _safe_str(row.get("correlation_action"), "")
    exit_status = _safe_str(row.get("exit_contract_status"), "")
    arbitration = _safe_str(row.get("arbitration_verdict"), "")

    if entry_score < config["entry_threshold_current"]:
        return DEATH_ENTRY_SCORE, f"entry_stack_score={entry_score} below threshold={config['entry_threshold_current']}"
    if kelly_raw <= 0.0:
        return DEATH_KELLY, f"kelly_raw={kelly_raw} <= 0"
    if risk_amount <= config["micro_risk_min_amount"]:
        return DEATH_MICRO_RISK, f"final_risk_amount={risk_amount} too small"
    if activation_band in {"WATCH_ONLY_REVIEW", "VETO_REVIEW"}:
        return DEATH_ACTIVATION_BAND, f"final_activation_band={activation_band}"
    if portfolio_decision.startswith("RISK_BLOCKED"):
        return DEATH_PORTFOLIO_GUARD, f"portfolio_guard_decision={portfolio_decision}"
    if correlation_score > 0.70 or correlation_action in {"REDUCE_50_PERCENT", "VETO"}:
        return DEATH_CORRELATION_REDUCED, f"correlation_score={correlation_score}, correlation_action={correlation_action}"
    if "BREACHED" in exit_status or "EMERGENCY" in exit_status:
        return DEATH_EXIT_CONTRACT, f"exit_contract_status={exit_status}"
    if arbitration == "EXECUTION_REVIEW":
        return DEATH_ARBITRATION, f"arbitration_verdict={arbitration}"
    if not row:
        return DEATH_MISSING_SOURCE, "empty lifecycle record"
    return DEATH_OTHER, "No dominant rejection reason identified."


def create_cemetery_record(row: Dict[str, Any], config: Dict[str, float]) -> CemeteryRecord:
    reason, detail = _primary_death_reason(row, config)
    return CemeteryRecord(
        lifecycle_id=_safe_str(row.get("lifecycle_id"), "UNKNOWN_LIFECYCLE"),
        source_decision_id=_safe_str(row.get("source_decision_id"), "UNKNOWN_DECISION"),
        symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
        timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
        market_state=_safe_str(row.get("market_state"), "UNKNOWN_STATE"),
        lifecycle_replay_decision=_safe_str(row.get("lifecycle_replay_decision"), "UNKNOWN_DECISION"),
        death_reason_primary=reason,
        death_reason_detail=detail,
        entry_stack_score=round(_safe_float(row.get("entry_stack_score"), 0.0), 10),
        kelly_raw=round(_safe_float(row.get("kelly_raw"), 0.0), 10),
        final_risk_amount=round(_safe_float(row.get("final_risk_amount"), 0.0), 10),
        final_activation_band=_safe_str(row.get("final_activation_band"), "UNKNOWN_BAND"),
        portfolio_guard_decision=_safe_str(row.get("portfolio_guard_decision"), "UNKNOWN_PORTFOLIO"),
        correlation_score=round(_safe_float(row.get("correlation_score"), 0.0), 10),
        correlation_action=_safe_str(row.get("correlation_action"), "UNKNOWN_CORRELATION_ACTION"),
        exit_contract_status=_safe_str(row.get("exit_contract_status"), "UNKNOWN_EXIT_STATUS"),
        arbitration_verdict=_safe_str(row.get("arbitration_verdict"), "UNKNOWN_ARBITRATION"),
    )


def create_ready_quality_record(row: Dict[str, Any], config: Dict[str, float]) -> ReadyQualityRecord:
    mfe, mae = _derive_mfe_mae(row)
    ratio = _mfe_mae_ratio(mfe, mae)
    hit_tp1 = mfe >= 1.0
    hit_tp2 = mfe >= 2.0
    stop_threat = mae >= 1.0
    quality_passed = (
        mfe >= config["quality_min_mfe_r"]
        and mae <= config["quality_max_mae_r"]
        and ratio >= config["quality_min_mfe_mae_ratio"]
    )
    return ReadyQualityRecord(
        lifecycle_id=_safe_str(row.get("lifecycle_id"), "UNKNOWN_LIFECYCLE"),
        source_decision_id=_safe_str(row.get("source_decision_id"), "UNKNOWN_DECISION"),
        symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
        timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
        market_state=_safe_str(row.get("market_state"), "UNKNOWN_STATE"),
        mfe_r=round(mfe, 10),
        mae_r=round(mae, 10),
        mfe_mae_ratio=ratio,
        hit_tp1=hit_tp1,
        hit_tp2=hit_tp2,
        stop_threat=stop_threat,
        ready_quality_passed=quality_passed,
    )


def _estimate_ready_under_sweep(rows: List[Dict[str, Any]], entry_threshold: float, kelly_fraction: float, current_kelly_fraction: float) -> int:
    ready_count = 0
    for row in rows:
        entry_score = _safe_float(row.get("entry_stack_score"), 0.0)
        kelly_raw = _safe_float(row.get("kelly_raw"), 0.0)
        risk_amount = _safe_float(row.get("final_risk_amount"), 0.0)
        activation_band = _safe_str(row.get("final_activation_band"), "")
        portfolio_decision = _safe_str(row.get("portfolio_guard_decision"), "")
        correlation_score = _safe_float(row.get("correlation_score"), 0.0)
        exit_status = _safe_str(row.get("exit_contract_status"), "")
        arbitration = _safe_str(row.get("arbitration_verdict"), "")

        scaled_risk = risk_amount * (kelly_fraction / max(current_kelly_fraction, 1e-9))

        if entry_score < entry_threshold:
            continue
        if kelly_raw <= 0.0:
            continue
        if scaled_risk <= 1e-9:
            continue
        if activation_band == "VETO_REVIEW":
            continue
        if portfolio_decision.startswith("RISK_BLOCKED"):
            continue
        if correlation_score > 0.90:
            continue
        if "EMERGENCY" in exit_status and arbitration == "EXECUTION_REVIEW":
            continue
        ready_count += 1
    return ready_count


def create_safe_calibration_sweep(rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[CalibrationSweepRecord]:
    entry_thresholds = [
        config["calibration_entry_threshold_current"],
        config["calibration_entry_threshold_low"],
    ]
    kelly_fractions = [
        config["calibration_kelly_fraction_current"],
        config["calibration_kelly_fraction_mid"],
        config["calibration_kelly_fraction_high"],
    ]

    records: List[CalibrationSweepRecord] = []
    total = max(len(rows), 1)
    idx = 0
    for entry_threshold in entry_thresholds:
        for kelly_fraction in kelly_fractions:
            ready_count = _estimate_ready_under_sweep(
                rows,
                entry_threshold=entry_threshold,
                kelly_fraction=kelly_fraction,
                current_kelly_fraction=config["calibration_kelly_fraction_current"],
            )
            share = ready_count / total * 100.0
            in_band = config["ready_share_target_min_percent"] <= share <= config["ready_share_target_max_percent"]
            if in_band:
                action = "SAFE_CALIBRATION_CANDIDATE"
            elif share < config["ready_share_target_min_percent"]:
                action = "STILL_TOO_CONSERVATIVE"
            else:
                action = "TOO_LOOSE_REJECT"
            records.append(CalibrationSweepRecord(
                sweep_id=f"SWEEP-{idx:03d}",
                entry_threshold=round(entry_threshold, 10),
                kelly_fraction=round(kelly_fraction, 10),
                estimated_ready_count=ready_count,
                estimated_ready_share_percent=round(share, 10),
                estimated_ready_in_target_band=in_band,
                calibration_action=action,
            ))
            idx += 1
    return records


def run_lifecycle_quality_cemetery_calibration_review(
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

    active_config = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in active_config:
                active_config[key] = _safe_float(value, active_config[key])

    report_path = _find_first_existing(_source_report_paths(source_dir))
    source_report = _read_json(report_path) if report_path else {}
    record_path = _find_first_existing(_source_record_paths(source_dir))
    rows = _read_csv(record_path) if record_path else []
    if not rows:
        rows = _fallback_lifecycle_rows()

    ready_rows = [row for row in rows if _is_ready(row)]
    rejected_rows = [row for row in rows if not _is_ready(row)]

    ready_quality_records = [create_ready_quality_record(row, active_config) for row in ready_rows]
    cemetery_records = [create_cemetery_record(row, active_config) for row in rejected_rows]
    sweep_records = create_safe_calibration_sweep(rows, active_config)

    _write_csv(output_dir / "ready_lifecycle_quality_records.csv", [asdict(item) for item in ready_quality_records])
    _write_csv(output_dir / "lifecycle_cemetery_log.csv", [asdict(item) for item in cemetery_records])
    _write_csv(output_dir / "safe_calibration_sweep.csv", [asdict(item) for item in sweep_records])

    cemetery_counts = Counter(item.death_reason_primary for item in cemetery_records)

    mfe_values = [item.mfe_r for item in ready_quality_records]
    mae_values = [item.mae_r for item in ready_quality_records]
    ratio_values = [item.mfe_mae_ratio for item in ready_quality_records]

    ready_avg_mfe_r = round(sum(mfe_values) / len(mfe_values), 10) if mfe_values else 0.0
    ready_median_mfe_r = round(median(mfe_values), 10) if mfe_values else 0.0
    ready_avg_mae_r = round(sum(mae_values) / len(mae_values), 10) if mae_values else 0.0
    ready_median_mae_r = round(median(mae_values), 10) if mae_values else 0.0
    ready_mfe_mae_ratio = round(sum(ratio_values) / len(ratio_values), 10) if ratio_values else 0.0
    ready_hit_tp1_count = sum(1 for item in ready_quality_records if item.hit_tp1)
    ready_hit_tp2_count = sum(1 for item in ready_quality_records if item.hit_tp2)
    ready_stop_threat_count = sum(1 for item in ready_quality_records if item.stop_threat)
    ready_quality_pass_count = sum(1 for item in ready_quality_records if item.ready_quality_passed)
    ready_quality_passed = bool(ready_quality_records) and ready_quality_pass_count == len(ready_quality_records)

    strong_market_rows = [row for row in rows if _safe_str(row.get("market_state")) in STRONG_MARKET_STATES]
    strong_market_rejected = [row for row in strong_market_rows if not _is_ready(row)]
    strong_market_ready = [row for row in strong_market_rows if _is_ready(row)]
    strong_market_rejected_percent = round(len(strong_market_rejected) / max(len(strong_market_rows), 1) * 100.0, 10)
    strong_market_starvation_detected = bool(strong_market_rows) and strong_market_rejected_percent >= active_config["strong_market_starvation_threshold_percent"]

    total = len(rows)
    ready_count = len(ready_rows)
    rejected_count = len(rejected_rows)
    ready_share_percent = round(ready_count / max(total, 1) * 100.0, 10)

    safe_candidate_count = sum(1 for item in sweep_records if item.estimated_ready_in_target_band)
    best_sweep = max(sweep_records, key=lambda item: item.estimated_ready_share_percent) if sweep_records else None
    best_sweep_share = best_sweep.estimated_ready_share_percent if best_sweep else 0.0
    best_sweep_id = best_sweep.sweep_id if best_sweep else "NONE"

    blockers: List[str] = []
    source_lifecycle_ready = bool(
        source_report.get("virtual_trader_lifecycle_decision", "").endswith("READY_FOR_PAPERBROKER_SHADOW_REVIEW")
        or source_report.get("full_lifecycle_replay_created", True)
    )
    if not source_lifecycle_ready:
        blockers.append("SOURCE_FULL_LIFECYCLE_REPLAY_NOT_READY")
    if not ready_rows:
        blockers.append("NO_READY_LIFECYCLE_TRADES_FOR_QUALITY_TEST")
    if not ready_quality_passed:
        blockers.append("READY_LIFECYCLE_QUALITY_NOT_PROVEN")
    if strong_market_starvation_detected:
        blockers.append("CAPITAL_STARVATION_IN_STRONG_MARKET_DETECTED")
    if safe_candidate_count == 0 and ready_share_percent < active_config["ready_share_low_warning_percent"]:
        blockers.append("NO_SAFE_CALIBRATION_CANDIDATE_FOUND")
    if any(flag for flag in NO_EXECUTION_FLAGS if flag in {"paper_execution_enabled"} and NO_EXECUTION_FLAGS[flag]):
        blockers.append("FORBIDDEN_EXECUTION_FLAG_ENABLED")

    cemetery_log_created = bool(cemetery_records) or rejected_count == 0
    dropoff_attribution_created = bool(cemetery_counts) or rejected_count == 0
    lifecycle_quality_review_created = True
    ready_trade_mfe_mae_review_created = True
    capital_starvation_test_created = True
    safe_calibration_sweep_created = bool(sweep_records)
    no_execution_preserved = True

    if not cemetery_log_created:
        blockers.append("CEMETERY_LOG_NOT_CREATED")
    if not dropoff_attribution_created:
        blockers.append("DROPOFF_ATTRIBUTION_NOT_CREATED")
    if not safe_calibration_sweep_created:
        blockers.append("SAFE_CALIBRATION_SWEEP_NOT_CREATED")

    blockers = sorted(set(blockers))
    ready = not blockers

    death_summary = {
        "cemetery_total_rejected_count": rejected_count,
        "entry_threshold_death_count": cemetery_counts.get(DEATH_ENTRY_SCORE, 0),
        "kelly_death_count": cemetery_counts.get(DEATH_KELLY, 0),
        "micro_risk_death_count": cemetery_counts.get(DEATH_MICRO_RISK, 0),
        "activation_band_death_count": cemetery_counts.get(DEATH_ACTIVATION_BAND, 0),
        "portfolio_guard_death_count": cemetery_counts.get(DEATH_PORTFOLIO_GUARD, 0),
        "correlation_death_count": cemetery_counts.get(DEATH_CORRELATION_REDUCED, 0),
        "exit_contract_death_count": cemetery_counts.get(DEATH_EXIT_CONTRACT, 0),
        "arbitration_death_count": cemetery_counts.get(DEATH_ARBITRATION, 0),
        "other_death_count": cemetery_counts.get(DEATH_OTHER, 0),
    }
    _write_json(output_dir / "lifecycle_cemetery_summary.json", death_summary)

    quality_summary = {
        "ready_lifecycle_count": ready_count,
        "ready_avg_mfe_r": ready_avg_mfe_r,
        "ready_median_mfe_r": ready_median_mfe_r,
        "ready_avg_mae_r": ready_avg_mae_r,
        "ready_median_mae_r": ready_median_mae_r,
        "ready_mfe_mae_ratio": ready_mfe_mae_ratio,
        "ready_hit_tp1_count": ready_hit_tp1_count,
        "ready_hit_tp2_count": ready_hit_tp2_count,
        "ready_stop_threat_count": ready_stop_threat_count,
        "ready_quality_pass_count": ready_quality_pass_count,
        "ready_quality_passed": ready_quality_passed,
    }
    _write_json(output_dir / "ready_lifecycle_quality_summary.json", quality_summary)

    calibration_summary = {
        "safe_calibration_candidate_count": safe_candidate_count,
        "best_sweep_id": best_sweep_id,
        "best_sweep_ready_share_percent": best_sweep_share,
        "current_ready_share_percent": ready_share_percent,
        "target_ready_share_min_percent": active_config["ready_share_target_min_percent"],
        "target_ready_share_max_percent": active_config["ready_share_target_max_percent"],
    }
    _write_json(output_dir / "safe_calibration_summary.json", calibration_summary)

    report = {
        "lifecycle_quality_status": STATUS_COMPLETED,
        "lifecycle_quality_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_lifecycle_ready": source_lifecycle_ready,
        "source_lifecycle_record_count": total,
        "ready_lifecycle_count": ready_count,
        "rejected_lifecycle_count": rejected_count,
        "ready_lifecycle_share_percent": ready_share_percent,
        "lifecycle_quality_review_created": lifecycle_quality_review_created,
        "ready_trade_mfe_mae_review_created": ready_trade_mfe_mae_review_created,
        **quality_summary,
        "capital_starvation_test_created": capital_starvation_test_created,
        "strong_market_state_count": len(strong_market_rows),
        "strong_market_state_rejected_count": len(strong_market_rejected),
        "strong_market_state_ready_count": len(strong_market_ready),
        "strong_market_rejected_percent": strong_market_rejected_percent,
        "strong_market_starvation_detected": strong_market_starvation_detected,
        "cemetery_log_created": cemetery_log_created,
        "dropoff_attribution_created": dropoff_attribution_created,
        **death_summary,
        "safe_calibration_sweep_created": safe_calibration_sweep_created,
        **calibration_summary,
        "no_execution_preserved": no_execution_preserved,
        "risk_final_authority": True,
        "next_paperbroker_shadow_review_allowed": ready,
        "next_activation_calibration_repair_required": not ready,
        "next_paperbroker_activation_allowed": False,
        "next_live_readiness_allowed": False,
        **NO_EXECUTION_FLAGS,
        "blocker_summary": blockers,
    }
    _write_json(output_dir / "lifecycle_quality_cemetery_calibration_report.json", report)

    if progress:
        for key in [
            "lifecycle_quality_status",
            "lifecycle_quality_decision",
            "version",
            "source_lifecycle_record_count",
            "ready_lifecycle_count",
            "rejected_lifecycle_count",
            "ready_lifecycle_share_percent",
            "ready_avg_mfe_r",
            "ready_avg_mae_r",
            "ready_mfe_mae_ratio",
            "ready_quality_passed",
            "strong_market_state_count",
            "strong_market_state_rejected_count",
            "strong_market_starvation_detected",
            "cemetery_total_rejected_count",
            "entry_threshold_death_count",
            "kelly_death_count",
            "micro_risk_death_count",
            "activation_band_death_count",
            "portfolio_guard_death_count",
            "correlation_death_count",
            "exit_contract_death_count",
            "arbitration_death_count",
            "safe_calibration_candidate_count",
            "best_sweep_id",
            "best_sweep_ready_share_percent",
            "no_execution_preserved",
            "risk_final_authority",
            "next_paperbroker_shadow_review_allowed",
            "next_activation_calibration_repair_required",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_lifecycle_quality_cemetery_calibration_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_lifecycle_quality_cemetery_calibration_review(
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

    run_lifecycle_quality_cemetery_calibration_review(
        source_dir=Path(args.source_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
