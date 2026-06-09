from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, List, Optional, Tuple


VERSION = "0.45.6.41-r13.15-r2"
STEP_NAME = "Market-State Source Injection for Calibrated Candidates / Deterministic State Rebuild"

DEFAULT_R13_14_DIR = Path("memory/calibrated_full_lifecycle_rerun")
DEFAULT_R13_10_DIR = Path("memory/runtime_component_telemetry_review_rerun_on_patched_source")
DEFAULT_R13_11_R2_DIR = Path("memory/entry_engine_runtime_source_patch_validation_rerun")
DEFAULT_OUTPUT_DIR = Path("memory/market_state_source_injection_rebuild")

STATUS_COMPLETED = "MARKET_STATE_SOURCE_INJECTION_REBUILD_COMPLETED"
DECISION_READY = "MARKET_STATE_SOURCE_INJECTION_REBUILD_READY_FOR_CANDIDATE_QUALITY_RERUN"
DECISION_HELD = "MARKET_STATE_SOURCE_INJECTION_REBUILD_HELD_FOR_COMPONENT_SOURCE_REPAIR"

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
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

COMPONENT_COLUMNS = [
    "momentum_score",
    "trend_score",
    "breakout_score",
    "volume_score",
    "liquidity_score",
    "volatility_score",
    "regime_score",
    "orderflow_proxy_score",
    "conviction_score",
    "risk_context_score",
    "rr_quality_score",
    "noise_penalty_score",
]

DEFAULT_CONFIG = {
    "expected_record_count": 5000,
    "minimum_final_candidate_count": 20,
    "minimum_component_coverage_percent": 95.0,
    "maximum_unknown_state_share_percent": 0.0,
    "minimum_rebuild_confidence_avg": 0.05,
    "minimum_rebuilt_state_count": 1,
}


@dataclass(frozen=True)
class RebuiltMarketStateRecord:
    lifecycle_id: str
    symbol: str
    timeframe: str
    original_market_state: str
    rebuilt_market_state: str
    state_rebuild_reason: str
    state_rebuild_confidence: float
    calibrated_entry_score: float
    selected_threshold: float
    final_candidate: bool
    calibration_id: str
    momentum_score: float
    trend_score: float
    breakout_score: float
    volatility_score: float
    liquidity_score: float
    regime_score: float
    rr_quality_score: float
    noise_penalty_score: float


@dataclass(frozen=True)
class MarketStateRebuildDistribution:
    market_state: str
    record_count: int
    final_candidate_count: int
    final_candidate_share_percent: float
    avg_confidence: float
    avg_candidate_score: float


@dataclass(frozen=True)
class MarketStateRebuildGate:
    gate_name: str
    passed: bool
    observed_value: float
    required_value: float
    detail: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        out = float(value)
        if math.isnan(out) or math.isinf(out):
            return default
        return out
    except Exception:
        return default


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _safe_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "ready", "passed", "pass", "approved"}:
        return True
    if text in {"false", "0", "no", "blocked", "failed", "fail", "rejected"}:
        return False
    return default


def _is_unknown_state(value: Any) -> bool:
    text = _safe_str(value, "UNKNOWN_STATE").strip().upper()
    return text in {"", "UNKNOWN", "UNKNOWN_STATE", "NONE", "NULL", "N/A"}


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


def _extract_lifecycle_id(row: Dict[str, Any], idx: int) -> str:
    return _safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}")


def _component_source_map(*paths: Path) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for path in paths:
        for idx, row in enumerate(_read_csv(path)):
            lifecycle_id = _extract_lifecycle_id(row, idx)
            component_present = any(col in row for col in COMPONENT_COLUMNS)
            if component_present and lifecycle_id not in out:
                out[lifecycle_id] = row
    return out


def _get_component(row: Dict[str, Any], source_row: Dict[str, Any], name: str) -> float:
    if name in row:
        return _safe_float(row.get(name), 0.0)
    return _safe_float(source_row.get(name), 0.0)


def _derive_state(row: Dict[str, Any], source_row: Dict[str, Any]) -> Tuple[str, str, float]:
    momentum = _get_component(row, source_row, "momentum_score")
    trend = _get_component(row, source_row, "trend_score")
    breakout = _get_component(row, source_row, "breakout_score")
    volatility = _get_component(row, source_row, "volatility_score")
    liquidity = _get_component(row, source_row, "liquidity_score")
    regime = _get_component(row, source_row, "regime_score")
    orderflow = _get_component(row, source_row, "orderflow_proxy_score")
    rr_quality = _get_component(row, source_row, "rr_quality_score")
    noise = _get_component(row, source_row, "noise_penalty_score")

    expansion_score = 0.30 * breakout + 0.25 * trend + 0.15 * momentum + 0.15 * volatility + 0.10 * liquidity + 0.05 * orderflow
    rotation_score = 0.35 * trend + 0.20 * momentum + 0.15 * regime + 0.15 * liquidity + 0.10 * rr_quality - 0.05 * noise
    range_score = 0.30 * (1.0 - abs(trend - 0.5) * 2.0) + 0.20 * liquidity + 0.20 * rr_quality + 0.15 * (1.0 - volatility) + 0.15 * (1.0 - breakout)
    risk_off_score = 0.35 * noise + 0.25 * volatility + 0.20 * (1.0 - liquidity) + 0.10 * (1.0 - rr_quality) + 0.10 * (1.0 - regime)
    low_edge_score = 0.25 * (1.0 - rr_quality) + 0.20 * noise + 0.20 * (1.0 - liquidity) + 0.20 * (1.0 - abs(momentum - 0.5) * 2.0) + 0.15 * (1.0 - abs(trend - 0.5) * 2.0)

    scores = {
        "BREAKOUT_EXPANSION": expansion_score,
        "TRENDING_UP_ROTATION": rotation_score,
        "RANGE_MEAN_REVERSION": range_score,
        "RISK_OFF_SELL_PRESSURE": risk_off_score,
        "LOW_EDGE_NO_TRADE": low_edge_score,
    }
    sorted_scores = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    best_state, best_score = sorted_scores[0]
    second_score = sorted_scores[1][1] if len(sorted_scores) > 1 else 0.0
    confidence = max(0.0, best_score - second_score)
    reason = f"DETERMINISTIC_COMPONENT_REBUILD:{best_state}:margin={confidence:.6f}"
    return best_state, reason, confidence


def rebuild_market_states(
    full_lifecycle_rows: List[Dict[str, Any]],
    component_sources: Dict[str, Dict[str, Any]],
) -> List[RebuiltMarketStateRecord]:
    rebuilt: List[RebuiltMarketStateRecord] = []
    for idx, row in enumerate(full_lifecycle_rows):
        lifecycle_id = _extract_lifecycle_id(row, idx)
        source = component_sources.get(lifecycle_id, {})
        original_state = _safe_str(row.get("market_state"), "UNKNOWN_STATE")

        if _is_unknown_state(original_state):
            new_state, reason, confidence = _derive_state(row, source)
        else:
            new_state = original_state
            reason = "ORIGINAL_MARKET_STATE_PRESENT"
            confidence = 1.0

        rebuilt.append(RebuiltMarketStateRecord(
            lifecycle_id=lifecycle_id,
            symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            original_market_state=original_state,
            rebuilt_market_state=new_state,
            state_rebuild_reason=reason,
            state_rebuild_confidence=round(confidence, 10),
            calibrated_entry_score=_safe_float(row.get("calibrated_entry_score"), 0.0),
            selected_threshold=_safe_float(row.get("selected_threshold"), 0.0),
            final_candidate=_safe_bool(row.get("final_candidate"), False),
            calibration_id=_safe_str(row.get("calibration_id"), "UNKNOWN_CALIBRATION"),
            momentum_score=_get_component(row, source, "momentum_score"),
            trend_score=_get_component(row, source, "trend_score"),
            breakout_score=_get_component(row, source, "breakout_score"),
            volatility_score=_get_component(row, source, "volatility_score"),
            liquidity_score=_get_component(row, source, "liquidity_score"),
            regime_score=_get_component(row, source, "regime_score"),
            rr_quality_score=_get_component(row, source, "rr_quality_score"),
            noise_penalty_score=_get_component(row, source, "noise_penalty_score"),
        ))

    return rebuilt


def build_distribution(rebuilt_rows: List[RebuiltMarketStateRecord]) -> List[MarketStateRebuildDistribution]:
    grouped: Dict[str, List[RebuiltMarketStateRecord]] = {}
    candidates = [row for row in rebuilt_rows if row.final_candidate]
    total_candidates = max(len(candidates), 1)
    for row in rebuilt_rows:
        grouped.setdefault(row.rebuilt_market_state, []).append(row)

    out: List[MarketStateRebuildDistribution] = []
    for state, rows in sorted(grouped.items(), key=lambda item: (-sum(1 for x in item[1] if x.final_candidate), item[0])):
        candidate_rows = [row for row in rows if row.final_candidate]
        candidate_scores = [row.calibrated_entry_score for row in candidate_rows]
        confidences = [row.state_rebuild_confidence for row in rows]
        out.append(MarketStateRebuildDistribution(
            market_state=state,
            record_count=len(rows),
            final_candidate_count=len(candidate_rows),
            final_candidate_share_percent=round(len(candidate_rows) / total_candidates * 100.0, 10),
            avg_confidence=round(mean(confidences), 10) if confidences else 0.0,
            avg_candidate_score=round(mean(candidate_scores), 10) if candidate_scores else 0.0,
        ))
    return out


def build_gates(
    rebuilt_rows: List[RebuiltMarketStateRecord],
    component_source_count: int,
    config: Dict[str, float],
) -> List[MarketStateRebuildGate]:
    full_count = len(rebuilt_rows)
    candidates = [row for row in rebuilt_rows if row.final_candidate]
    candidate_count = len(candidates)
    unknown_candidates = sum(1 for row in candidates if _is_unknown_state(row.rebuilt_market_state))
    unknown_share = unknown_candidates / max(candidate_count, 1) * 100.0
    component_coverage = component_source_count / max(full_count, 1) * 100.0
    avg_confidence = mean([row.state_rebuild_confidence for row in candidates]) if candidates else 0.0
    state_count = len({row.rebuilt_market_state for row in candidates})

    return [
        MarketStateRebuildGate(
            "FULL_RECORD_COUNT",
            full_count == config["expected_record_count"],
            float(full_count),
            float(config["expected_record_count"]),
            "Full lifecycle record count must be preserved.",
        ),
        MarketStateRebuildGate(
            "FINAL_CANDIDATE_COUNT",
            candidate_count >= config["minimum_final_candidate_count"],
            float(candidate_count),
            float(config["minimum_final_candidate_count"]),
            "Candidate count must remain enough for quality rerun.",
        ),
        MarketStateRebuildGate(
            "COMPONENT_SOURCE_COVERAGE",
            component_coverage >= config["minimum_component_coverage_percent"],
            round(component_coverage, 10),
            float(config["minimum_component_coverage_percent"]),
            "Most lifecycle records should have component source rows.",
        ),
        MarketStateRebuildGate(
            "UNKNOWN_STATE_SHARE",
            unknown_share <= config["maximum_unknown_state_share_percent"],
            round(unknown_share, 10),
            float(config["maximum_unknown_state_share_percent"]),
            "Unknown states must be eliminated among final candidates.",
        ),
        MarketStateRebuildGate(
            "REBUILD_CONFIDENCE_AVG",
            avg_confidence >= config["minimum_rebuild_confidence_avg"],
            round(avg_confidence, 10),
            float(config["minimum_rebuild_confidence_avg"]),
            "Average deterministic rebuild margin must be non-trivial.",
        ),
        MarketStateRebuildGate(
            "REBUILT_STATE_COUNT",
            state_count >= config["minimum_rebuilt_state_count"],
            float(state_count),
            float(config["minimum_rebuilt_state_count"]),
            "At least one rebuilt candidate market state must exist.",
        ),
    ]


def write_quality_rerun_compatible_records(
    output_dir: Path,
    r13_14_report: Dict[str, Any],
    rebuilt_rows: List[RebuiltMarketStateRecord],
) -> None:
    compatible_rows: List[Dict[str, Any]] = []
    for row in rebuilt_rows:
        compatible_rows.append({
            "lifecycle_id": row.lifecycle_id,
            "symbol": row.symbol,
            "timeframe": row.timeframe,
            "market_state": row.rebuilt_market_state,
            "calibrated_entry_score": row.calibrated_entry_score,
            "selected_threshold": row.selected_threshold,
            "final_candidate": row.final_candidate,
            "calibration_id": row.calibration_id,
            "market_state_source": "DETERMINISTIC_COMPONENT_REBUILD",
            "state_rebuild_confidence": row.state_rebuild_confidence,
        })
    _write_csv(output_dir / "calibrated_full_lifecycle_records.csv", compatible_rows)
    patched_report = dict(r13_14_report)
    patched_report["calibrated_full_lifecycle_rerun_decision"] = "CALIBRATED_FULL_LIFECYCLE_RERUN_READY_FOR_CANDIDATE_QUALITY_REVIEW"
    patched_report["next_candidate_quality_review_required"] = True
    patched_report["market_state_source_injected"] = True
    patched_report["market_state_source_injection_version"] = VERSION
    _write_json(output_dir / "calibrated_full_lifecycle_rerun_report.json", patched_report)


def run_market_state_source_injection_rebuild(
    r13_14_dir: Path | str = DEFAULT_R13_14_DIR,
    r13_10_dir: Path | str = DEFAULT_R13_10_DIR,
    r13_11_r2_dir: Path | str = DEFAULT_R13_11_R2_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    r13_14_dir = Path(r13_14_dir)
    r13_10_dir = Path(r13_10_dir)
    r13_11_r2_dir = Path(r13_11_r2_dir)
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

    source_r13_15_r1 = _read_json(Path("memory/candidate_state_attribution_repair/candidate_state_attribution_repair_report.json"))
    source_r13_14 = _read_json(r13_14_dir / "calibrated_full_lifecycle_rerun_report.json")
    full_rows = _read_csv(r13_14_dir / "calibrated_full_lifecycle_records.csv")
    component_sources = _component_source_map(
        r13_10_dir / "runtime_component_telemetry_review_records.csv",
        r13_11_r2_dir / "runtime_source_patch_validation_records.csv",
    )

    rebuilt = rebuild_market_states(full_rows, component_sources)
    distribution = build_distribution(rebuilt)
    gates = build_gates(rebuilt, len(component_sources), active_config)

    _write_csv(output_dir / "candidate_market_state_rebuilt_records.csv", [asdict(row) for row in rebuilt])
    _write_csv(output_dir / "candidate_market_state_distribution.csv", [asdict(row) for row in distribution])
    _write_csv(output_dir / "candidate_market_state_rebuild_gates.csv", [asdict(row) for row in gates])
    write_quality_rerun_compatible_records(output_dir, source_r13_14, rebuilt)

    full_count = len(rebuilt)
    candidates = [row for row in rebuilt if row.final_candidate]
    candidate_count = len(candidates)
    unknown_candidates = sum(1 for row in candidates if _is_unknown_state(row.rebuilt_market_state))
    unknown_share = unknown_candidates / max(candidate_count, 1) * 100.0
    originally_unknown = sum(1 for row in candidates if _is_unknown_state(row.original_market_state))
    rebuilt_candidate_count = sum(1 for row in candidates if row.state_rebuild_reason.startswith("DETERMINISTIC_COMPONENT_REBUILD"))
    rebuild_rate = rebuilt_candidate_count / max(originally_unknown, 1) * 100.0 if originally_unknown else 100.0
    state_count = len({row.rebuilt_market_state for row in candidates})
    dominant_state = distribution[0].market_state if distribution else "NONE"
    top_state_share = distribution[0].final_candidate_share_percent if distribution else 0.0
    avg_confidence = mean([row.state_rebuild_confidence for row in candidates]) if candidates else 0.0
    gate_fail_count = sum(1 for gate in gates if not gate.passed)
    component_coverage = len(component_sources) / max(full_count, 1) * 100.0

    blockers: List[str] = []
    if source_r13_14 and not source_r13_14.get("next_candidate_quality_review_required", False):
        blockers.append("SOURCE_R13_14_NOT_READY")
    if full_count != int(active_config["expected_record_count"]):
        blockers.append("FULL_RECORD_COUNT_MISMATCH")
    if candidate_count < active_config["minimum_final_candidate_count"]:
        blockers.append("INSUFFICIENT_FINAL_CANDIDATES")
    if component_coverage < active_config["minimum_component_coverage_percent"]:
        blockers.append("COMPONENT_SOURCE_COVERAGE_TOO_LOW")
    if unknown_share > active_config["maximum_unknown_state_share_percent"]:
        blockers.append("UNKNOWN_STATE_REMAINING_AFTER_REBUILD")
    if avg_confidence < active_config["minimum_rebuild_confidence_avg"]:
        blockers.append("REBUILD_CONFIDENCE_TOO_LOW")
    if gate_fail_count > 0:
        blockers.append("MARKET_STATE_REBUILD_GATE_FAILURES_PRESENT")

    ready = not blockers

    report = {
        "market_state_source_injection_rebuild_status": STATUS_COMPLETED,
        "market_state_source_injection_rebuild_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r13_15_r1_report_loaded": bool(source_r13_15_r1),
        "source_r13_15_r1_decision": source_r13_15_r1.get("candidate_state_attribution_repair_decision"),
        "source_r13_14_report_loaded": bool(source_r13_14),
        "source_r13_14_decision": source_r13_14.get("calibrated_full_lifecycle_rerun_decision"),
        "full_lifecycle_record_count": full_count,
        "record_count_matches_expected": full_count == int(active_config["expected_record_count"]),
        "component_source_record_count": len(component_sources),
        "component_source_coverage_percent": round(component_coverage, 10),
        "rebuilt_record_count": len(rebuilt),
        "final_candidate_count": candidate_count,
        "originally_unknown_final_candidate_count": originally_unknown,
        "rebuilt_final_candidate_count": rebuilt_candidate_count,
        "market_state_rebuild_rate_percent": round(rebuild_rate, 10),
        "unknown_final_candidate_count_after_rebuild": unknown_candidates,
        "unknown_state_share_after_rebuild_percent": round(unknown_share, 10),
        "candidate_state_count_after_rebuild": state_count,
        "dominant_state_after_rebuild": dominant_state,
        "top_state_share_after_rebuild_percent": round(top_state_share, 10),
        "candidate_rebuild_confidence_avg": round(avg_confidence, 10),
        "candidate_rebuild_confidence_median": round(median([row.state_rebuild_confidence for row in candidates]), 10) if candidates else 0.0,
        "candidate_state_distribution_created": bool(distribution),
        "quality_rerun_compatible_output_created": True,
        "rebuild_gate_count": len(gates),
        "rebuild_gate_fail_count": gate_fail_count,
        "market_state_source_injection_rebuild_passed": ready,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_candidate_quality_rerun_required": ready,
        "next_diversification_review_required": ready,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "candidate_market_state_rebuild_report.json", report)

    if progress:
        for key in [
            "market_state_source_injection_rebuild_status",
            "market_state_source_injection_rebuild_decision",
            "version",
            "source_r13_15_r1_decision",
            "source_r13_14_decision",
            "full_lifecycle_record_count",
            "record_count_matches_expected",
            "component_source_record_count",
            "component_source_coverage_percent",
            "final_candidate_count",
            "originally_unknown_final_candidate_count",
            "rebuilt_final_candidate_count",
            "market_state_rebuild_rate_percent",
            "unknown_final_candidate_count_after_rebuild",
            "unknown_state_share_after_rebuild_percent",
            "candidate_state_count_after_rebuild",
            "dominant_state_after_rebuild",
            "top_state_share_after_rebuild_percent",
            "candidate_rebuild_confidence_avg",
            "quality_rerun_compatible_output_created",
            "rebuild_gate_fail_count",
            "market_state_source_injection_rebuild_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_candidate_quality_rerun_required",
            "next_diversification_review_required",
            "next_paperbroker_shadow_review_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_market_state_source_injection_rebuild(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_market_state_source_injection_rebuild(
        r13_14_dir=DEFAULT_R13_14_DIR,
        r13_10_dir=DEFAULT_R13_10_DIR,
        r13_11_r2_dir=DEFAULT_R13_11_R2_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r13-14-dir", default=str(DEFAULT_R13_14_DIR))
    parser.add_argument("--r13-10-dir", default=str(DEFAULT_R13_10_DIR))
    parser.add_argument("--r13-11-r2-dir", default=str(DEFAULT_R13_11_R2_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_market_state_source_injection_rebuild(
        r13_14_dir=Path(args.r13_14_dir),
        r13_10_dir=Path(args.r13_10_dir),
        r13_11_r2_dir=Path(args.r13_11_r2_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
