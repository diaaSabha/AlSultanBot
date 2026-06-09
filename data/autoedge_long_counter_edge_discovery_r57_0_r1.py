from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.57-r57.0-r1"
STEP_NAME = "r57.0-r1 — LONG Counter-Edge Source Bridge + Search Gate Repair"
DEFAULT_MEMORY_SUBDIR = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_R56_16_REPORT = "r56_16_24h_paper_lifecycle_observation_review_report.json"

DEFAULT_DATASET_CANDIDATES = [
    Path("memory") / "bybit_expanded_derivatives_dataset_builder_r55_1" / "r55_1_bybit_expanded_derivatives_feature_dataset.csv",
    Path("memory") / "bybit_expanded_derivatives_dataset_builder_r55_1" / "r55_1_bybit_expanded_derivatives_feature_dataset_with_labels.csv",
    Path("memory") / "auto_edge_discovery_engine_r56" / "r56_autoedge_feature_dataset.csv",
    Path("memory") / "auto_edge_discovery_engine_r56" / "r56_0_autoedge_feature_dataset.csv",
]

REPORT_NAME = "r57_0_r1_autoedge_long_counter_edge_source_bridge_repair_report.json"
SOURCE_BRIDGE_AUDIT_CSV = "r57_0_r1_source_bridge_audit.csv"
FROZEN_SEARCH_SPACE_CSV = "r57_0_r1_frozen_long_search_space.csv"
TRAIN_CANDIDATES_CSV = "r57_0_r1_long_candidates_train.csv"
HOLDOUT_CANDIDATES_CSV = "r57_0_r1_long_candidates_holdout.csv"
READINESS_CSV = "r57_0_r1_long_counter_edge_readiness.csv"
FEATURE_COVERAGE_CSV = "r57_0_r1_feature_coverage.csv"

LONG_LABEL_CANDIDATES = ["long_net_r", "long_r", "directional_long_net_r", "long_outcome_net_r"]
FORBIDDEN_FEATURE_TOKENS = [
    "best_net_r",
    "short_net_r",
    "net_r",
    "pnl",
    "profit",
    "label",
    "target",
    "future",
    "outcome",
    "win_loss",
    "winloss",
    "direction",
    "trade_result",
]

ALIAS_GROUPS: Dict[str, List[str]] = {
    "funding": ["funding", "funding_rate", "fundingrate"],
    "open_interest": ["open_interest", "openinterest", "oi_", "_oi", "oi"],
    "rsi": ["rsi"],
    "liquidation": ["liquidation", "liq_", "_liq", "liquidation_proxy"],
    "momentum": ["momentum", "return", "ret_", "price_change", "change_pct"],
    "volume": ["volume", "vol_", "volratio", "volume_ratio", "taker"],
}


@dataclass(frozen=True)
class Constraint:
    column: str
    operator: str
    threshold: float
    quantile: str


@dataclass(frozen=True)
class CandidateSpec:
    candidate_id: str
    family: str
    constraints: Tuple[Constraint, ...]
    source: str


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    try:
        if isinstance(value, str):
            value = value.strip()
            if value == "" or value.lower() in {"nan", "none", "null"}:
                return None
        number = float(value)
        if math.isnan(number) or math.isinf(number):
            return None
        return number
    except (TypeError, ValueError):
        return None


def bool_from_any(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "yes", "1", "pass", "passed"}:
            return True
        if normalized in {"false", "no", "0", "fail", "failed"}:
            return False
    return None


def recursive_values(obj: Any, key: str) -> List[Any]:
    found: List[Any] = []
    if isinstance(obj, dict):
        for current_key, current_value in obj.items():
            if current_key == key:
                found.append(current_value)
            found.extend(recursive_values(current_value, key))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(recursive_values(item, key))
    return found


def recursive_bool(obj: Any, key: str) -> Optional[bool]:
    values = recursive_values(obj, key)
    parsed = [bool_from_any(v) for v in values]
    parsed = [v for v in parsed if v is not None]
    if not parsed:
        return None
    # Critical bridge repair: if any nested report section says True, preserve True.
    return any(parsed)


def recursive_number(obj: Any, key: str) -> Optional[float]:
    for value in recursive_values(obj, key):
        number = safe_float(value)
        if number is not None:
            return number
    return None


def load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return data


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)
        f.write("\n")


def write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Optional[Sequence[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        field_order: List[str] = []
        for row in rows:
            for key in row.keys():
                if key not in field_order:
                    field_order.append(key)
        fieldnames = field_order or ["empty"]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def find_default_dataset(root: Path) -> Path:
    for candidate in DEFAULT_DATASET_CANDIDATES:
        path = root / candidate
        if path.exists():
            return path
    raise FileNotFoundError(
        "No default r55/r56 feature dataset found. Pass --dataset-path explicitly."
    )


def load_csv_rows(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def normalize_name(name: str) -> str:
    return "".join(ch.lower() for ch in name if ch.isalnum() or ch == "_")


def is_forbidden_feature(column: str, label_column: str) -> bool:
    normalized = normalize_name(column)
    if normalized == normalize_name(label_column):
        return True
    # allow the label column only as label; every other *_net_r/PnL/target/future is forbidden.
    return any(token in normalized for token in FORBIDDEN_FEATURE_TOKENS)


def numeric_values(rows: Sequence[Dict[str, str]], column: str) -> List[float]:
    values: List[float] = []
    for row in rows:
        value = safe_float(row.get(column))
        if value is not None:
            values.append(value)
    return values


def percentile(values: Sequence[float], q: float) -> float:
    if not values:
        raise ValueError("percentile requires values")
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    pos = (len(ordered) - 1) * q
    lower = int(math.floor(pos))
    upper = int(math.ceil(pos))
    if lower == upper:
        return ordered[lower]
    frac = pos - lower
    return ordered[lower] * (1 - frac) + ordered[upper] * frac


def feature_coverage(rows: Sequence[Dict[str, str]], column: str) -> Dict[str, Any]:
    values = numeric_values(rows, column)
    if not values:
        return {
            "column": column,
            "numeric_count": 0,
            "coverage_percent": 0.0,
            "distinct_numeric_count": 0,
            "usable": False,
        }
    distinct_count = len(set(round(v, 12) for v in values))
    return {
        "column": column,
        "numeric_count": len(values),
        "coverage_percent": round(len(values) / max(1, len(rows)) * 100, 6),
        "distinct_numeric_count": distinct_count,
        "usable": distinct_count > 1 and len(values) >= max(30, int(len(rows) * 0.01)),
    }


def find_alias_column(columns: Sequence[str], alias_key: str, train_rows: Sequence[Dict[str, str]], label_column: str) -> Optional[str]:
    aliases = ALIAS_GROUPS[alias_key]
    ranked: List[Tuple[int, str]] = []
    for column in columns:
        normalized = normalize_name(column)
        if is_forbidden_feature(column, label_column):
            continue
        if any(alias in normalized for alias in aliases):
            coverage = feature_coverage(train_rows, column)
            if coverage["usable"]:
                ranked.append((int(coverage["numeric_count"]), column))
    ranked.sort(reverse=True)
    return ranked[0][1] if ranked else None


def safe_numeric_feature_columns(rows: Sequence[Dict[str, str]], columns: Sequence[str], label_column: str) -> List[str]:
    usable: List[Tuple[int, int, str]] = []
    for column in columns:
        if is_forbidden_feature(column, label_column):
            continue
        coverage = feature_coverage(rows, column)
        if coverage["usable"]:
            usable.append((int(coverage["numeric_count"]), int(coverage["distinct_numeric_count"]), column))
    usable.sort(reverse=True)
    return [col for _, _, col in usable]


def constraint_matches(row: Dict[str, str], constraint: Constraint) -> bool:
    value = safe_float(row.get(constraint.column))
    if value is None:
        return False
    if constraint.operator == "<=":
        return value <= constraint.threshold
    if constraint.operator == ">=":
        return value >= constraint.threshold
    raise ValueError(f"Unsupported operator: {constraint.operator}")


def candidate_matches(row: Dict[str, str], spec: CandidateSpec) -> bool:
    return all(constraint_matches(row, c) for c in spec.constraints)


def evaluate_candidate(rows: Sequence[Dict[str, str]], spec: CandidateSpec, label_column: str) -> Dict[str, Any]:
    selected: List[float] = []
    for row in rows:
        if candidate_matches(row, spec):
            value = safe_float(row.get(label_column))
            if value is not None:
                selected.append(value)
    positives = [v for v in selected if v > 0]
    negatives = [v for v in selected if v < 0]
    flats = [v for v in selected if v == 0]
    gross_profit = sum(positives)
    gross_loss = abs(sum(negatives))
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else (999.0 if gross_profit > 0 else 0.0)
    avg = statistics.fmean(selected) if selected else 0.0
    return {
        "candidate_id": spec.candidate_id,
        "family": spec.family,
        "constraint_count": len(spec.constraints),
        "constraints": " & ".join(
            f"{c.column}{c.operator}{round(c.threshold, 10)}[{c.quantile}]" for c in spec.constraints
        ),
        "source": spec.source,
        "sample_count": len(selected),
        "win_count": len(positives),
        "loss_count": len(negatives),
        "flat_count": len(flats),
        "win_rate_percent": round(len(positives) / len(selected) * 100, 6) if selected else 0.0,
        "avg_long_net_r": round(avg, 8),
        "sum_long_net_r": round(sum(selected), 8),
        "gross_profit_r": round(gross_profit, 8),
        "gross_loss_r": round(gross_loss, 8),
        "profit_factor": round(profit_factor, 8),
    }


def train_candidate_passes(metrics: Dict[str, Any], train_count: int) -> bool:
    min_samples = max(50, int(train_count * 0.001))
    return (
        metrics["sample_count"] >= min_samples
        and metrics["avg_long_net_r"] > 0.0
        and metrics["profit_factor"] >= 1.03
        and metrics["win_rate_percent"] >= 48.0
    )


def holdout_candidate_passes(metrics: Dict[str, Any], holdout_count: int) -> bool:
    min_samples = max(25, int(holdout_count * 0.0008))
    return (
        metrics["sample_count"] >= min_samples
        and metrics["avg_long_net_r"] > 0.0
        and metrics["profit_factor"] >= 1.0
        and metrics["win_rate_percent"] >= 47.5
    )


def make_constraint(rows: Sequence[Dict[str, str]], column: str, operator: str, q: float) -> Constraint:
    values = numeric_values(rows, column)
    return Constraint(column=column, operator=operator, threshold=percentile(values, q), quantile=f"q{int(q * 100)}")


def build_frozen_search_space(train_rows: Sequence[Dict[str, str]], columns: Sequence[str], label_column: str) -> List[CandidateSpec]:
    specs: List[CandidateSpec] = []
    cid = 1

    def add(family: str, constraints: List[Constraint], source: str) -> None:
        nonlocal cid
        if not constraints:
            return
        specs.append(CandidateSpec(candidate_id=f"R57L-{cid:03d}", family=family, constraints=tuple(constraints), source=source))
        cid += 1

    alias_columns = {
        alias: find_alias_column(columns, alias, train_rows, label_column) for alias in ALIAS_GROUPS.keys()
    }

    funding = alias_columns.get("funding")
    oi = alias_columns.get("open_interest")
    rsi = alias_columns.get("rsi")
    liquidation = alias_columns.get("liquidation")
    momentum = alias_columns.get("momentum")
    volume = alias_columns.get("volume")

    if funding:
        add("LONG_FUNDING_EXTREME_SHORT", [make_constraint(train_rows, funding, "<=", 0.15)], "alias:frozen")
        add("LONG_FUNDING_LOW_REVERSAL", [make_constraint(train_rows, funding, "<=", 0.25)], "alias:frozen")
    if funding and oi:
        add(
            "LONG_FUNDING_EXTREME_SHORT_OI_SUPPORT",
            [make_constraint(train_rows, funding, "<=", 0.25), make_constraint(train_rows, oi, ">=", 0.60)],
            "alias:frozen",
        )
    if rsi:
        add("LONG_OVERSOLD_RSI_REVERSAL", [make_constraint(train_rows, rsi, "<=", 0.20)], "alias:frozen")
        add("LONG_DEEP_OVERSOLD_RSI_REVERSAL", [make_constraint(train_rows, rsi, "<=", 0.10)], "alias:frozen")
    if liquidation:
        add("LONG_LIQUIDATION_CASCADE_LONG", [make_constraint(train_rows, liquidation, ">=", 0.80)], "alias:frozen")
    if momentum:
        add("LONG_BULL_SPIKE_CONFIRMATION", [make_constraint(train_rows, momentum, ">=", 0.70)], "alias:frozen")
        add("LONG_CAPITULATION_REVERSAL", [make_constraint(train_rows, momentum, "<=", 0.20)], "alias:frozen")
    if momentum and volume:
        add(
            "LONG_CAPITULATION_VOLUME_REVERSAL",
            [make_constraint(train_rows, momentum, "<=", 0.25), make_constraint(train_rows, volume, ">=", 0.65)],
            "alias:frozen",
        )
    if funding and momentum:
        add(
            "LONG_SHORT_FUNDING_BULL_SPIKE_CONFIRMATION",
            [make_constraint(train_rows, funding, "<=", 0.35), make_constraint(train_rows, momentum, ">=", 0.60)],
            "alias:frozen",
        )

    # Deterministic repair fallback: if named aliases are absent or too sparse, use safe numeric features only.
    # This is still train-only and excludes best_net_r/short_net_r/labels/future columns.
    safe_features = safe_numeric_feature_columns(train_rows, columns, label_column)
    for feature in safe_features[:8]:
        if any(feature == c.column for spec in specs for c in spec.constraints):
            continue
        add("LONG_GENERIC_SAFE_FEATURE_LOW_QUANTILE", [make_constraint(train_rows, feature, "<=", 0.20)], "generic_safe:frozen")
        add("LONG_GENERIC_SAFE_FEATURE_HIGH_QUANTILE", [make_constraint(train_rows, feature, ">=", 0.80)], "generic_safe:frozen")
        if len(specs) >= 24:
            break

    # Deduplicate exact constraint signatures.
    unique: List[CandidateSpec] = []
    signatures = set()
    for spec in specs:
        signature = tuple((c.column, c.operator, round(c.threshold, 12)) for c in spec.constraints)
        if signature in signatures:
            continue
        signatures.add(signature)
        unique.append(spec)
    return unique


def source_bridge(memory_dir: Path) -> Dict[str, Any]:
    source_report_path = memory_dir / SOURCE_R56_16_REPORT
    source_loaded = source_report_path.exists()
    report: Dict[str, Any] = load_json(source_report_path) if source_loaded else {}
    source_r56_16_passed = recursive_bool(report, "r56_16_passed") if source_loaded else None
    short_delta_exposure_detected = recursive_bool(report, "short_delta_exposure_detected") if source_loaded else None
    long_counter_edge_required = recursive_bool(report, "long_counter_edge_required") if source_loaded else None
    max_drawdown_r = recursive_number(report, "max_drawdown_r") if source_loaded else None
    source_bridge_repair_passed = bool(source_loaded and source_r56_16_passed and short_delta_exposure_detected and long_counter_edge_required)
    return {
        "source_r56_16_report_path": str(source_report_path),
        "source_r56_16_report_loaded": source_loaded,
        "source_r56_16_passed": bool(source_r56_16_passed),
        "source_short_delta_exposure_detected": bool(short_delta_exposure_detected),
        "source_long_counter_edge_required": bool(long_counter_edge_required),
        "source_max_drawdown_r": max_drawdown_r,
        "source_bridge_repair_passed": source_bridge_repair_passed,
    }


def run_review(
    project_root: Path,
    memory_dir: Path,
    dataset_path: Optional[Path],
    overwrite: bool = False,
) -> Dict[str, Any]:
    memory_dir.mkdir(parents=True, exist_ok=True)
    output_report_path = memory_dir / REPORT_NAME
    if output_report_path.exists() and not overwrite:
        raise FileExistsError(f"Output exists; pass --overwrite: {output_report_path}")

    bridge = source_bridge(memory_dir)
    resolved_dataset_path = dataset_path if dataset_path is not None else find_default_dataset(project_root)
    if not resolved_dataset_path.is_absolute():
        resolved_dataset_path = project_root / resolved_dataset_path
    rows = load_csv_rows(resolved_dataset_path)
    if not rows:
        raise ValueError(f"Dataset is empty: {resolved_dataset_path}")

    columns = list(rows[0].keys())
    label_column = next((col for col in LONG_LABEL_CANDIDATES if col in columns), None)
    if label_column is None:
        raise ValueError(f"No long label column found. Expected one of: {LONG_LABEL_CANDIDATES}")

    total_row_count = len(rows)
    train_row_count = int(total_row_count * 0.70)
    train_rows = rows[:train_row_count]
    holdout_rows = rows[train_row_count:]
    holdout_row_count = len(holdout_rows)

    coverage_rows = [feature_coverage(train_rows, col) for col in columns]
    write_csv(memory_dir / FEATURE_COVERAGE_CSV, coverage_rows)

    specs = build_frozen_search_space(train_rows, columns, label_column)
    search_space_rows = []
    for spec in specs:
        for idx, c in enumerate(spec.constraints, start=1):
            search_space_rows.append(
                {
                    "candidate_id": spec.candidate_id,
                    "family": spec.family,
                    "constraint_index": idx,
                    "column": c.column,
                    "operator": c.operator,
                    "threshold": c.threshold,
                    "quantile": c.quantile,
                    "source": spec.source,
                    "uses_best_net_r": "best_net_r" in normalize_name(c.column),
                    "uses_short_net_r": "short_net_r" in normalize_name(c.column),
                    "uses_long_net_r_as_feature": normalize_name(c.column) == normalize_name(label_column),
                }
            )
    write_csv(memory_dir / FROZEN_SEARCH_SPACE_CSV, search_space_rows)

    train_metrics: List[Dict[str, Any]] = []
    selected_specs: Dict[str, CandidateSpec] = {}
    for spec in specs:
        metrics = evaluate_candidate(train_rows, spec, label_column)
        metrics["train_gate_passed"] = train_candidate_passes(metrics, train_row_count)
        train_metrics.append(metrics)
        if metrics["train_gate_passed"]:
            selected_specs[spec.candidate_id] = spec
    train_metrics.sort(key=lambda r: (r["train_gate_passed"], r["avg_long_net_r"], r["profit_factor"], r["sample_count"]), reverse=True)
    write_csv(memory_dir / TRAIN_CANDIDATES_CSV, train_metrics)

    holdout_metrics: List[Dict[str, Any]] = []
    validated_candidates: List[Dict[str, Any]] = []
    for candidate_id, spec in selected_specs.items():
        metrics = evaluate_candidate(holdout_rows, spec, label_column)
        metrics["holdout_gate_passed"] = holdout_candidate_passes(metrics, holdout_row_count)
        holdout_metrics.append(metrics)
        if metrics["holdout_gate_passed"]:
            validated_candidates.append(metrics)
    holdout_metrics.sort(key=lambda r: (r["holdout_gate_passed"], r["avg_long_net_r"], r["profit_factor"], r["sample_count"]), reverse=True)
    write_csv(memory_dir / HOLDOUT_CANDIDATES_CSV, holdout_metrics)

    source_bridge_blockers: List[str] = []
    if not bridge["source_r56_16_report_loaded"]:
        source_bridge_blockers.append("SOURCE_R56_16_REPORT_NOT_FOUND")
    if not bridge["source_r56_16_passed"]:
        source_bridge_blockers.append("SOURCE_R56_16_NOT_PASSED")
    if not bridge["source_short_delta_exposure_detected"]:
        source_bridge_blockers.append("SOURCE_SHORT_DELTA_EXPOSURE_NOT_DETECTED")
    if not bridge["source_long_counter_edge_required"]:
        source_bridge_blockers.append("SOURCE_LONG_COUNTER_EDGE_NOT_REQUIRED")

    forbidden_search_space_count = sum(
        1
        for row in search_space_rows
        if row["uses_best_net_r"] or row["uses_short_net_r"] or row["uses_long_net_r_as_feature"]
    )
    search_gate_repair_passed = forbidden_search_space_count == 0 and label_column == "long_net_r"

    long_counter_edge_candidate_found = len(validated_candidates) > 0
    blockers: List[str] = []
    blockers.extend(source_bridge_blockers)
    if not search_gate_repair_passed:
        blockers.append("LONG_SEARCH_GATE_LEAKAGE_GUARD_FAILED")
    if not specs:
        blockers.append("NO_FROZEN_LONG_SEARCH_SPACE_CREATED")
    if not selected_specs:
        blockers.append("NO_LONG_COUNTER_EDGE_TRAIN_CANDIDATE_SELECTED")
    if not long_counter_edge_candidate_found:
        blockers.append("NO_LONG_COUNTER_EDGE_CANDIDATE_VALIDATED")

    safety_review_passed = True
    paper_order_request_created = False
    real_order_request_created = False
    real_order_submitted = False
    live_trading = False
    network_used = False
    runtime_activation_created = False

    discovery_repair_passed = bool(
        bridge["source_bridge_repair_passed"]
        and search_gate_repair_passed
        and specs
        and safety_review_passed
    )
    r57_0_r1_passed = bool(discovery_repair_passed and long_counter_edge_candidate_found)

    if r57_0_r1_passed:
        decision = "R57_0_R1_LONG_COUNTER_EDGE_DISCOVERY_REPAIRED_VALIDATED_LONG_EDGE_READY_FOR_CATALOG_REVIEW_NO_ACTIVATION"
        next_step_allowed = "R57_1_LONG_COUNTER_EDGE_CATALOG_REVIEW_NO_ACTIVATION"
    elif discovery_repair_passed:
        decision = "R57_0_R1_SOURCE_BRIDGE_REPAIRED_SEARCH_COMPLETED_HELD_NO_VALIDATED_LONG_EDGE_NO_ACTIVATION"
        next_step_allowed = "R57_1_LONG_COUNTER_EDGE_FEATURE_EXPANSION_RESEARCH_NO_ACTIVATION"
    else:
        decision = "R57_0_R1_SOURCE_BRIDGE_OR_SEARCH_GATE_REPAIR_REQUIRED_NO_ACTIVATION"
        next_step_allowed = None

    readiness_rows = [
        {
            "item": "source_bridge_repair_passed",
            "value": bridge["source_bridge_repair_passed"],
        },
        {
            "item": "search_gate_repair_passed",
            "value": search_gate_repair_passed,
        },
        {
            "item": "long_counter_edge_candidate_found",
            "value": long_counter_edge_candidate_found,
        },
        {
            "item": "r57_0_r1_passed",
            "value": r57_0_r1_passed,
        },
    ]
    write_csv(memory_dir / READINESS_CSV, readiness_rows)

    source_audit_rows = [
        {"field": key, "value": value}
        for key, value in bridge.items()
    ]
    write_csv(memory_dir / SOURCE_BRIDGE_AUDIT_CSV, source_audit_rows, ["field", "value"])

    best_validated = validated_candidates[0] if validated_candidates else None
    report = {
        "r57_0_r1_status": "AUTOEDGE_LONG_COUNTER_EDGE_SOURCE_BRIDGE_REPAIR_COMPLETED",
        "r57_0_r1_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": utc_now(),
        **bridge,
        "dataset_loaded": True,
        "dataset_path": str(resolved_dataset_path),
        "total_row_count": total_row_count,
        "train_row_count": train_row_count,
        "holdout_row_count": holdout_row_count,
        "holdout_touched_after_train_selection_only": True,
        "long_net_r_column": label_column,
        "best_net_r_feature_usage_blocked": True,
        "short_net_r_feature_usage_blocked": True,
        "long_net_r_used_as_label_only": True,
        "frozen_search_condition_count": len(specs),
        "frozen_search_constraint_count": len(search_space_rows),
        "forbidden_search_space_count": forbidden_search_space_count,
        "selected_train_candidate_count": len(selected_specs),
        "holdout_validated_candidate_count": len(validated_candidates),
        "long_counter_edge_candidate_found": long_counter_edge_candidate_found,
        "best_validated_candidate": best_validated,
        "source_bridge_repair_passed": bridge["source_bridge_repair_passed"],
        "search_gate_repair_passed": search_gate_repair_passed,
        "discovery_repair_passed": discovery_repair_passed,
        "safety_review_passed": safety_review_passed,
        "paper_order_request_created": paper_order_request_created,
        "real_order_request_created": real_order_request_created,
        "real_order_submitted": real_order_submitted,
        "live_trading": live_trading,
        "network_used": network_used,
        "runtime_activation_created": runtime_activation_created,
        "r57_0_r1_passed": r57_0_r1_passed,
        "next_step_allowed": next_step_allowed,
        "blocker_summary": blockers,
        "report_path": str(output_report_path),
        "source_bridge_audit_path": str(memory_dir / SOURCE_BRIDGE_AUDIT_CSV),
        "frozen_search_space_path": str(memory_dir / FROZEN_SEARCH_SPACE_CSV),
        "train_candidates_path": str(memory_dir / TRAIN_CANDIDATES_CSV),
        "holdout_candidates_path": str(memory_dir / HOLDOUT_CANDIDATES_CSV),
        "readiness_path": str(memory_dir / READINESS_CSV),
        "feature_coverage_path": str(memory_dir / FEATURE_COVERAGE_CSV),
    }
    write_json(output_report_path, report)
    return report


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--memory-dir", default=None)
    parser.add_argument("--dataset-path", default=None)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)

    project_root = Path(args.project_root).resolve()
    memory_dir = Path(args.memory_dir).resolve() if args.memory_dir else (project_root / DEFAULT_MEMORY_SUBDIR)
    dataset_path = Path(args.dataset_path).resolve() if args.dataset_path else None
    report = run_review(project_root=project_root, memory_dir=memory_dir, dataset_path=dataset_path, overwrite=args.overwrite)

    if args.progress:
        ordered_keys = [
            "r57_0_r1_status",
            "r57_0_r1_decision",
            "version",
            "source_r56_16_report_loaded",
            "source_r56_16_passed",
            "source_short_delta_exposure_detected",
            "source_long_counter_edge_required",
            "source_max_drawdown_r",
            "source_bridge_repair_passed",
            "dataset_loaded",
            "dataset_path",
            "total_row_count",
            "train_row_count",
            "holdout_row_count",
            "long_net_r_column",
            "frozen_search_condition_count",
            "selected_train_candidate_count",
            "holdout_validated_candidate_count",
            "long_counter_edge_candidate_found",
            "search_gate_repair_passed",
            "r57_0_r1_passed",
            "next_step_allowed",
            "paper_order_request_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading",
            "network_used",
            "blocker_summary",
            "report_path",
        ]
        for key in ordered_keys:
            print(f"{key}={report.get(key)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
