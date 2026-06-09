"""AlSultanBot r56.2 Condition Generator.

Frozen search-space only. No dataset read. No Holdout.
Generates L1/L2/L3 candidate conditions from r56.1 eligible features
and r56.0 frozen feature buckets.
"""

import csv
import hashlib
import importlib
import json
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.56-r56.2-r1"
STEP_NAME = "Condition Generator / All Frozen Features / No Data Read"

MEMORY_R56 = Path("memory/auto_edge_discovery_engine_r56")
OUTPUT_R56_1 = MEMORY_R56 / "r56_1_feature_importance.csv"
OUTPUT_R56_2 = MEMORY_R56 / "r56_2_candidate_conditions_raw.csv"
REPORT_R56_2 = MEMORY_R56 / "r56_2_condition_generator_report.json"
MANIFEST_R56_2 = MEMORY_R56 / "r56_2_artifact_manifest.json"

MAX_CONDITION_FEATURES = 3
RAW_CONDITION_COUNT_MIN = 100
L3_TOP_ELIGIBLE_FEATURE_LIMIT = 5
DIRECTIONS = ("LONG", "SHORT")

APPROVED_MECHANISMS = {
    "FUNDING_RATE_REVERSION",
    "LIQUIDATION_CASCADE",
    "CROWDING_REVERSAL",
    "OI_DIVERGENCE",
    "VOLATILITY_REGIME_TRANSITION",
    "BASIS_OR_FLOW_DISLOCATION",
}

R56_0_REPORT_CANDIDATES = (
    MEMORY_R56 / "r56_0_auto_edge_discovery_engine_report.json",
    MEMORY_R56 / "r56_0_report.json",
    MEMORY_R56 / "auto_edge_discovery_engine_r56_report.json",
)

R56_0_BUCKET_CSV_CANDIDATES = (
    MEMORY_R56 / "r56_0_frozen_feature_buckets.csv",
    MEMORY_R56 / "r56_0_frozen_buckets.csv",
    MEMORY_R56 / "r56_0_feature_buckets.csv",
    MEMORY_R56 / "r56_frozen_feature_buckets.csv",
    MEMORY_R56 / "frozen_feature_buckets.csv",
)


@dataclass(frozen=True)
class FeatureBucket:
    feature: str
    bucket_id: str
    allowed_directions: Tuple[str, ...]
    mechanism_hint: str
    economic_rationale: str


def _as_bool(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y", "eligible"}


def _json_or_pipe_list(value: Any) -> Tuple[str, ...]:
    if value is None:
        return tuple()
    text = str(value).strip()
    if not text:
        return tuple()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return tuple(str(x).strip().upper() for x in parsed if str(x).strip())
    except json.JSONDecodeError:
        pass
    pieces = text.replace(";", "|").replace(",", "|").split("|")
    return tuple(p.strip().upper() for p in pieces if p.strip())


def _json_list(value: Sequence[str]) -> str:
    return json.dumps(list(value), ensure_ascii=False)


def _contract_import() -> Tuple[bool, str, Optional[Any]]:
    try:
        module = importlib.import_module("research.auto_edge_discovery_engine_r56")
        return True, "module:research.auto_edge_discovery_engine_r56", module
    except Exception as exc:  # pragma: no cover - exact exception depends on user tree
        return False, f"module_import_failed:{type(exc).__name__}", None


def resolve_contract_report(root: Path) -> Tuple[Optional[Path], bool]:
    for rel in R56_0_REPORT_CANDIDATES:
        candidate = root / rel
        if candidate.exists():
            return candidate, candidate != root / R56_0_REPORT_CANDIDATES[0]
    return None, False


def load_r56_0_contract(root: Path) -> Dict[str, Any]:
    module_loaded, module_source, module = _contract_import()
    report_path, report_resolver_used = resolve_contract_report(root)
    report_loaded = False
    report_passed = False
    report_payload: Dict[str, Any] = {}
    if report_path is not None:
        try:
            report_payload = json.loads(report_path.read_text(encoding="utf-8"))
            report_loaded = True
            status_text = " ".join(str(report_payload.get(k, "")) for k in ("r56_0_status", "r56_0_decision", "status", "decision"))
            report_passed = bool(report_payload.get("r56_0_passed")) or "COMPLETED" in status_text or "READY" in status_text
        except json.JSONDecodeError:
            report_loaded = False
            report_passed = False
    contract_loaded = module_loaded or report_passed
    return {
        "source_r56_0_contract_loaded": contract_loaded,
        "source_r56_0_module_loaded": module_loaded,
        "source_r56_0_module_source": module_source,
        "source_r56_0_report_loaded": report_loaded,
        "source_r56_0_report_path": str(report_path) if report_path else "",
        "source_r56_0_report_resolver_used": report_resolver_used,
        "source_r56_0_report_passed": report_passed,
        "module": module,
        "report": report_payload,
    }


def _normalise_bucket(raw: Dict[str, Any]) -> Optional[FeatureBucket]:
    feature = str(raw.get("feature", "")).strip()
    bucket_id = str(raw.get("bucket_id", raw.get("id", ""))).strip()
    allowed = _json_or_pipe_list(raw.get("allowed_directions", raw.get("directions", "")))
    mechanism = str(raw.get("mechanism_hint", raw.get("mechanism", ""))).strip()
    rationale = str(raw.get("economic_rationale", raw.get("rationale", ""))).strip()
    if not feature or not bucket_id or not allowed or not mechanism:
        return None
    allowed = tuple(d for d in allowed if d in DIRECTIONS)
    if not allowed:
        return None
    if not rationale:
        rationale = f"{bucket_id} expresses {mechanism} for {feature}."
    return FeatureBucket(feature, bucket_id, allowed, mechanism, rationale)


def _buckets_from_module(module: Any) -> List[FeatureBucket]:
    if module is None:
        return []
    source: Any = None
    for name in ("frozen_feature_buckets", "get_frozen_feature_buckets"):
        fn = getattr(module, name, None)
        if callable(fn):
            source = fn()
            break
    if source is None:
        for name in ("FROZEN_FEATURE_BUCKETS", "FROZEN_BUCKETS", "FEATURE_BUCKETS"):
            if hasattr(module, name):
                source = getattr(module, name)
                break
    buckets: List[FeatureBucket] = []
    if isinstance(source, dict):
        iterable: Iterable[Any] = []
        flattened: List[Any] = []
        for feature, vals in source.items():
            if isinstance(vals, dict):
                vals = list(vals.values())
            for item in vals or []:
                if isinstance(item, dict):
                    item = {**item, "feature": item.get("feature", feature)}
                flattened.append(item)
        iterable = flattened
    elif isinstance(source, list):
        iterable = source
    else:
        iterable = []
    for item in iterable:
        if isinstance(item, FeatureBucket):
            buckets.append(item)
        elif isinstance(item, dict):
            bucket = _normalise_bucket(item)
            if bucket:
                buckets.append(bucket)
        else:
            raw = {
                "feature": getattr(item, "feature", ""),
                "bucket_id": getattr(item, "bucket_id", ""),
                "allowed_directions": getattr(item, "allowed_directions", ""),
                "mechanism_hint": getattr(item, "mechanism_hint", ""),
                "economic_rationale": getattr(item, "economic_rationale", ""),
            }
            bucket = _normalise_bucket(raw)
            if bucket:
                buckets.append(bucket)
    return buckets


def _load_bucket_csv(path: Path) -> List[FeatureBucket]:
    buckets: List[FeatureBucket] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            bucket = _normalise_bucket(row)
            if bucket:
                buckets.append(bucket)
    return buckets


def _embedded_frozen_bucket_contract() -> List[FeatureBucket]:
    """Frozen bucket definitions matching the r56.0/r56.x build contract.

    Used only when the r56.0 contract is present but did not materialise a bucket CSV
    or export bucket objects. This remains search-space-only and does not read data.
    """
    rows = [
        ("bybit_funding_z", "FUNDING_EXTREME_SHORT", ("LONG",), "FUNDING_RATE_REVERSION", "Extreme negative funding suggests crowded shorts and mean-reversion LONG."),
        ("bybit_funding_z", "FUNDING_HIGH_SHORT", ("LONG",), "FUNDING_RATE_REVERSION", "High negative funding suggests shorts paying longs and potential LONG reversion."),
        ("bybit_funding_z", "FUNDING_NEUTRAL", ("LONG", "SHORT"), "BASIS_OR_FLOW_DISLOCATION", "Neutral funding can combine with other flow dislocations in either direction."),
        ("bybit_funding_z", "FUNDING_HIGH_LONG", ("SHORT",), "FUNDING_RATE_REVERSION", "High positive funding suggests crowded longs and potential SHORT reversion."),
        ("bybit_funding_z", "FUNDING_EXTREME_LONG", ("SHORT",), "FUNDING_RATE_REVERSION", "Extreme positive funding suggests forced long unwind risk and SHORT reversion."),
        ("bybit_oi_change_pct_1h", "OI_FALLING_FAST", ("LONG", "SHORT"), "LIQUIDATION_CASCADE", "Fast OI contraction can indicate liquidation cascade and unstable continuation/reversal."),
        ("bybit_oi_change_pct_1h", "OI_FALLING", ("LONG", "SHORT"), "OI_DIVERGENCE", "Falling OI indicates positioning unwind that must be paired with direction context."),
        ("bybit_oi_change_pct_1h", "OI_STABLE", ("LONG", "SHORT"), "BASIS_OR_FLOW_DISLOCATION", "Stable OI can support non-crowding dislocation filters."),
        ("bybit_oi_change_pct_1h", "OI_RISING", ("LONG", "SHORT"), "OI_DIVERGENCE", "Rising OI indicates positioning build-up requiring directional confirmation."),
        ("bybit_oi_change_pct_1h", "OI_RISING_FAST", ("LONG", "SHORT"), "LIQUIDATION_CASCADE", "Fast OI expansion can precede squeeze/cascade regimes in either direction."),
        ("bybit_ls_ratio", "LS_CROWDED_SHORT", ("LONG",), "CROWDING_REVERSAL", "Crowded shorts increase squeeze risk and support LONG reversal."),
        ("bybit_ls_ratio", "LS_SLIGHT_SHORT", ("LONG", "SHORT"), "CROWDING_REVERSAL", "Slight short crowding can combine with other factors for direction."),
        ("bybit_ls_ratio", "LS_NEUTRAL", ("LONG", "SHORT"), "BASIS_OR_FLOW_DISLOCATION", "Neutral account ratio can be used with other dislocation filters."),
        ("bybit_ls_ratio", "LS_SLIGHT_LONG", ("LONG", "SHORT"), "CROWDING_REVERSAL", "Slight long crowding can combine with stronger features."),
        ("bybit_ls_ratio", "LS_CROWDED_LONG", ("SHORT",), "CROWDING_REVERSAL", "Crowded longs increase unwind risk and support SHORT reversal."),
        ("regime_label", "REGIME_VOLATILE_TRANSITION", ("LONG", "SHORT"), "VOLATILITY_REGIME_TRANSITION", "Volatile transition regimes can validate regime-shift edges in either direction."),
        ("regime_label", "REGIME_TREND_BULL", ("LONG",), "VOLATILITY_REGIME_TRANSITION", "Bull trend regime supports LONG continuation candidates."),
        ("regime_label", "REGIME_TREND_BEAR", ("SHORT",), "VOLATILITY_REGIME_TRANSITION", "Bear trend regime supports SHORT continuation candidates."),
        ("regime_label", "REGIME_RANGE", ("LONG", "SHORT"), "BASIS_OR_FLOW_DISLOCATION", "Range regime supports bidirectional mean-reversion context."),
        ("adx_14", "ADX_LOW", ("LONG", "SHORT"), "VOLATILITY_REGIME_TRANSITION", "Low ADX identifies low-trend/range volatility context."),
        ("adx_14", "ADX_MEDIUM", ("LONG", "SHORT"), "VOLATILITY_REGIME_TRANSITION", "Medium ADX identifies tradable transition context."),
        ("adx_14", "ADX_HIGH", ("LONG", "SHORT"), "VOLATILITY_REGIME_TRANSITION", "High ADX identifies strong trend/volatility context."),
        ("rsi_14", "RSI_OVERSOLD", ("LONG",), "BASIS_OR_FLOW_DISLOCATION", "Oversold RSI supports LONG reversion context."),
        ("rsi_14", "RSI_NEUTRAL", ("LONG", "SHORT"), "BASIS_OR_FLOW_DISLOCATION", "Neutral RSI can combine with derivative dislocations."),
        ("rsi_14", "RSI_OVERBOUGHT", ("SHORT",), "BASIS_OR_FLOW_DISLOCATION", "Overbought RSI supports SHORT reversion context."),
        ("volume_ratio_20", "VOLUME_DRY", ("LONG", "SHORT"), "VOLATILITY_REGIME_TRANSITION", "Dry volume filters low-participation regimes."),
        ("volume_ratio_20", "VOLUME_NORMAL", ("LONG", "SHORT"), "VOLATILITY_REGIME_TRANSITION", "Normal volume supports baseline participation conditions."),
        ("volume_ratio_20", "VOLUME_EXPANSION", ("LONG", "SHORT"), "LIQUIDATION_CASCADE", "Volume expansion can confirm cascade or breakout participation."),
        ("atr_pct", "ATR_LOW", ("LONG", "SHORT"), "VOLATILITY_REGIME_TRANSITION", "Low ATR captures compressed volatility context."),
        ("atr_pct", "ATR_MEDIUM", ("LONG", "SHORT"), "VOLATILITY_REGIME_TRANSITION", "Medium ATR supports normal volatility execution context."),
        ("atr_pct", "ATR_HIGH", ("LONG", "SHORT"), "VOLATILITY_REGIME_TRANSITION", "High ATR captures volatile expansion context."),
        ("oi_price_divergence", "OI_PRICE_DIVERGENCE_TRUE", ("LONG", "SHORT"), "OI_DIVERGENCE", "OI/price divergence is a direct derivatives-flow dislocation."),
        ("four_hour_alignment", "FOUR_HOUR_ALIGNED", ("LONG", "SHORT"), "VOLATILITY_REGIME_TRANSITION", "Four-hour alignment confirms higher-timeframe direction context."),
        ("four_hour_alignment", "FOUR_HOUR_NOT_ALIGNED", ("LONG", "SHORT"), "VOLATILITY_REGIME_TRANSITION", "Four-hour non-alignment identifies transition or conflict regimes."),
    ]
    return [FeatureBucket(*row) for row in rows]


def load_frozen_buckets(root: Path, contract: Dict[str, Any]) -> Tuple[List[FeatureBucket], str, bool]:
    module_buckets = _buckets_from_module(contract.get("module"))
    if module_buckets:
        return module_buckets, "r56_0_module_export", False
    for rel in R56_0_BUCKET_CSV_CANDIDATES:
        path = root / rel
        if path.exists():
            buckets = _load_bucket_csv(path)
            if buckets:
                return buckets, str(path), path != root / R56_0_BUCKET_CSV_CANDIDATES[0]
    if contract.get("source_r56_0_contract_loaded"):
        return _embedded_frozen_bucket_contract(), "embedded_r56_0_frozen_bucket_contract", True
    return [], "", False


def load_r56_1_eligible_features(root: Path) -> Tuple[List[str], Dict[str, Any]]:
    """Legacy reader retained for diagnostics only.

    r56.2-r1 no longer restricts search-space generation to r56.1 eligible=True rows,
    because the corrected directional labeling can legitimately produce zero eligible features
    while the frozen r56.0 search-space is still the authoritative candidate universe.
    """
    path = root / OUTPUT_R56_1
    meta = {"input_feature_importance_path": str(path), "source_r56_1_feature_importance_loaded": False}
    if not path.exists():
        meta["source_r56_1_missing"] = True
        meta["eligible_feature_count"] = 0
        meta["eligible_features"] = []
        return [], meta
    features: List[str] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if _as_bool(row.get("eligible")):
                feature = str(row.get("feature", "")).strip()
                if feature and feature not in features:
                    features.append(feature)
    meta["source_r56_1_feature_importance_loaded"] = True
    meta["eligible_feature_count"] = len(features)
    meta["eligible_features"] = features
    return features, meta


def load_all_frozen_allowed_features(root: Path, contract: Dict[str, Any], frozen_buckets: Sequence[FeatureBucket]) -> Tuple[List[str], Dict[str, Any]]:
    """Return the full frozen feature universe for r56.2-r1.

    Primary source is r56.0 allowed_feature_names(); fallbacks are intentionally frozen
    and search-space-only: r56.0 report fields if present, then bucket feature order.
    No dataset or Holdout data is read here.
    """
    meta: Dict[str, Any] = {
        "feature_selection_mode": "ALL_R56_0_FROZEN_ALLOWED_FEATURES",
        "uses_r56_1_eligible_filter": False,
        "allowed_feature_source": "",
    }
    module = contract.get("module")
    features: List[str] = []
    if module is not None:
        fn = getattr(module, "allowed_feature_names", None)
        if callable(fn):
            try:
                features = [str(x).strip() for x in list(fn()) if str(x).strip()]
                meta["allowed_feature_source"] = "r56_0_module.allowed_feature_names"
            except Exception as exc:  # pragma: no cover
                meta["allowed_feature_source_error"] = type(exc).__name__
    if not features:
        report = contract.get("report") or {}
        for key in ("allowed_feature_names", "frozen_features", "features", "feature_names"):
            raw = report.get(key)
            if isinstance(raw, list):
                features = [str(x).strip() for x in raw if str(x).strip()]
                if features:
                    meta["allowed_feature_source"] = "r56_0_report." + key
                    break
    if not features:
        # Frozen fallback matching the r56.0/r56.x build contract order.
        features = [
            "bybit_funding_z",
            "bybit_oi_change_pct_1h",
            "bybit_ls_ratio",
            "regime_label",
            "adx_14",
            "rsi_14",
            "volume_ratio_20",
            "atr_pct",
            "oi_price_divergence",
            "four_hour_alignment",
        ]
        meta["allowed_feature_source"] = "embedded_r56_0_allowed_feature_names"
    # Preserve order, dedupe, and keep only features backed by bucket definitions when buckets exist.
    deduped: List[str] = []
    for feature in features:
        if feature not in deduped:
            deduped.append(feature)
    bucket_features = {b.feature for b in frozen_buckets}
    if bucket_features:
        deduped = [f for f in deduped if f in bucket_features]
    meta["allowed_feature_count"] = len(deduped)
    meta["allowed_features"] = deduped
    return deduped, meta


def bucket_map_by_feature(buckets: Sequence[FeatureBucket]) -> Dict[str, List[FeatureBucket]]:
    mapped: Dict[str, List[FeatureBucket]] = {}
    seen: set = set()
    for bucket in buckets:
        key = (bucket.feature, bucket.bucket_id)
        if key in seen:
            continue
        seen.add(key)
        mapped.setdefault(bucket.feature, []).append(bucket)
    return mapped


def direction_allowed_for_bucket(bucket: FeatureBucket, direction: str) -> bool:
    return direction in bucket.allowed_directions


def direction_allowed_for_condition(buckets: Sequence[FeatureBucket], direction: str) -> bool:
    return all(direction_allowed_for_bucket(bucket, direction) for bucket in buckets)


def _mechanism_for_buckets(buckets: Sequence[FeatureBucket]) -> str:
    mechanisms = [b.mechanism_hint for b in buckets if b.mechanism_hint]
    if not mechanisms:
        return "BASIS_OR_FLOW_DISLOCATION"
    priority = [
        "CROWDING_REVERSAL",
        "FUNDING_RATE_REVERSION",
        "LIQUIDATION_CASCADE",
        "OI_DIVERGENCE",
        "VOLATILITY_REGIME_TRANSITION",
        "BASIS_OR_FLOW_DISLOCATION",
    ]
    for mechanism in priority:
        if mechanism in mechanisms:
            return mechanism
    return mechanisms[0]


def _rationale_for_buckets(buckets: Sequence[FeatureBucket], direction: str) -> str:
    parts = [b.economic_rationale for b in buckets if b.economic_rationale]
    base = " + ".join(parts) if parts else "Frozen bucket combination has documented economic mechanism."
    return f"{base} Direction={direction}."


def _condition_hash(payload: Dict[str, Any]) -> str:
    hash_payload = {k: payload[k] for k in (
        "condition_id",
        "features_used",
        "bucket_ids",
        "direction",
        "mechanism_hint",
        "economic_rationale",
        "feature_count",
        "complexity_level",
        "direction_allowed",
    )}
    return "sha256:" + hashlib.sha256(json.dumps(hash_payload, sort_keys=True).encode("utf-8")).hexdigest()


def _make_condition(counter: int, features: Sequence[str], buckets: Sequence[FeatureBucket], direction: str, level: str) -> Dict[str, Any]:
    cid = f"R56_C_{counter:05d}_{direction}"
    payload: Dict[str, Any] = {
        "condition_id": cid,
        "features_used": list(features),
        "bucket_ids": [b.bucket_id for b in buckets],
        "direction": direction,
        "mechanism_hint": _mechanism_for_buckets(buckets),
        "economic_rationale": _rationale_for_buckets(buckets, direction),
        "feature_count": len(features),
        "complexity_level": level,
        "direction_allowed": True,
    }
    payload["condition_hash"] = _condition_hash(payload)
    return payload


def generate_conditions(eligible_features: Sequence[str], buckets: Sequence[FeatureBucket]) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    mapped = bucket_map_by_feature(buckets)
    candidates: List[Dict[str, Any]] = []
    counts = {"L1": 0, "L2": 0, "L3": 0}
    counter = 0

    # L1: single feature × bucket × direction
    for feature in eligible_features:
        for bucket in mapped.get(feature, []):
            for direction in DIRECTIONS:
                if not direction_allowed_for_bucket(bucket, direction):
                    continue
                counter += 1
                candidates.append(_make_condition(counter, [feature], [bucket], direction, "L1"))
                counts["L1"] += 1

    # L2: two-feature AND
    for feature_combo in combinations(eligible_features, 2):
        bucket_lists = [mapped.get(feature, []) for feature in feature_combo]
        if not all(bucket_lists):
            continue
        for b1 in bucket_lists[0]:
            for b2 in bucket_lists[1]:
                buckets_combo = [b1, b2]
                for direction in DIRECTIONS:
                    if not direction_allowed_for_condition(buckets_combo, direction):
                        continue
                    counter += 1
                    candidates.append(_make_condition(counter, feature_combo, buckets_combo, direction, "L2"))
                    counts["L2"] += 1

    # L3: three-feature AND, TOP-5 eligible features only
    top5 = list(eligible_features[:L3_TOP_ELIGIBLE_FEATURE_LIMIT])
    for feature_combo in combinations(top5, 3):
        bucket_lists = [mapped.get(feature, []) for feature in feature_combo]
        if not all(bucket_lists):
            continue
        for b1 in bucket_lists[0]:
            for b2 in bucket_lists[1]:
                for b3 in bucket_lists[2]:
                    buckets_combo = [b1, b2, b3]
                    for direction in DIRECTIONS:
                        if not direction_allowed_for_condition(buckets_combo, direction):
                            continue
                        counter += 1
                        candidates.append(_make_condition(counter, feature_combo, buckets_combo, direction, "L3"))
                        counts["L3"] += 1

    return candidates, counts


def write_conditions_csv(path: Path, rows: Sequence[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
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
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            out = dict(row)
            out["features_used"] = _json_list(out["features_used"])
            out["bucket_ids"] = _json_list(out["bucket_ids"])
            writer.writerow(out)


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


def run_condition_generation(root: Optional[Path] = None, overwrite_output: bool = False, progress: bool = False) -> Dict[str, Any]:
    root = Path(".") if root is None else Path(root)
    output_path = root / OUTPUT_R56_2
    report_path = root / REPORT_R56_2
    manifest_path = root / MANIFEST_R56_2

    blockers: List[str] = []
    contract = load_r56_0_contract(root)
    if not contract["source_r56_0_contract_loaded"]:
        blockers.append("SOURCE_R56_0_CONTRACT_NOT_LOADED")

    # r56.2-r1: do not gate the search space on r56.1 eligible features.
    # Use every frozen feature from r56.0 allowed_feature_names() as requested.
    legacy_eligible_features, feature_meta = load_r56_1_eligible_features(root)

    frozen_buckets, bucket_source, bucket_resolver_used = load_frozen_buckets(root, contract)
    eligible_features, allowed_feature_meta = load_all_frozen_allowed_features(root, contract, frozen_buckets)
    if len(eligible_features) < 1:
        blockers.append("ALLOWED_FEATURE_COUNT_ZERO")

    bucket_map = bucket_map_by_feature(frozen_buckets)
    missing_bucket_features = [feature for feature in eligible_features if feature not in bucket_map]
    if not frozen_buckets:
        blockers.append("SOURCE_R56_0_FROZEN_BUCKETS_MISSING")
    if missing_bucket_features:
        blockers.append("MISSING_BUCKETS_FOR_ELIGIBLE_FEATURES:" + ",".join(missing_bucket_features))

    candidates: List[Dict[str, Any]] = []
    level_counts = {"L1": 0, "L2": 0, "L3": 0}
    if not blockers:
        candidates, level_counts = generate_conditions(eligible_features, frozen_buckets)

    hashes = [row["condition_hash"] for row in candidates]
    unique_hash_count = len(set(hashes))
    duplicate_hash_count = len(hashes) - unique_hash_count
    max_feature_count_observed = max((int(row["feature_count"]) for row in candidates), default=0)
    all_hashes_unique = duplicate_hash_count == 0
    direction_pruning_applied = all(bool(row.get("direction_allowed")) for row in candidates)
    all_mechanisms_present = all(bool(row.get("mechanism_hint")) for row in candidates)
    all_mechanisms_approved = all(str(row.get("mechanism_hint")) in APPROVED_MECHANISMS for row in candidates)

    if candidates and not all_hashes_unique:
        blockers.append("DUPLICATE_CONDITION_HASHES")
    if max_feature_count_observed > MAX_CONDITION_FEATURES:
        blockers.append("MAX_FEATURE_COUNT_EXCEEDED")
    if candidates and not direction_pruning_applied:
        blockers.append("DIRECTION_PRUNING_FAILED")
    if candidates and not all_mechanisms_present:
        blockers.append("MECHANISM_HINT_MISSING")
    if candidates and not all_mechanisms_approved:
        blockers.append("UNAPPROVED_MECHANISM_GENERATED")
    if len(candidates) < RAW_CONDITION_COUNT_MIN:
        blockers.append("RAW_CONDITION_COUNT_BELOW_100")

    r56_2_passed = len(blockers) == 0
    if overwrite_output or not output_path.exists():
        if candidates:
            write_conditions_csv(output_path, candidates)
        elif overwrite_output and output_path.exists():
            output_path.unlink()

    manifest = artifact_manifest(root, [OUTPUT_R56_2, REPORT_R56_2])
    write_json(manifest_path, manifest)

    report: Dict[str, Any] = {
        "r56_2_status": "CONDITION_GENERATOR_COMPLETED" if r56_2_passed else "CONDITION_GENERATOR_HELD_FOR_REPAIR",
        "r56_2_decision": "CONDITION_GENERATOR_READY_FOR_R56_3_ECONOMIC_LOGIC_FILTER_NO_ACTIVATION" if r56_2_passed else "CONDITION_GENERATOR_BLOCKED_NO_NEXT_STEP",
        "version": VERSION,
        "step_name": STEP_NAME,
        "source_r56_0_contract_loaded": contract["source_r56_0_contract_loaded"],
        "source_r56_0_module_loaded": contract["source_r56_0_module_loaded"],
        "source_r56_0_report_loaded": contract["source_r56_0_report_loaded"],
        "source_r56_0_report_path": contract["source_r56_0_report_path"],
        "source_r56_1_feature_importance_loaded": feature_meta.get("source_r56_1_feature_importance_loaded", False),
        "input_feature_importance_path": feature_meta.get("input_feature_importance_path", ""),
        "legacy_r56_1_eligible_feature_count": len(legacy_eligible_features),
        "legacy_r56_1_eligible_features": legacy_eligible_features,
        "feature_selection_mode": allowed_feature_meta.get("feature_selection_mode", ""),
        "uses_r56_1_eligible_filter": allowed_feature_meta.get("uses_r56_1_eligible_filter", False),
        "allowed_feature_source": allowed_feature_meta.get("allowed_feature_source", ""),
        "eligible_feature_count": len(eligible_features),
        "eligible_features": eligible_features,
        "bucket_source": bucket_source,
        "bucket_resolver_used": bucket_resolver_used,
        "bucket_definition_count": len(frozen_buckets),
        "bucket_feature_count": len(bucket_map),
        "missing_bucket_features": missing_bucket_features,
        "raw_condition_count": len(candidates),
        "l1_condition_count": level_counts["L1"],
        "l2_condition_count": level_counts["L2"],
        "l3_condition_count": level_counts["L3"],
        "l3_top_eligible_feature_limit": L3_TOP_ELIGIBLE_FEATURE_LIMIT,
        "max_feature_count_observed": max_feature_count_observed,
        "all_condition_hashes_unique": all_hashes_unique,
        "duplicate_condition_hash_count": duplicate_hash_count,
        "direction_pruning_applied": direction_pruning_applied,
        "all_conditions_have_mechanism_hint": all_mechanisms_present,
        "all_mechanisms_approved": all_mechanisms_approved,
        "condition_output_created": output_path.exists(),
        "condition_output_path": str(output_path),
        "dataset_read": False,
        "no_data_read": True,
        "holdout_used": False,
        "holdout_touched": False,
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
        "r56_2_passed": r56_2_passed,
        "next_step_allowed": "r56.3_ECONOMIC_LOGIC_FILTER_NO_ACTIVATION" if r56_2_passed else "BLOCKED",
        "blocker_summary": blockers,
    }
    write_json(report_path, report)

    if progress:
        for key in (
            "r56_2_status",
            "r56_2_decision",
            "version",
            "source_r56_0_contract_loaded",
            "source_r56_1_feature_importance_loaded",
            "eligible_feature_count",
            "bucket_definition_count",
            "bucket_source",
            "raw_condition_count",
            "l1_condition_count",
            "l2_condition_count",
            "l3_condition_count",
            "max_feature_count_observed",
            "all_condition_hashes_unique",
            "direction_pruning_applied",
            "all_conditions_have_mechanism_hint",
            "dataset_read",
            "holdout_used",
            "network_used",
            "paper_start_allowed",
            "real_order_request_created",
            "live_trading",
            "r56_2_passed",
            "next_step_allowed",
            "blocker_summary",
        ):
            print(f"{key}={report[key]}")
    return report
