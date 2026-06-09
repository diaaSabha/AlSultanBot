"""AlSultanBot r56.3 Economic Logic Filter.

Search-space only. No dataset read. No Holdout.
Rejects black-box or incoherent conditions before any Train/OOS evaluation.
"""

import csv
import importlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

VERSION = "0.45.7.56-r56.3"
STEP_NAME = "Economic Logic Filter / Search-space Only / No Data Read / No Holdout"

MEMORY_R56 = Path("memory/auto_edge_discovery_engine_r56")
INPUT_R56_2 = MEMORY_R56 / "r56_2_candidate_conditions_raw.csv"
OUTPUT_R56_3 = MEMORY_R56 / "r56_3_candidate_conditions_filtered.csv"
REJECTED_R56_3 = MEMORY_R56 / "r56_3_rejected_conditions.csv"
REPORT_R56_3 = MEMORY_R56 / "r56_3_economic_logic_filter_report.json"
MANIFEST_R56_3 = MEMORY_R56 / "r56_3_artifact_manifest.json"

MAX_CONDITION_FEATURES = 3
FILTERED_CONDITION_COUNT_MIN = 50
DIRECTIONS = ("LONG", "SHORT")

APPROVED_MECHANISMS = {
    "FUNDING_RATE_REVERSION",
    "LIQUIDATION_CASCADE",
    "CROWDING_REVERSAL",
    "OI_DIVERGENCE",
    "VOLATILITY_REGIME_TRANSITION",
    "BASIS_OR_FLOW_DISLOCATION",
}

CONDITION_FIELDS = [
    "condition_id",
    "features_used",
    "bucket_ids",
    "direction",
    "mechanism_hint",
    "economic_rationale",
    "feature_count",
    "complexity_level",
    "direction_allowed",
    "condition_hash",
]

FILTERED_FIELDS = CONDITION_FIELDS + [
    "economic_filter_passed",
    "rejection_reason",
]

REJECTED_FIELDS = FILTERED_FIELDS + [
    "rejection_rule",
]


def _contract_import() -> Tuple[bool, str, Optional[Any]]:
    try:
        module = importlib.import_module("research.auto_edge_discovery_engine_r56")
        return True, "module:research.auto_edge_discovery_engine_r56", module
    except Exception as exc:  # pragma: no cover - depends on user project tree
        return False, f"module_import_failed:{type(exc).__name__}", None


def _contract_max_condition_features(default: int = MAX_CONDITION_FEATURES) -> Tuple[int, bool, str]:
    loaded, source, module = _contract_import()
    if loaded and module is not None:
        value = getattr(module, "MAX_CONDITION_FEATURES", None)
        try:
            parsed = int(value)
            return parsed, True, source
        except (TypeError, ValueError):
            pass
    return default, loaded, source


def parse_json_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x).strip()]
    text = str(value).strip()
    if not text:
        return []
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return [str(x).strip() for x in parsed if str(x).strip()]
    except json.JSONDecodeError:
        pass
    return [part.strip() for part in text.replace(";", "|").replace(",", "|").split("|") if part.strip()]


def _json_list(values: Sequence[str]) -> str:
    return json.dumps(list(values), ensure_ascii=False)


def parse_bool(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _int_or_zero(value: Any) -> int:
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return 0


def normalize_condition(row: Dict[str, Any]) -> Dict[str, Any]:
    features = parse_json_list(row.get("features_used", ""))
    buckets = parse_json_list(row.get("bucket_ids", ""))
    feature_count = _int_or_zero(row.get("feature_count")) or len(features)
    normalized: Dict[str, Any] = {
        "condition_id": str(row.get("condition_id", "")).strip(),
        "features_used": features,
        "bucket_ids": buckets,
        "direction": str(row.get("direction", "")).strip().upper(),
        "mechanism_hint": str(row.get("mechanism_hint", "")).strip(),
        "economic_rationale": str(row.get("economic_rationale", "")).strip(),
        "feature_count": feature_count,
        "complexity_level": str(row.get("complexity_level", "")).strip(),
        "direction_allowed": parse_bool(row.get("direction_allowed", True)),
        "condition_hash": str(row.get("condition_hash", "")).strip(),
    }
    return normalized


def passes_economic_filter(condition: Dict[str, Any], max_condition_features: int = MAX_CONDITION_FEATURES) -> Tuple[bool, str, str]:
    """Apply r56.3 rules. Returns (passed, rejection_reason, rejection_rule)."""
    feature_count = _int_or_zero(condition.get("feature_count")) or len(parse_json_list(condition.get("features_used", [])))

    # R1 — Complexity: no condition can exceed MAX_CONDITION_FEATURES.
    if feature_count > max_condition_features:
        return False, "COMPLEXITY_EXCEEDS_3_FEATURES", "R1_COMPLEXITY"

    # R4 — Economic mechanism: mechanism must be one of the six approved mechanisms.
    mechanism = str(condition.get("mechanism_hint", "")).strip()
    if not mechanism:
        return False, "MISSING_MECHANISM_HINT", "R4_ECONOMIC_MECHANISM"
    if mechanism not in APPROVED_MECHANISMS:
        return False, f"UNAPPROVED_MECHANISM:{mechanism}", "R4_ECONOMIC_MECHANISM"

    # R5 — Direction coherence: r56.2 prunes by bucket.allowed_directions, r56.3 verifies.
    direction = str(condition.get("direction", "")).strip().upper()
    if direction not in DIRECTIONS:
        return False, f"INVALID_DIRECTION:{direction}", "R5_DIRECTION_COHERENCE"
    if not parse_bool(condition.get("direction_allowed", True)):
        return False, "DIRECTION_NOT_ALLOWED_BY_BUCKET_CONTRACT", "R5_DIRECTION_COHERENCE"

    # Structural audit: every condition must still have a rationale and hash.
    if not str(condition.get("economic_rationale", "")).strip():
        return False, "MISSING_ECONOMIC_RATIONALE", "R4_ECONOMIC_MECHANISM"
    if not str(condition.get("condition_hash", "")).startswith("sha256:"):
        return False, "MISSING_OR_INVALID_CONDITION_HASH", "STRUCTURAL_HASH_INTEGRITY"

    return True, "", ""


def load_raw_conditions(path: Path) -> Tuple[List[Dict[str, Any]], bool]:
    if not path.exists():
        return [], False
    rows: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            rows.append(normalize_condition(row))
    return rows, True


def apply_economic_filter(raw_conditions: Sequence[Dict[str, Any]], max_condition_features: int = MAX_CONDITION_FEATURES) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, int]]:
    filtered: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    rejection_counts: Dict[str, int] = {}

    for condition in raw_conditions:
        passed, reason, rule = passes_economic_filter(condition, max_condition_features=max_condition_features)
        out = dict(condition)
        out["economic_filter_passed"] = passed
        out["rejection_reason"] = reason
        if passed:
            filtered.append(out)
        else:
            out["rejection_rule"] = rule
            rejected.append(out)
            rejection_counts[reason] = rejection_counts.get(reason, 0) + 1
    return filtered, rejected, rejection_counts


def _serialise_condition_for_csv(row: Dict[str, Any], fields: Sequence[str]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for field in fields:
        value = row.get(field, "")
        if field in {"features_used", "bucket_ids"}:
            out[field] = _json_list(parse_json_list(value))
        elif isinstance(value, bool):
            out[field] = "True" if value else "False"
        else:
            out[field] = value
    return out


def write_conditions_csv(path: Path, rows: Sequence[Dict[str, Any]], fields: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fields))
        writer.writeheader()
        for row in rows:
            writer.writerow(_serialise_condition_for_csv(row, fields))


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def artifact_manifest(root: Path, paths: Sequence[Path]) -> Dict[str, Any]:
    rows = []
    for path in paths:
        full = root / path
        rows.append({
            "path": str(path),
            "exists": full.exists(),
            "size_bytes": full.stat().st_size if full.exists() else 0,
        })
    return {"version": VERSION, "artifact_count": len(rows), "artifacts": rows}


def run_economic_logic_filter(root: Optional[Path] = None, overwrite_output: bool = False, progress: bool = False) -> Dict[str, Any]:
    root = Path(".") if root is None else Path(root)
    input_path = root / INPUT_R56_2
    filtered_path = root / OUTPUT_R56_3
    rejected_path = root / REJECTED_R56_3
    report_path = root / REPORT_R56_3
    manifest_path = root / MANIFEST_R56_3

    blockers: List[str] = []
    max_features, source_r56_0_contract_loaded, source_r56_0_contract_source = _contract_max_condition_features()

    raw_conditions, raw_loaded = load_raw_conditions(input_path)
    if not raw_loaded:
        blockers.append("SOURCE_R56_2_RAW_CONDITIONS_MISSING")
    if raw_loaded and not raw_conditions:
        blockers.append("SOURCE_R56_2_RAW_CONDITIONS_EMPTY")

    filtered: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    rejection_counts: Dict[str, int] = {}
    if raw_conditions:
        filtered, rejected, rejection_counts = apply_economic_filter(raw_conditions, max_condition_features=max_features)

    overcomplexity_rejection_count = sum(1 for row in rejected if row.get("rejection_rule") == "R1_COMPLEXITY")
    mechanism_rejection_count = sum(1 for row in rejected if row.get("rejection_rule") == "R4_ECONOMIC_MECHANISM")
    direction_rejection_count = sum(1 for row in rejected if row.get("rejection_rule") == "R5_DIRECTION_COHERENCE")

    economic_filter_applied = raw_loaded
    complexity_filter_applied = raw_loaded
    approved_mechanism_filter_applied = raw_loaded
    direction_coherence_filter_applied = raw_loaded
    sample_floor_deferred_to_r56_4 = True
    symbol_diversity_deferred_to_r56_4 = True

    filtered_count = len(filtered)
    rejected_count = len(rejected)
    if raw_conditions and filtered_count < FILTERED_CONDITION_COUNT_MIN:
        blockers.append("FILTERED_CONDITION_COUNT_BELOW_50")
    if raw_conditions and not economic_filter_applied:
        blockers.append("ECONOMIC_FILTER_NOT_APPLIED")

    r56_3_passed = len(blockers) == 0

    if overwrite_output or not filtered_path.exists():
        write_conditions_csv(filtered_path, filtered, FILTERED_FIELDS)
    if overwrite_output or not rejected_path.exists():
        write_conditions_csv(rejected_path, rejected, REJECTED_FIELDS)

    manifest = artifact_manifest(root, [OUTPUT_R56_3, REJECTED_R56_3, REPORT_R56_3])
    write_json(manifest_path, manifest)

    report: Dict[str, Any] = {
        "r56_3_status": "ECONOMIC_LOGIC_FILTER_COMPLETED" if r56_3_passed else "ECONOMIC_LOGIC_FILTER_HELD_FOR_REPAIR",
        "r56_3_decision": "ECONOMIC_LOGIC_FILTER_READY_FOR_R56_4_TRAIN_CANDIDATE_BUILDER_NO_ACTIVATION" if r56_3_passed else "ECONOMIC_LOGIC_FILTER_BLOCKED_NO_NEXT_STEP",
        "version": VERSION,
        "step_name": STEP_NAME,
        "source_r56_0_contract_loaded": source_r56_0_contract_loaded,
        "source_r56_0_contract_source": source_r56_0_contract_source,
        "max_condition_features": max_features,
        "source_r56_2_raw_conditions_loaded": raw_loaded,
        "input_raw_condition_path": str(input_path),
        "raw_condition_count": len(raw_conditions),
        "filtered_condition_count": filtered_count,
        "rejected_condition_count": rejected_count,
        "overcomplexity_rejection_count": overcomplexity_rejection_count,
        "unapproved_mechanism_rejection_count": mechanism_rejection_count,
        "direction_coherence_rejection_count": direction_rejection_count,
        "rejection_reason_counts": rejection_counts,
        "approved_mechanism_count": len(APPROVED_MECHANISMS),
        "approved_mechanisms": sorted(APPROVED_MECHANISMS),
        "economic_filter_applied": economic_filter_applied,
        "complexity_filter_applied": complexity_filter_applied,
        "approved_mechanism_filter_applied": approved_mechanism_filter_applied,
        "direction_coherence_filter_applied": direction_coherence_filter_applied,
        "sample_floor_deferred_to_r56_4": sample_floor_deferred_to_r56_4,
        "symbol_diversity_deferred_to_r56_4": symbol_diversity_deferred_to_r56_4,
        "filtered_output_created": filtered_path.exists(),
        "filtered_output_path": str(filtered_path),
        "rejected_output_created": rejected_path.exists(),
        "rejected_output_path": str(rejected_path),
        "dataset_read": False,
        "no_data_read": True,
        "market_data_read": False,
        "holdout_used": False,
        "holdout_touched": False,
        "oos_used": False,
        "network_used": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "paper_order_created": False,
        "paper_start_allowed": False,
        "live_trading": False,
        "live_trading_enabled": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "activation_created": False,
        "r56_3_passed": r56_3_passed,
        "next_step_allowed": "r56.4_TRAIN_CANDIDATE_BUILDER_NO_ACTIVATION" if r56_3_passed else "BLOCKED",
        "blocker_summary": blockers,
    }
    write_json(report_path, report)

    if progress:
        for key in (
            "r56_3_status",
            "r56_3_decision",
            "version",
            "source_r56_2_raw_conditions_loaded",
            "raw_condition_count",
            "filtered_condition_count",
            "rejected_condition_count",
            "overcomplexity_rejection_count",
            "unapproved_mechanism_rejection_count",
            "direction_coherence_rejection_count",
            "economic_filter_applied",
            "sample_floor_deferred_to_r56_4",
            "symbol_diversity_deferred_to_r56_4",
            "dataset_read",
            "holdout_used",
            "network_used",
            "paper_start_allowed",
            "real_order_request_created",
            "live_trading",
            "r56_3_passed",
            "next_step_allowed",
            "blocker_summary",
        ):
            print(f"{key}={report[key]}")
    return report
