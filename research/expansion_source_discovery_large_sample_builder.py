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


VERSION = "0.45.6.44-r13.16-r2"
STEP_NAME = "Expansion Source Discovery & Record File Targeting Repair / Large Sample Builder"

DEFAULT_MEMORY_DIR = Path("memory")
DEFAULT_OUTPUT_DIR = Path("memory/expansion_source_discovery_large_sample_builder")

STATUS_COMPLETED = "EXPANSION_SOURCE_DISCOVERY_LARGE_SAMPLE_BUILDER_COMPLETED"
DECISION_READY = "EXPANSION_SOURCE_DISCOVERY_LARGE_SAMPLE_READY_FOR_DIVERSIFICATION_SENSITIVITY_RERUN"
DECISION_HELD = "EXPANSION_SOURCE_DISCOVERY_LARGE_SAMPLE_HELD_FOR_RECORD_SOURCE_REPAIR"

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

SCORE_COLUMNS = [
    "calibrated_entry_score",
    "expanded_calibrated_score",
    "final_score",
    "entry_stack_score",
    "composite_score",
    "score",
]

STATE_COLUMNS = [
    "market_state",
    "rebuilt_market_state",
    "recovered_market_state",
    "state_label",
    "market_regime",
    "regime",
    "regime_label",
]

BAD_PATH_TOKENS = [
    "portfolio",
    "summary",
    "manifest",
    "distribution",
    "gate",
    "gates",
    "report",
    "checkpoint",
    "audit",
    "frozen",
    "replay_instructions",
    "status_marker",
]

GOOD_PATH_TOKENS = [
    "records",
    "record",
    "telemetry",
    "lifecycle",
    "candidate",
    "source_patch",
    "runtime_component",
    "calibrated_full",
    "market_state",
    "opportunity",
    "strategy_candidate",
    "feature",
    "dataset",
]

DEFAULT_CONFIG = {
    "target_large_sample_record_count": 50000,
    "minimum_large_sample_record_count": 20000,
    "minimum_source_file_count": 1,
    "maximum_scan_csv_files": 500,
    "maximum_rows_per_source_file": 250000,
    "minimum_usable_rows_per_file": 100,
    "minimum_candidate_count_after_threshold": 300,
    "selected_threshold": 0.70,
    "selected_component_gain": 1.75,
    "selected_signal_weight": 0.75,
    "selected_baseline_weight": 0.25,
    "selected_noisy_weight": 0.0,
}


@dataclass(frozen=True)
class CsvSourceDiscoveryRecord:
    source_file: str
    total_row_count: int
    sampled_row_count: int
    usable_row_count: int
    selected_row_count: int
    column_count: int
    score_column_count: int
    component_column_count: int
    state_column_count: int
    symbol_column_present: bool
    timeframe_column_present: bool
    excluded: bool
    exclusion_reason: str
    source_quality_score: float


@dataclass(frozen=True)
class LargeSampleRecord:
    sample_id: str
    source_file: str
    source_row_number: int
    symbol: str
    timeframe: str
    market_state: str
    large_sample_score: float
    selected_threshold: float
    threshold_passed: bool
    sample_candidate: bool
    score_source: str
    state_source: str
    momentum_score: float
    trend_score: float
    breakout_score: float
    volatility_score: float
    liquidity_score: float
    regime_score: float
    rr_quality_score: float
    noise_penalty_score: float


@dataclass(frozen=True)
class LargeSampleDistributionRecord:
    dimension_name: str
    dimension_value: str
    sample_record_count: int
    sample_candidate_count: int
    sample_candidate_share_percent: float
    avg_candidate_score: float


@dataclass(frozen=True)
class LargeSampleBuilderGate:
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


def _component(row: Dict[str, Any], name: str, default: float = 0.5) -> float:
    return max(0.0, min(1.0, _safe_float(row.get(name), default)))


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


def _read_rows(path: Path, limit: int) -> Tuple[List[Dict[str, Any]], int]:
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


def _column_count(rows: List[Dict[str, Any]], names: List[str]) -> int:
    if not rows:
        return 0
    columns = set(rows[0].keys())
    return sum(1 for name in names if name in columns)


def _path_has_bad_token(path: Path) -> Optional[str]:
    lower = str(path).lower()
    for token in BAD_PATH_TOKENS:
        if token in lower:
            return token
    return None


def _path_good_score(path: Path) -> int:
    lower = str(path).lower()
    return sum(1 for token in GOOD_PATH_TOKENS if token in lower)


def _usable_row(row: Dict[str, Any]) -> bool:
    has_score = any(col in row for col in SCORE_COLUMNS)
    has_components = sum(1 for col in COMPONENT_COLUMNS if col in row) >= 4
    has_symbol_tf = ("symbol" in row and "timeframe" in row)
    return (has_score or has_components) and has_symbol_tf


def discover_record_sources(memory_dir: Path, config: Dict[str, float]) -> List[CsvSourceDiscoveryRecord]:
    files = [p for p in memory_dir.rglob("*.csv") if p.is_file()]
    files.sort(key=lambda p: (-_path_good_score(p), len(str(p)), str(p).lower()))
    files = files[: int(config["maximum_scan_csv_files"])]

    manifest: List[CsvSourceDiscoveryRecord] = []
    for path in files:
        rows, total = _read_rows(path, min(5000, int(config["maximum_rows_per_source_file"])))
        if not rows:
            continue
        columns = set(rows[0].keys())
        score_count = _column_count(rows, SCORE_COLUMNS)
        component_count = _column_count(rows, COMPONENT_COLUMNS)
        state_count = _column_count(rows, STATE_COLUMNS)
        symbol_present = "symbol" in columns
        timeframe_present = "timeframe" in columns
        usable_count = sum(1 for row in rows if _usable_row(row))
        bad = _path_has_bad_token(path)

        excluded = False
        reason = "SELECTED_RECORD_LEVEL_SOURCE"
        if bad:
            excluded = True
            reason = f"EXCLUDED_BAD_PATH_TOKEN:{bad}"
        elif usable_count < int(config["minimum_usable_rows_per_file"]):
            excluded = True
            reason = "EXCLUDED_INSUFFICIENT_USABLE_ROWS"
        elif not symbol_present or not timeframe_present:
            excluded = True
            reason = "EXCLUDED_MISSING_SYMBOL_TIMEFRAME"
        elif score_count == 0 and component_count < 4:
            excluded = True
            reason = "EXCLUDED_NO_SCORE_OR_COMPONENTS"

        quality = 0.0
        quality += min(50.0, usable_count / max(int(config["minimum_usable_rows_per_file"]), 1) * 10.0)
        quality += component_count * 3.0
        quality += score_count * 6.0
        quality += state_count * 2.0
        quality += _path_good_score(path) * 4.0
        if excluded:
            quality = 0.0

        manifest.append(CsvSourceDiscoveryRecord(
            source_file=str(path),
            total_row_count=total,
            sampled_row_count=len(rows),
            usable_row_count=usable_count,
            selected_row_count=0,
            column_count=len(columns),
            score_column_count=score_count,
            component_column_count=component_count,
            state_column_count=state_count,
            symbol_column_present=symbol_present,
            timeframe_column_present=timeframe_present,
            excluded=excluded,
            exclusion_reason=reason,
            source_quality_score=round(quality, 10),
        ))

    manifest.sort(key=lambda item: (-item.source_quality_score, -item.usable_row_count, item.source_file))
    return manifest


def derive_market_state(row: Dict[str, Any]) -> Tuple[str, str]:
    for col in STATE_COLUMNS:
        if col in row and not _is_unknown_state(row.get(col)):
            return _safe_str(row.get(col)), f"SOURCE_STATE:{col}"

    momentum = _component(row, "momentum_score")
    trend = _component(row, "trend_score")
    breakout = _component(row, "breakout_score")
    volatility = _component(row, "volatility_score")
    liquidity = _component(row, "liquidity_score")
    regime = _component(row, "regime_score")
    orderflow = _component(row, "orderflow_proxy_score")
    rr_quality = _component(row, "rr_quality_score")
    noise = _component(row, "noise_penalty_score", 0.25)

    scores = {
        "BREAKOUT_EXPANSION": 0.30 * breakout + 0.25 * trend + 0.15 * momentum + 0.15 * volatility + 0.10 * liquidity + 0.05 * orderflow,
        "TRENDING_UP_ROTATION": 0.35 * trend + 0.20 * momentum + 0.15 * regime + 0.15 * liquidity + 0.10 * rr_quality - 0.05 * noise,
        "RANGE_MEAN_REVERSION": 0.30 * (1.0 - abs(trend - 0.5) * 2.0) + 0.20 * liquidity + 0.20 * rr_quality + 0.15 * (1.0 - volatility) + 0.15 * (1.0 - breakout),
        "RISK_OFF_SELL_PRESSURE": 0.35 * noise + 0.25 * volatility + 0.20 * (1.0 - liquidity) + 0.10 * (1.0 - rr_quality) + 0.10 * (1.0 - regime),
        "LOW_EDGE_NO_TRADE": 0.25 * (1.0 - rr_quality) + 0.20 * noise + 0.20 * (1.0 - liquidity),
    }
    state, score = max(scores.items(), key=lambda item: item[1])
    return state, f"DETERMINISTIC_COMPONENT_STATE:{score:.6f}"


def derive_large_sample_score(row: Dict[str, Any], config: Dict[str, float]) -> Tuple[float, str]:
    for col in SCORE_COLUMNS:
        if col in row:
            return _safe_float(row.get(col), 0.0), f"SOURCE_SCORE:{col}"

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


def build_large_sample_records(
    manifest: List[CsvSourceDiscoveryRecord],
    config: Dict[str, float],
) -> Tuple[List[LargeSampleRecord], List[CsvSourceDiscoveryRecord]]:
    selected_sources = [m for m in manifest if not m.excluded and m.usable_row_count >= int(config["minimum_usable_rows_per_file"])]
    selected_sources.sort(key=lambda item: (-item.source_quality_score, -item.usable_row_count, item.source_file))
    target = int(config["target_large_sample_record_count"])

    records: List[LargeSampleRecord] = []
    updated_manifest: List[CsvSourceDiscoveryRecord] = []
    selected_counts: Dict[str, int] = {}

    # Use path+row as identity, not lifecycle_id, to avoid accidental over-dedupe.
    seen: set[str] = set()

    for source in selected_sources:
        if len(records) >= target:
            break
        path = Path(source.source_file)
        rows, _total = _read_rows(path, int(config["maximum_rows_per_source_file"]))
        used = 0
        for row_number, row in enumerate(rows):
            if len(records) >= target:
                break
            if not _usable_row(row):
                continue
            key = f"{path.as_posix()}::{row_number}"
            if key in seen:
                continue
            seen.add(key)
            state, state_source = derive_market_state(row)
            score, score_source = derive_large_sample_score(row, config)
            threshold = config["selected_threshold"]
            passed = score >= threshold
            records.append(LargeSampleRecord(
                sample_id=f"LS-{len(records) + 1:07d}",
                source_file=str(path),
                source_row_number=row_number,
                symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
                timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
                market_state=state,
                large_sample_score=round(score, 10),
                selected_threshold=round(threshold, 10),
                threshold_passed=passed,
                sample_candidate=passed,
                score_source=score_source,
                state_source=state_source,
                momentum_score=_component(row, "momentum_score"),
                trend_score=_component(row, "trend_score"),
                breakout_score=_component(row, "breakout_score"),
                volatility_score=_component(row, "volatility_score"),
                liquidity_score=_component(row, "liquidity_score"),
                regime_score=_component(row, "regime_score"),
                rr_quality_score=_component(row, "rr_quality_score"),
                noise_penalty_score=_component(row, "noise_penalty_score", 0.25),
            ))
            used += 1
        selected_counts[source.source_file] = used

    for item in manifest:
        selected = selected_counts.get(item.source_file, 0)
        updated_manifest.append(CsvSourceDiscoveryRecord(
            source_file=item.source_file,
            total_row_count=item.total_row_count,
            sampled_row_count=item.sampled_row_count,
            usable_row_count=item.usable_row_count,
            selected_row_count=selected,
            column_count=item.column_count,
            score_column_count=item.score_column_count,
            component_column_count=item.component_column_count,
            state_column_count=item.state_column_count,
            symbol_column_present=item.symbol_column_present,
            timeframe_column_present=item.timeframe_column_present,
            excluded=item.excluded,
            exclusion_reason=item.exclusion_reason,
            source_quality_score=item.source_quality_score,
        ))

    return records, updated_manifest


def build_distribution(records: List[LargeSampleRecord]) -> List[LargeSampleDistributionRecord]:
    candidates = [r for r in records if r.sample_candidate]
    total_candidates = max(len(candidates), 1)
    out: List[LargeSampleDistributionRecord] = []

    for dim in ["market_state", "symbol", "timeframe"]:
        grouped: Dict[str, List[LargeSampleRecord]] = {}
        for row in records:
            grouped.setdefault(getattr(row, dim), []).append(row)
        for value, rows in sorted(grouped.items(), key=lambda item: (-sum(1 for x in item[1] if x.sample_candidate), item[0])):
            candidate_rows = [row for row in rows if row.sample_candidate]
            scores = [row.large_sample_score for row in candidate_rows]
            out.append(LargeSampleDistributionRecord(
                dimension_name=dim,
                dimension_value=value,
                sample_record_count=len(rows),
                sample_candidate_count=len(candidate_rows),
                sample_candidate_share_percent=round(len(candidate_rows) / total_candidates * 100.0, 10),
                avg_candidate_score=round(mean(scores), 10) if scores else 0.0,
            ))
    return out


def _top(distribution: List[LargeSampleDistributionRecord], dim: str) -> Tuple[str, float, int]:
    rows = [r for r in distribution if r.dimension_name == dim]
    if not rows:
        return "NONE", 0.0, 0
    return rows[0].dimension_value, rows[0].sample_candidate_share_percent, len(rows)


def build_gates(
    records: List[LargeSampleRecord],
    manifest: List[CsvSourceDiscoveryRecord],
    distribution: List[LargeSampleDistributionRecord],
    config: Dict[str, float],
) -> List[LargeSampleBuilderGate]:
    candidates = [r for r in records if r.sample_candidate]
    selected_files = sum(1 for m in manifest if m.selected_row_count > 0)
    return [
        LargeSampleBuilderGate(
            "LARGE_SAMPLE_RECORD_COUNT",
            len(records) >= config["minimum_large_sample_record_count"],
            float(len(records)),
            float(config["minimum_large_sample_record_count"]),
            "Large sample must contain enough record-level rows.",
        ),
        LargeSampleBuilderGate(
            "LARGE_SAMPLE_SOURCE_FILE_COUNT",
            selected_files >= config["minimum_source_file_count"],
            float(selected_files),
            float(config["minimum_source_file_count"]),
            "At least one valid record source must be used.",
        ),
        LargeSampleBuilderGate(
            "LARGE_SAMPLE_CANDIDATE_COUNT",
            len(candidates) >= config["minimum_candidate_count_after_threshold"],
            float(len(candidates)),
            float(config["minimum_candidate_count_after_threshold"]),
            "Large sample must create enough threshold-pass candidates.",
        ),
    ]


def run_expansion_source_discovery_large_sample_builder(
    memory_dir: Path | str = DEFAULT_MEMORY_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    memory_dir = Path(memory_dir)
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

    manifest = discover_record_sources(memory_dir, cfg)
    records, manifest = build_large_sample_records(manifest, cfg)
    distribution = build_distribution(records)
    gates = build_gates(records, manifest, distribution, cfg)

    _write_csv(output_dir / "large_sample_source_discovery_manifest.csv", [asdict(m) for m in manifest])
    _write_csv(output_dir / "large_sample_records.csv", [asdict(r) for r in records])
    _write_csv(output_dir / "large_sample_candidates.csv", [asdict(r) for r in records if r.sample_candidate])
    _write_csv(output_dir / "large_sample_distribution.csv", [asdict(r) for r in distribution])
    _write_csv(output_dir / "large_sample_builder_gates.csv", [asdict(g) for g in gates])

    candidates = [r for r in records if r.sample_candidate]
    candidate_scores = [r.large_sample_score for r in candidates]
    top_state, top_state_share, state_count = _top(distribution, "market_state")
    top_symbol, top_symbol_share, symbol_count = _top(distribution, "symbol")
    top_tf, top_tf_share, tf_count = _top(distribution, "timeframe")
    selected_file_count = sum(1 for m in manifest if m.selected_row_count > 0)
    gate_fail_count = sum(1 for g in gates if not g.passed)

    blockers: List[str] = []
    if len(records) < cfg["minimum_large_sample_record_count"]:
        blockers.append("INSUFFICIENT_LARGE_SAMPLE_RECORD_COUNT")
    if selected_file_count < cfg["minimum_source_file_count"]:
        blockers.append("INSUFFICIENT_RECORD_SOURCE_FILES")
    if len(candidates) < cfg["minimum_candidate_count_after_threshold"]:
        blockers.append("INSUFFICIENT_LARGE_SAMPLE_CANDIDATE_COUNT")
    if gate_fail_count > 0:
        blockers.append("LARGE_SAMPLE_BUILDER_GATE_FAILURES_PRESENT")

    ready = not blockers

    report = {
        "expansion_source_discovery_large_sample_status": STATUS_COMPLETED,
        "expansion_source_discovery_large_sample_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "memory_dir_scanned": str(memory_dir),
        "csv_source_scanned_count": len(manifest),
        "record_source_selected_count": selected_file_count,
        "excluded_source_count": sum(1 for m in manifest if m.excluded),
        "large_sample_record_count": len(records),
        "target_large_sample_record_count": int(cfg["target_large_sample_record_count"]),
        "minimum_large_sample_record_count": int(cfg["minimum_large_sample_record_count"]),
        "large_sample_candidate_count": len(candidates),
        "large_sample_candidate_share_percent": round(len(candidates) / max(len(records), 1) * 100.0, 10),
        "candidate_score_avg": round(mean(candidate_scores), 10) if candidate_scores else 0.0,
        "candidate_score_median": round(median(candidate_scores), 10) if candidate_scores else 0.0,
        "candidate_score_std": round(pstdev(candidate_scores), 10) if len(candidate_scores) > 1 else 0.0,
        "large_sample_state_count": state_count,
        "large_sample_symbol_count": symbol_count,
        "large_sample_timeframe_count": tf_count,
        "dominant_state": top_state,
        "top_state_share_percent": round(top_state_share, 10),
        "dominant_symbol": top_symbol,
        "top_symbol_share_percent": round(top_symbol_share, 10),
        "dominant_timeframe": top_tf,
        "top_timeframe_share_percent": round(top_tf_share, 10),
        "dedupe_mode": "PATH_AND_ROW_ONLY_NO_LIFECYCLE_ID_DEDUPE",
        "portfolio_summary_sources_excluded": True,
        "report_summary_sources_excluded": True,
        "threshold_changed": False,
        "score_weights_changed": False,
        "selected_threshold_used": cfg["selected_threshold"],
        "large_sample_builder_gate_count": len(gates),
        "large_sample_builder_gate_fail_count": gate_fail_count,
        "large_sample_builder_passed": ready,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_diversification_sensitivity_rerun_required": ready,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "large_sample_builder_report.json", report)

    if progress:
        for key in [
            "expansion_source_discovery_large_sample_status",
            "expansion_source_discovery_large_sample_decision",
            "version",
            "csv_source_scanned_count",
            "record_source_selected_count",
            "excluded_source_count",
            "large_sample_record_count",
            "target_large_sample_record_count",
            "large_sample_candidate_count",
            "large_sample_candidate_share_percent",
            "candidate_score_avg",
            "candidate_score_std",
            "large_sample_state_count",
            "large_sample_symbol_count",
            "large_sample_timeframe_count",
            "dominant_state",
            "top_state_share_percent",
            "dominant_symbol",
            "top_symbol_share_percent",
            "dominant_timeframe",
            "top_timeframe_share_percent",
            "dedupe_mode",
            "portfolio_summary_sources_excluded",
            "threshold_changed",
            "score_weights_changed",
            "large_sample_builder_gate_fail_count",
            "large_sample_builder_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_diversification_sensitivity_rerun_required",
            "next_paperbroker_shadow_review_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_expansion_source_discovery_large_sample_builder(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_expansion_source_discovery_large_sample_builder(
        memory_dir=DEFAULT_MEMORY_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--memory-dir", default=str(DEFAULT_MEMORY_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--target-large-sample-record-count", type=int, default=int(DEFAULT_CONFIG["target_large_sample_record_count"]))
    parser.add_argument("--minimum-large-sample-record-count", type=int, default=int(DEFAULT_CONFIG["minimum_large_sample_record_count"]))
    parser.add_argument("--minimum-candidate-count-after-threshold", type=int, default=int(DEFAULT_CONFIG["minimum_candidate_count_after_threshold"]))
    parser.add_argument("--maximum-scan-csv-files", type=int, default=int(DEFAULT_CONFIG["maximum_scan_csv_files"]))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    config = {
        "target_large_sample_record_count": args.target_large_sample_record_count,
        "minimum_large_sample_record_count": args.minimum_large_sample_record_count,
        "minimum_candidate_count_after_threshold": args.minimum_candidate_count_after_threshold,
        "maximum_scan_csv_files": args.maximum_scan_csv_files,
    }

    run_expansion_source_discovery_large_sample_builder(
        memory_dir=Path(args.memory_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        config=config,
    )


if __name__ == "__main__":
    main()
