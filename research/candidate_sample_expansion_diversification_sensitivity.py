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


VERSION = "0.45.6.43-r13.16-r1"
STEP_NAME = "Candidate Sample Expansion & Diversification Sensitivity Review / NameError Repair"

DEFAULT_MEMORY_DIR = Path("memory")
DEFAULT_BASELINE_DIR = Path("memory/market_state_source_injection_rebuild")
DEFAULT_OUTPUT_DIR = Path("memory/candidate_sample_expansion_diversification_sensitivity")

STATUS_COMPLETED = "CANDIDATE_SAMPLE_EXPANSION_DIVERSIFICATION_SENSITIVITY_COMPLETED"
DECISION_READY = "CANDIDATE_SAMPLE_EXPANSION_DIVERSIFICATION_SENSITIVITY_READY_FOR_DIVERSIFICATION_DECISION_REVIEW"
DECISION_HELD = "CANDIDATE_SAMPLE_EXPANSION_DIVERSIFICATION_SENSITIVITY_HELD_FOR_REAL_DATA_EXPANSION_REPAIR"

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

STATE_KEYS = [
    "market_state",
    "rebuilt_market_state",
    "recovered_market_state",
    "state_label",
    "market_regime",
    "regime",
    "regime_label",
]

DEFAULT_CONFIG = {
    "selected_threshold": 0.70,
    "selected_component_gain": 1.75,
    "selected_signal_weight": 0.75,
    "selected_baseline_weight": 0.25,
    "selected_noisy_weight": 0.0,
    "minimum_expanded_record_count": 20000,
    "target_expanded_record_count": 50000,
    "minimum_expanded_candidate_count": 300,
    "maximum_expanded_candidate_count": 3000,
    "minimum_candidate_state_count_for_diversification": 2,
    "maximum_top_state_share_percent": 85.0,
    "maximum_top_symbol_share_percent": 60.0,
    "maximum_top_timeframe_share_percent": 80.0,
    "maximum_scan_csv_files": 250,
    "maximum_rows_per_csv": 200000,
}


@dataclass(frozen=True)
class ExpansionSourceManifestRecord:
    source_file: str
    row_count_read: int
    usable_row_count: int
    used_row_count: int
    has_score_column: bool
    component_column_count: int
    used_for_expansion: bool


@dataclass(frozen=True)
class ExpandedSensitivityRecord:
    expanded_id: str
    source_file: str
    source_row_number: int
    symbol: str
    timeframe: str
    market_state: str
    expanded_calibrated_score: float
    selected_threshold: float
    threshold_passed: bool
    final_candidate: bool
    state_rebuild_reason: str
    score_source: str
    momentum_score: float
    trend_score: float
    breakout_score: float
    volatility_score: float
    liquidity_score: float
    regime_score: float
    rr_quality_score: float
    noise_penalty_score: float


@dataclass(frozen=True)
class ExpandedDistributionRecord:
    dimension_name: str
    dimension_value: str
    record_count: int
    candidate_count: int
    candidate_share_percent: float
    avg_candidate_score: float


@dataclass(frozen=True)
class ExpansionSensitivityGate:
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


def _read_csv_limited(path: Path, limit: int) -> Tuple[List[Dict[str, Any]], int]:
    if not path.exists() or path.suffix.lower() != ".csv":
        return [], 0
    rows: List[Dict[str, Any]] = []
    total = 0
    try:
        with path.open("r", encoding="utf-8", newline="", errors="ignore") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                total += 1
                if len(rows) < limit:
                    rows.append(row)
    except Exception:
        return [], 0
    return rows, total


def _component_count(row: Dict[str, Any]) -> int:
    return sum(1 for col in COMPONENT_COLUMNS if col in row)


def _component(row: Dict[str, Any], name: str, default: float = 0.5) -> float:
    return max(0.0, min(1.0, _safe_float(row.get(name), default)))


def _has_usable_record(row: Dict[str, Any]) -> bool:
    has_score = any(key in row for key in ["calibrated_entry_score", "expanded_calibrated_score", "final_score", "entry_stack_score"])
    has_components = _component_count(row) >= 4
    return has_score or has_components


def discover_expansion_csv_files(memory_dir: Path, maximum_scan_csv_files: int) -> List[Path]:
    if not memory_dir.exists():
        return []
    preferred_fragments = [
        "market_state_source_injection_rebuild",
        "calibrated_full_lifecycle_rerun",
        "runtime_component",
        "runtime_source",
        "lifecycle",
        "candidate",
        "telemetry",
        "opportunity",
        "strategy",
        "feature",
        "dataset",
    ]
    files = [path for path in memory_dir.rglob("*.csv") if path.is_file()]
    files.sort(key=lambda path: (
        0 if any(fragment in str(path).lower() for fragment in preferred_fragments) else 1,
        len(str(path)),
        str(path).lower(),
    ))
    return files[:maximum_scan_csv_files]


def _extract_state(row: Dict[str, Any]) -> str:
    for key in STATE_KEYS:
        if key in row and not _is_unknown_state(row.get(key)):
            return _safe_str(row.get(key))
    return "UNKNOWN_STATE"


def derive_market_state(row: Dict[str, Any]) -> Tuple[str, str]:
    original_state = _extract_state(row)
    if not _is_unknown_state(original_state):
        return original_state, "SOURCE_STATE_PRESENT"

    momentum = _component(row, "momentum_score")
    trend = _component(row, "trend_score")
    breakout = _component(row, "breakout_score")
    volatility = _component(row, "volatility_score")
    liquidity = _component(row, "liquidity_score")
    regime = _component(row, "regime_score")
    orderflow = _component(row, "orderflow_proxy_score")
    rr_quality = _component(row, "rr_quality_score")
    noise = _component(row, "noise_penalty_score", 0.25)

    expansion = 0.30 * breakout + 0.25 * trend + 0.15 * momentum + 0.15 * volatility + 0.10 * liquidity + 0.05 * orderflow
    rotation = 0.35 * trend + 0.20 * momentum + 0.15 * regime + 0.15 * liquidity + 0.10 * rr_quality - 0.05 * noise
    range_mr = 0.30 * (1.0 - abs(trend - 0.5) * 2.0) + 0.20 * liquidity + 0.20 * rr_quality + 0.15 * (1.0 - volatility) + 0.15 * (1.0 - breakout)
    risk_off = 0.35 * noise + 0.25 * volatility + 0.20 * (1.0 - liquidity) + 0.10 * (1.0 - rr_quality) + 0.10 * (1.0 - regime)
    low_edge = 0.25 * (1.0 - rr_quality) + 0.20 * noise + 0.20 * (1.0 - liquidity) + 0.20 * (1.0 - abs(momentum - 0.5) * 2.0) + 0.15 * (1.0 - abs(trend - 0.5) * 2.0)

    scores = {
        "BREAKOUT_EXPANSION": expansion,
        "TRENDING_UP_ROTATION": rotation,
        "RANGE_MEAN_REVERSION": range_mr,
        "RISK_OFF_SELL_PRESSURE": risk_off,
        "LOW_EDGE_NO_TRADE": low_edge,
    }
    best_state, best_score = max(scores.items(), key=lambda item: item[1])
    return best_state, f"DETERMINISTIC_COMPONENT_STATE:{best_state}:{best_score:.6f}"


def derive_calibrated_score(row: Dict[str, Any], config: Dict[str, float]) -> Tuple[float, str]:
    for key in ["calibrated_entry_score", "expanded_calibrated_score", "final_score", "entry_stack_score"]:
        if key in row:
            return _safe_float(row.get(key), 0.0), f"SOURCE_SCORE:{key}"

    momentum = _component(row, "momentum_score")
    trend = _component(row, "trend_score")
    breakout = _component(row, "breakout_score")
    volume = _component(row, "volume_score")
    liquidity = _component(row, "liquidity_score")
    volatility = _component(row, "volatility_score")
    regime = _component(row, "regime_score")
    orderflow = _component(row, "orderflow_proxy_score")
    conviction = _component(row, "conviction_score")
    rr_quality = _component(row, "rr_quality_score")
    risk_context = _component(row, "risk_context_score")
    noise = _component(row, "noise_penalty_score", 0.25)

    signal = (
        0.18 * momentum
        + 0.18 * trend
        + 0.16 * breakout
        + 0.09 * volume
        + 0.10 * liquidity
        + 0.08 * volatility
        + 0.08 * regime
        + 0.05 * orderflow
        + 0.05 * conviction
        + 0.03 * rr_quality
    )
    baseline = (momentum + trend + breakout + liquidity + rr_quality + risk_context) / 6.0
    raw = config["selected_signal_weight"] * signal + config["selected_baseline_weight"] * baseline - config["selected_noisy_weight"] * noise
    score = max(0.0, min(1.0, 0.50 + (raw - 0.50) * config["selected_component_gain"]))
    return score, "DETERMINISTIC_COMPONENT_SCORE_REBUILD"


def _row_key(row: Dict[str, Any], path: Path, row_number: int) -> str:
    lifecycle_id = _safe_str(row.get("lifecycle_id"), "")
    if lifecycle_id:
        return lifecycle_id
    symbol = _safe_str(row.get("symbol"), "UNKNOWN_SYMBOL")
    timeframe = _safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME")
    timestamp = _safe_str(row.get("timestamp") or row.get("open_time") or row.get("close_time") or row.get("datetime"), "")
    if timestamp:
        return f"{symbol}|{timeframe}|{timestamp}"
    return f"{path.as_posix()}|{row_number}"


def build_expanded_sensitivity_records(
    memory_dir: Path,
    config: Dict[str, float],
    progress: bool = False,
) -> Tuple[List[ExpandedSensitivityRecord], List[ExpansionSourceManifestRecord]]:
    files = discover_expansion_csv_files(memory_dir, int(config["maximum_scan_csv_files"]))
    records: List[ExpandedSensitivityRecord] = []
    manifest: List[ExpansionSourceManifestRecord] = []
    seen_keys: set[str] = set()
    target = int(config["target_expanded_record_count"])

    for path in files:
        if len(records) >= target:
            break
        rows, total_count = _read_csv_limited(path, int(config["maximum_rows_per_csv"]))
        if not rows:
            continue
        usable_rows = [row for row in rows if _has_usable_record(row)]
        component_count_sample = max((_component_count(row) for row in rows[:20]), default=0)
        has_score = any(any(key in row for key in ["calibrated_entry_score", "expanded_calibrated_score", "final_score", "entry_stack_score"]) for row in rows[:20])
        used_count = 0

        for row_number, row in enumerate(usable_rows):
            if len(records) >= target:
                break
            key = _row_key(row, path, row_number)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            score, score_source = derive_calibrated_score(row, config)
            state, state_reason = derive_market_state(row)
            threshold = config["selected_threshold"]
            threshold_passed = score >= threshold
            expanded_id = f"EXP-{len(records) + 1:06d}"

            records.append(ExpandedSensitivityRecord(
                expanded_id=expanded_id,
                source_file=str(path),
                source_row_number=row_number,
                symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
                timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
                market_state=state,
                expanded_calibrated_score=round(score, 10),
                selected_threshold=round(threshold, 10),
                threshold_passed=threshold_passed,
                final_candidate=threshold_passed,
                state_rebuild_reason=state_reason,
                score_source=score_source,
                momentum_score=_component(row, "momentum_score"),
                trend_score=_component(row, "trend_score"),
                breakout_score=_component(row, "breakout_score"),
                volatility_score=_component(row, "volatility_score"),
                liquidity_score=_component(row, "liquidity_score"),
                regime_score=_component(row, "regime_score"),
                rr_quality_score=_component(row, "rr_quality_score"),
                noise_penalty_score=_component(row, "noise_penalty_score", 0.25),
            ))
            used_count += 1

        manifest.append(ExpansionSourceManifestRecord(
            source_file=str(path),
            row_count_read=total_count,
            usable_row_count=len(usable_rows),
            used_row_count=used_count,
            has_score_column=has_score,
            component_column_count=component_count_sample,
            used_for_expansion=used_count > 0,
        ))

    return records, manifest


def build_distribution(records: List[ExpandedSensitivityRecord]) -> List[ExpandedDistributionRecord]:
    candidates = [row for row in records if row.final_candidate]
    total_candidates = max(len(candidates), 1)
    out: List[ExpandedDistributionRecord] = []

    for dimension in ["market_state", "symbol", "timeframe"]:
        grouped: Dict[str, List[ExpandedSensitivityRecord]] = {}
        for row in records:
            grouped.setdefault(getattr(row, dimension), []).append(row)
        for value, rows in sorted(grouped.items(), key=lambda item: (-sum(1 for x in item[1] if x.final_candidate), item[0])):
            candidate_rows = [row for row in rows if row.final_candidate]
            scores = [row.expanded_calibrated_score for row in candidate_rows]
            out.append(ExpandedDistributionRecord(
                dimension_name=dimension,
                dimension_value=value,
                record_count=len(rows),
                candidate_count=len(candidate_rows),
                candidate_share_percent=round(len(candidate_rows) / total_candidates * 100.0, 10),
                avg_candidate_score=round(mean(scores), 10) if scores else 0.0,
            ))
    return out


def _summarize_top(distribution: List[ExpandedDistributionRecord], dimension: str) -> Tuple[str, float, int]:
    rows = [row for row in distribution if row.dimension_name == dimension]
    if not rows:
        return "NONE", 0.0, 0
    top = rows[0]
    return top.dimension_value, top.candidate_share_percent, len(rows)


def build_gates(records: List[ExpandedSensitivityRecord], distribution: List[ExpandedDistributionRecord], config: Dict[str, float]) -> List[ExpansionSensitivityGate]:
    candidates = [row for row in records if row.final_candidate]
    state_values = {row.market_state for row in candidates}
    _, top_symbol_share, _ = _summarize_top(distribution, "symbol")
    _, top_state_share, _ = _summarize_top(distribution, "market_state")
    _, top_timeframe_share, _ = _summarize_top(distribution, "timeframe")

    return [
        ExpansionSensitivityGate("EXPANDED_RECORD_COUNT", len(records) >= config["minimum_expanded_record_count"], float(len(records)), float(config["minimum_expanded_record_count"]), "Expanded real-data population must be large enough."),
        ExpansionSensitivityGate("EXPANDED_CANDIDATE_COUNT_MIN", len(candidates) >= config["minimum_expanded_candidate_count"], float(len(candidates)), float(config["minimum_expanded_candidate_count"]), "Expanded candidate count must be large enough."),
        ExpansionSensitivityGate("EXPANDED_CANDIDATE_COUNT_MAX", len(candidates) <= config["maximum_expanded_candidate_count"], float(len(candidates)), float(config["maximum_expanded_candidate_count"]), "Expanded candidate count must not flood."),
        ExpansionSensitivityGate("STATE_DIVERSIFICATION", len(state_values) >= config["minimum_candidate_state_count_for_diversification"], float(len(state_values)), float(config["minimum_candidate_state_count_for_diversification"]), "Expansion should reveal whether multiple market states can pass unchanged threshold."),
        ExpansionSensitivityGate("TOP_STATE_CONCENTRATION", top_state_share <= config["maximum_top_state_share_percent"], round(top_state_share, 10), float(config["maximum_top_state_share_percent"]), "Top state share must not dominate expanded candidates."),
        ExpansionSensitivityGate("TOP_SYMBOL_CONCENTRATION", top_symbol_share <= config["maximum_top_symbol_share_percent"], round(top_symbol_share, 10), float(config["maximum_top_symbol_share_percent"]), "Top symbol share must not dominate expanded candidates."),
        ExpansionSensitivityGate("TOP_TIMEFRAME_CONCENTRATION", top_timeframe_share <= config["maximum_top_timeframe_share_percent"], round(top_timeframe_share, 10), float(config["maximum_top_timeframe_share_percent"]), "Top timeframe share must not dominate expanded candidates."),
    ]


def run_candidate_sample_expansion_diversification_sensitivity(
    memory_dir: Path | str = DEFAULT_MEMORY_DIR,
    baseline_dir: Path | str = DEFAULT_BASELINE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    memory_dir = Path(memory_dir)
    baseline_dir = Path(baseline_dir)
    output_dir = Path(output_dir)

    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    cfg = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in cfg:
                cfg[key] = _safe_float(value, cfg[key])

    baseline = _read_json(baseline_dir / "candidate_market_state_rebuild_report.json")
    records, manifest = build_expanded_sensitivity_records(memory_dir, cfg, progress=progress)
    distribution = build_distribution(records)
    gates = build_gates(records, distribution, cfg)

    _write_csv(output_dir / "expanded_candidate_sensitivity_records.csv", [asdict(row) for row in records])
    _write_csv(output_dir / "expanded_candidate_sensitivity_candidates.csv", [asdict(row) for row in records if row.final_candidate])
    _write_csv(output_dir / "expanded_candidate_distribution.csv", [asdict(row) for row in distribution])
    _write_csv(output_dir / "expanded_candidate_expansion_source_manifest.csv", [asdict(row) for row in manifest])
    _write_csv(output_dir / "expanded_candidate_sensitivity_gates.csv", [asdict(row) for row in gates])

    candidates = [row for row in records if row.final_candidate]
    scores = [row.expanded_calibrated_score for row in candidates]
    dominant_state, top_state_share, state_count = _summarize_top(distribution, "market_state")
    dominant_symbol, top_symbol_share, symbol_count = _summarize_top(distribution, "symbol")
    dominant_timeframe, top_timeframe_share, timeframe_count = _summarize_top(distribution, "timeframe")
    gate_fail_count = sum(1 for gate in gates if not gate.passed)

    blockers: List[str] = []
    if len(records) < cfg["minimum_expanded_record_count"]:
        blockers.append("INSUFFICIENT_EXPANDED_RECORD_COUNT")
    if len(candidates) < cfg["minimum_expanded_candidate_count"]:
        blockers.append("INSUFFICIENT_EXPANDED_CANDIDATE_COUNT")
    if len(candidates) > cfg["maximum_expanded_candidate_count"]:
        blockers.append("EXPANDED_CANDIDATE_FLOOD")
    if gate_fail_count > 0:
        blockers.append("EXPANSION_SENSITIVITY_GATE_FAILURES_PRESENT")

    diversification_improved = (
        state_count >= cfg["minimum_candidate_state_count_for_diversification"]
        and top_state_share <= cfg["maximum_top_state_share_percent"]
        and top_symbol_share <= cfg["maximum_top_symbol_share_percent"]
        and top_timeframe_share <= cfg["maximum_top_timeframe_share_percent"]
    )
    ready = not blockers

    report = {
        "candidate_sample_expansion_sensitivity_status": STATUS_COMPLETED,
        "candidate_sample_expansion_sensitivity_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "baseline_report_loaded": bool(baseline),
        "baseline_decision": baseline.get("market_state_source_injection_rebuild_decision"),
        "selected_threshold_used": cfg["selected_threshold"],
        "threshold_changed": False,
        "score_weights_changed": False,
        "memory_dir_scanned": str(memory_dir),
        "expansion_source_file_count": len(manifest),
        "expansion_source_file_used_count": sum(1 for item in manifest if item.used_for_expansion),
        "expanded_record_count": len(records),
        "expanded_record_target": int(cfg["target_expanded_record_count"]),
        "expanded_candidate_count": len(candidates),
        "expanded_candidate_share_percent": round(len(candidates) / max(len(records), 1) * 100.0, 10),
        "candidate_score_avg": round(mean(scores), 10) if scores else 0.0,
        "candidate_score_median": round(median(scores), 10) if scores else 0.0,
        "candidate_score_std": round(pstdev(scores), 10) if len(scores) > 1 else 0.0,
        "expanded_candidate_state_count": state_count,
        "expanded_candidate_symbol_count": symbol_count,
        "expanded_candidate_timeframe_count": timeframe_count,
        "dominant_state": dominant_state,
        "top_state_share_percent": round(top_state_share, 10),
        "dominant_symbol": dominant_symbol,
        "top_symbol_share_percent": round(top_symbol_share, 10),
        "dominant_timeframe": dominant_timeframe,
        "top_timeframe_share_percent": round(top_timeframe_share, 10),
        "diversification_improved_by_sample_expansion": bool(diversification_improved),
        "sensitivity_gate_count": len(gates),
        "sensitivity_gate_fail_count": gate_fail_count,
        "candidate_sample_expansion_sensitivity_passed": ready,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_diversification_repair_required": ready and not diversification_improved,
        "next_candidate_quality_review_allowed": ready and diversification_improved,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "candidate_sample_expansion_sensitivity_report.json", report)

    if progress:
        for key in [
            "candidate_sample_expansion_sensitivity_status",
            "candidate_sample_expansion_sensitivity_decision",
            "version",
            "baseline_decision",
            "selected_threshold_used",
            "threshold_changed",
            "score_weights_changed",
            "expansion_source_file_count",
            "expansion_source_file_used_count",
            "expanded_record_count",
            "expanded_record_target",
            "expanded_candidate_count",
            "expanded_candidate_share_percent",
            "candidate_score_avg",
            "candidate_score_std",
            "expanded_candidate_state_count",
            "expanded_candidate_symbol_count",
            "expanded_candidate_timeframe_count",
            "dominant_state",
            "top_state_share_percent",
            "dominant_symbol",
            "top_symbol_share_percent",
            "dominant_timeframe",
            "top_timeframe_share_percent",
            "diversification_improved_by_sample_expansion",
            "sensitivity_gate_fail_count",
            "candidate_sample_expansion_sensitivity_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_diversification_repair_required",
            "next_candidate_quality_review_allowed",
            "next_paperbroker_shadow_review_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_candidate_sample_expansion_diversification_sensitivity(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_candidate_sample_expansion_diversification_sensitivity(
        memory_dir=DEFAULT_MEMORY_DIR,
        baseline_dir=DEFAULT_BASELINE_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--memory-dir", default=str(DEFAULT_MEMORY_DIR))
    parser.add_argument("--baseline-dir", default=str(DEFAULT_BASELINE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--target-expanded-record-count", type=int, default=int(DEFAULT_CONFIG["target_expanded_record_count"]))
    parser.add_argument("--minimum-expanded-record-count", type=int, default=int(DEFAULT_CONFIG["minimum_expanded_record_count"]))
    parser.add_argument("--minimum-expanded-candidate-count", type=int, default=int(DEFAULT_CONFIG["minimum_expanded_candidate_count"]))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    config = {
        "target_expanded_record_count": args.target_expanded_record_count,
        "minimum_expanded_record_count": args.minimum_expanded_record_count,
        "minimum_expanded_candidate_count": args.minimum_expanded_candidate_count,
    }

    run_candidate_sample_expansion_diversification_sensitivity(
        memory_dir=Path(args.memory_dir),
        baseline_dir=Path(args.baseline_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        config=config,
    )


if __name__ == "__main__":
    main()
