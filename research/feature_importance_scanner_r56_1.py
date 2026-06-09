import argparse
import csv
import hashlib
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.56-r56.1-r11"
STEP_NAME = "r56.1 Feature Importance Scanner / Train Partition Only"

# Local r55.1 dependency definitions. These are intentionally local because r56.0
# freezes the AutoEdge contract, while r55.1 owns the concrete dataset filenames.
R55_1_MEMORY_DIR = Path("memory/bybit_expanded_derivatives_dataset_builder_r55_1")
R55_1_REQUIRED_REPORT = "memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_report.json"
R55_1_ACTUAL_REPORT = R55_1_MEMORY_DIR / "r55_1_bybit_expanded_derivatives_dataset_builder_report.json"
R55_1_LEGACY_REPORT = Path(R55_1_REQUIRED_REPORT)
R55_1_ACTUAL_DATASET = R55_1_MEMORY_DIR / "r55_1_bybit_expanded_derivatives_feature_dataset.csv"
R55_1_LEGACY_AUGMENTED_DATASET = R55_1_MEMORY_DIR / "r55_1_bybit_augmented_feature_dataset.csv"

MEMORY_R56 = Path("memory/auto_edge_discovery_engine_r56")
OUTPUT_R56_1 = MEMORY_R56 / "r56_1_feature_importance.csv"
REPORT_R56_1 = MEMORY_R56 / "r56_1_report.json"
MANIFEST_R56_1 = MEMORY_R56 / "r56_1_artifact_manifest.json"

# r56.0 frozen constants. These local fallbacks mirror the approved r56.0 contract;
# if the project module exposes them, they are imported below and take precedence.
TRAIN_SHARE = 0.70
NMI_THRESHOLD = 0.02
T_STAT_THRESHOLD = 2.0
ELIGIBILITY_MODE = "T_STAT_PRIMARY_NMI_DIAGNOSTIC"
FDR_Q = 0.05
MAX_CONDITION_FEATURES = 3

FROZEN_FEATURES = [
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

try:
    from research.auto_edge_discovery_engine_r56 import (  # type: ignore
        DEFAULT_OUTPUT_DIR as _R56_DEFAULT_OUTPUT_DIR,
        FDR_Q as _R56_FDR_Q,
        MAX_CONDITION_FEATURES as _R56_MAX_CONDITION_FEATURES,
        NMI_THRESHOLD as _R56_NMI_THRESHOLD,
        T_STAT_THRESHOLD as _R56_T_STAT_THRESHOLD,
        TRAIN_SHARE as _R56_TRAIN_SHARE,
        allowed_feature_names,
    )

    TRAIN_SHARE = float(_R56_TRAIN_SHARE)
    NMI_THRESHOLD = float(_R56_NMI_THRESHOLD)
    T_STAT_THRESHOLD = float(_R56_T_STAT_THRESHOLD)
    FDR_Q = float(_R56_FDR_Q)
    MAX_CONDITION_FEATURES = int(_R56_MAX_CONDITION_FEATURES)
    MEMORY_R56 = Path(_R56_DEFAULT_OUTPUT_DIR)
    OUTPUT_R56_1 = MEMORY_R56 / "r56_1_feature_importance.csv"
    REPORT_R56_1 = MEMORY_R56 / "r56_1_report.json"
    MANIFEST_R56_1 = MEMORY_R56 / "r56_1_artifact_manifest.json"
    _features_from_contract = list(allowed_feature_names())
    if _features_from_contract:
        FROZEN_FEATURES = _features_from_contract
except Exception:
    pass

# r55.1 actual schema -> r56.0 logical feature names.
COLUMN_ALIAS_MAP: Dict[str, str] = {
    "bybit_funding_z": "bybit_funding_zscore_30",
    "bybit_ls_ratio": "bybit_long_short_account_ratio",
    "oi_price_divergence": "bybit_oi_price_divergence",
}

# Stage 1 feature ranking must use directional WIN/LOSS outcome, not best-direction baseline.
# Previous invalidated label source: best_net_r_SIGN_WIN_LOSS.
# Correct source:
#   LONG  rows -> long_net_r  > 0 WIN, < 0 LOSS
#   SHORT rows -> short_net_r > 0 WIN, < 0 LOSS
#   NONE / neutral rows are excluded from MI/t-test vectors.
LABEL_COL = "best_net_r"  # diagnostic only / legacy fixture fallback only
NET_R_COL = "best_net_r"  # diagnostic only; never used as primary feature-ranking outcome
LONG_NET_R_COL = "long_net_r"
SHORT_NET_R_COL = "short_net_r"
SYMBOL_COL = "symbol"
TIMESTAMP_COL = "open_time_ms"
DIRECTION_COL = "best_direction_label"

CATEGORICAL_OR_BOOLEAN_FEATURES = {
    "regime_label",
    "oi_price_divergence",
    "four_hour_alignment",
}

REGIME_ENCODING: Dict[str, float] = {
    "RANGE": 0.0,
    "TREND_BULL": 1.0,
    "TREND_BEAR": 2.0,
    "VOLATILE_TRANSITION": 3.0,
    "VOLATILE": 3.0,
    "BULL": 1.0,
    "BEAR": 2.0,
    "SIDEWAYS": 0.0,
    "NONE": 0.0,
}

BOOL_TRUE = {"true", "1", "1.0", "yes", "y", "aligned", "long", "short"}
BOOL_FALSE = {"false", "0", "0.0", "no", "n", "not_aligned", "none", ""}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def frozen_features() -> List[str]:
    return list(FROZEN_FEATURES)


def feature_type(feature: str) -> str:
    if feature in CATEGORICAL_OR_BOOLEAN_FEATURES:
        return "categorical_or_boolean_encoded"
    return "continuous"


def actual_column_for_feature(feature: str) -> str:
    return COLUMN_ALIAS_MAP.get(feature, feature)


def parse_label(value: Any) -> Optional[int]:
    """Derive WIN/LOSS label from r55.1 best_net_r value.

    best_net_r > 0 => +1 WIN
    best_net_r < 0 => -1 LOSS
    best_net_r = 0 => 0 neutral, excluded from MI/t-test vectors
    """
    if value is None:
        return None
    text = str(value).strip()
    if text.lower() in ("", "nan", "none", "null"):
        return None
    try:
        net_r = float(text)
    except (TypeError, ValueError):
        # Legacy compatibility for older numeric or directional labels.
        upper = text.upper()
        if upper in ("1", "+1", "1.0", "WIN", "LONG"):
            return 1
        if upper in ("-1", "-1.0", "LOSS", "SHORT"):
            return -1
        if upper in ("0", "0.0", "NEUTRAL", "NONE"):
            return 0
        return None
    if net_r > 0:
        return 1
    if net_r < 0:
        return -1
    return 0


def parse_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    text = str(value).strip()
    if text.lower() in ("", "nan", "none", "null"):
        return None
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def parse_directional_outcome_label(row: Dict[str, Any]) -> Optional[int]:
    """Derive the Stage-1 WIN/LOSS label from directional net-R.

    LONG  rows use long_net_r only.
    SHORT rows use short_net_r only.
    NONE / zero / missing outcomes are excluded from MI/t-test vectors.

    A legacy fallback to best_net_r is retained only for old unit fixtures that do
    not contain long_net_r/short_net_r columns at all. In the real r55.1 schema,
    directional columns are present, so best_net_r is not used for feature ranking.
    """
    direction = str(row.get(DIRECTION_COL, "")).strip().upper()
    has_directional_columns = LONG_NET_R_COL in row or SHORT_NET_R_COL in row

    if direction == "LONG":
        net_r = parse_float(row.get(LONG_NET_R_COL))
    elif direction == "SHORT":
        net_r = parse_float(row.get(SHORT_NET_R_COL))
    else:
        net_r = None

    if net_r is None:
        if not has_directional_columns:
            return parse_label(row.get(LABEL_COL))
        return None
    if net_r > 0.0:
        return 1
    if net_r < 0.0:
        return -1
    return None


def parse_feature_value(feature: str, value: Any) -> Optional[float]:
    if value is None:
        return None
    text = str(value).strip()
    if text.lower() in ("", "nan", "none", "null"):
        return None

    if feature == "regime_label":
        return REGIME_ENCODING.get(text.upper(), 0.0)

    if feature in ("oi_price_divergence", "four_hour_alignment"):
        lower = text.lower()
        if lower in BOOL_TRUE:
            return 1.0
        if lower in BOOL_FALSE:
            return 0.0
        try:
            return 1.0 if float(text) != 0.0 else 0.0
        except (TypeError, ValueError):
            return None

    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def compute_nmi(feature_vals: Sequence[Optional[float]], labels: Sequence[Optional[int]], n_bins: int = 5) -> float:
    """Normalised Mutual Information with equal-frequency feature bins."""
    valid_pairs = [(float(v), lbl) for v, lbl in zip(feature_vals, labels) if v is not None and lbl in (1, -1)]
    if not valid_pairs:
        return 0.0

    vals = [p[0] for p in valid_pairs]
    sorted_vals = sorted(vals)
    if len(set(sorted_vals)) <= 1:
        return 0.0

    edges: List[float] = []
    n = len(sorted_vals)
    for i in range(1, n_bins):
        idx = min(n - 1, int(i * n / n_bins))
        edges.append(sorted_vals[idx])

    def to_bin(v: float) -> int:
        for i, edge in enumerate(edges):
            if v < edge:
                return i
        return n_bins - 1

    joint: Dict[Tuple[int, int], int] = {}
    px: Dict[int, int] = {}
    py: Dict[int, int] = {}
    count = 0
    for v, lbl in valid_pairs:
        xb = to_bin(v)
        yb = int(lbl)
        joint[(xb, yb)] = joint.get((xb, yb), 0) + 1
        px[xb] = px.get(xb, 0) + 1
        py[yb] = py.get(yb, 0) + 1
        count += 1

    if count == 0:
        return 0.0

    mi = 0.0
    for (xb, yb), c in joint.items():
        pxy = c / count
        px_ = px[xb] / count
        py_ = py[yb] / count
        if pxy > 0.0 and px_ > 0.0 and py_ > 0.0:
            mi += pxy * math.log(pxy / (px_ * py_))

    hx = -sum((c / count) * math.log(c / count) for c in px.values() if c > 0)
    hy = -sum((c / count) * math.log(c / count) for c in py.values() if c > 0)
    denom = min(hx, hy)
    return mi / denom if denom > 0.0 else 0.0


def compute_ttest_cohens_d(win_vals: Sequence[float], loss_vals: Sequence[float]) -> Tuple[float, float]:
    n_w, n_l = len(win_vals), len(loss_vals)
    if n_w < 2 or n_l < 2:
        return 0.0, 0.0
    mu_w = statistics.mean(win_vals)
    mu_l = statistics.mean(loss_vals)
    s2_w = statistics.variance(win_vals)
    s2_l = statistics.variance(loss_vals)
    mean_diff = mu_w - mu_l
    se = math.sqrt(s2_w / n_w + s2_l / n_l)
    if se > 0.0:
        t_stat = mean_diff / se
    elif mean_diff > 0.0:
        t_stat = 999999.0
    elif mean_diff < 0.0:
        t_stat = -999999.0
    else:
        t_stat = 0.0
    pooled = math.sqrt(((n_w - 1) * s2_w + (n_l - 1) * s2_l) / (n_w + n_l - 2))
    if pooled > 0.0:
        cohens_d = mean_diff / pooled
    elif mean_diff > 0.0:
        cohens_d = 999999.0
    elif mean_diff < 0.0:
        cohens_d = -999999.0
    else:
        cohens_d = 0.0
    return t_stat, cohens_d


def _extract_feature_vectors(train_rows: Sequence[Dict[str, Any]], feature: str) -> Tuple[List[Optional[float]], List[Optional[int]], List[float], List[float]]:
    actual_col = actual_column_for_feature(feature)
    values: List[Optional[float]] = []
    labels: List[Optional[int]] = []
    win_vals: List[float] = []
    loss_vals: List[float] = []

    for row in train_rows:
        label = parse_directional_outcome_label(row)
        nmi_label: Optional[int] = label if label in (1, -1) else None
        value = parse_feature_value(feature, row.get(actual_col))
        values.append(value)
        labels.append(nmi_label)
        if value is None:
            continue
        if label == 1:
            win_vals.append(value)
        elif label == -1:
            loss_vals.append(value)
    return values, labels, win_vals, loss_vals


def validate_dataset_columns(rows: Sequence[Dict[str, Any]], features: Sequence[str]) -> List[str]:
    if not rows:
        return ["DATASET_EMPTY"]
    columns = set(rows[0].keys())
    required_features = {actual_column_for_feature(f) for f in features}
    required_meta = {SYMBOL_COL, TIMESTAMP_COL, NET_R_COL}
    missing = (required_features | required_meta) - columns
    return [f"MISSING_COLUMN:{c}" for c in sorted(missing)]


def csv_has_required_columns_and_data(path: Path, features: Sequence[str]) -> Tuple[bool, List[str]]:
    if not path.exists() or not path.is_file():
        return False, ["FILE_MISSING"]
    try:
        with path.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            headers = reader.fieldnames or []
            first = next(reader, None)
    except Exception as exc:
        return False, [f"CSV_READ_ERROR:{type(exc).__name__}"]
    if not headers:
        return False, ["CSV_HEADER_MISSING"]
    if first is None:
        return False, ["CSV_DATA_ROWS_MISSING"]
    missing = validate_dataset_columns([first], features)
    if missing:
        return False, missing
    return True, []


def _candidate_report_paths(base_dir: Path) -> List[Path]:
    return [
        base_dir / "r55_1_bybit_expanded_derivatives_dataset_builder_report.json",
        base_dir / "r55_1_report.json",
    ]


def resolve_source_report(base_dir: Optional[Path] = None) -> Tuple[Optional[Path], bool, List[Dict[str, Any]]]:
    if base_dir is None:
        base_dir = R55_1_MEMORY_DIR
    details: List[Dict[str, Any]] = []
    for candidate in _candidate_report_paths(base_dir):
        item: Dict[str, Any] = {"path": str(candidate), "exists": candidate.exists()}
        if not candidate.exists():
            details.append(item)
            continue
        try:
            payload = json.loads(candidate.read_text(encoding="utf-8"))
        except Exception as exc:
            item["valid"] = False
            item["reason"] = f"JSON_READ_ERROR:{type(exc).__name__}"
            details.append(item)
            continue
        passed = payload.get("dataset_contract_passed") is True or payload.get("r55_1_passed") is True or payload.get("r55_1_status") == "BYBIT_EXPANDED_DERIVATIVES_DATASET_BUILDER_COMPLETED"
        item["valid"] = bool(passed)
        item["dataset_contract_passed"] = payload.get("dataset_contract_passed")
        item["status"] = payload.get("r55_1_status")
        details.append(item)
        if passed:
            return candidate, str(candidate).replace("\\", "/") != R55_1_REQUIRED_REPORT, details
    return None, False, details


def _candidate_dataset_paths(base_dir: Path) -> List[Path]:
    paths = [
        base_dir / "r55_1_bybit_expanded_derivatives_feature_dataset.csv",
        base_dir / "r55_1_bybit_augmented_feature_dataset.csv",
    ]
    if base_dir.exists():
        for found in sorted(base_dir.glob("*.csv")):
            if found not in paths:
                paths.append(found)
    return paths


def resolve_dataset_path(base_dir: Optional[Path] = None, features: Optional[Sequence[str]] = None) -> Tuple[Optional[Path], bool, List[Dict[str, Any]]]:
    if base_dir is None:
        base_dir = R55_1_MEMORY_DIR
    feature_list = list(features or frozen_features())
    details: List[Dict[str, Any]] = []
    primary = base_dir / "r55_1_bybit_expanded_derivatives_feature_dataset.csv"
    for candidate in _candidate_dataset_paths(base_dir):
        valid, reasons = csv_has_required_columns_and_data(candidate, feature_list)
        item = {
            "path": str(candidate),
            "exists": candidate.exists(),
            "valid": valid,
            "reasons": reasons,
        }
        details.append(item)
        if valid:
            return candidate, candidate != primary, details
    return None, False, details


def load_csv_rows(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def timestamp_sort_key(row: Dict[str, Any]) -> Tuple[float, str, int]:
    raw = row.get(TIMESTAMP_COL)
    try:
        ts = float(raw)
    except (TypeError, ValueError):
        ts = 0.0
    sym = str(row.get(SYMBOL_COL, ""))
    try:
        idx = int(float(row.get("row_index", 0)))
    except (TypeError, ValueError):
        idx = 0
    return ts, sym, idx


def chronological_train_split(rows: Sequence[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], int]:
    ordered = sorted(rows, key=timestamp_sort_key)
    split_idx = int(len(ordered) * TRAIN_SHARE)
    return list(ordered[:split_idx]), len(ordered) - split_idx


def scan_feature_importance(train_rows: Sequence[Dict[str, Any]], features: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]:
    feature_list = list(features or frozen_features())
    results: List[Dict[str, Any]] = []
    for feature in feature_list:
        values, labels, win_vals, loss_vals = _extract_feature_vectors(train_rows, feature)
        nmi = compute_nmi(values, labels, n_bins=5)
        ftype = feature_type(feature)
        if ftype == "categorical_or_boolean_encoded":
            t_stat = 0.0
            cohens_d = 0.0
            eligible = nmi >= NMI_THRESHOLD or abs(t_stat) >= T_STAT_THRESHOLD
        else:
            t_stat, cohens_d = compute_ttest_cohens_d(win_vals, loss_vals)
            eligible = abs(t_stat) >= T_STAT_THRESHOLD
        non_null = sum(1 for v in values if v is not None)
        nmi_label_count = sum(1 for lbl in labels if lbl in (1, -1))
        results.append({
            "feature": feature,
            "actual_column": actual_column_for_feature(feature),
            "feature_type": ftype,
            "nmi": round(nmi, 6),
            "t_stat": round(t_stat, 6),
            "cohens_d": round(cohens_d, 6),
            "eligible": bool(eligible),
            "win_sample_count": len(win_vals),
            "loss_sample_count": len(loss_vals),
            "train_non_null_count": non_null,
            "nmi_label_count": nmi_label_count,
        })
    results.sort(key=lambda item: (float(item["nmi"]), abs(float(item["t_stat"]))), reverse=True)
    for idx, item in enumerate(results, start=1):
        item["rank"] = idx
    return results


def write_csv(path: Path, rows: Sequence[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "rank",
        "feature",
        "actual_column",
        "feature_type",
        "nmi",
        "t_stat",
        "cohens_d",
        "eligible",
        "win_sample_count",
        "loss_sample_count",
        "train_non_null_count",
        "nmi_label_count",
    ]
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def build_artifact_manifest(paths: Sequence[Path]) -> Dict[str, Any]:
    artifacts = []
    for p in paths:
        artifacts.append({
            "path": str(p),
            "exists": p.exists(),
            "sha256": sha256_file(p) if p.exists() and p.is_file() else None,
        })
    return {
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_at_utc": utc_now_iso(),
        "artifact_count": len(artifacts),
        "artifacts": artifacts,
    }


def run_feature_importance_scan(output_dir: Path = MEMORY_R56, overwrite_output: bool = False, progress: bool = False) -> Dict[str, Any]:
    out_csv = output_dir / "r56_1_feature_importance.csv"
    report_path = output_dir / "r56_1_report.json"
    manifest_path = output_dir / "r56_1_artifact_manifest.json"

    blockers: List[str] = []
    feature_list = frozen_features()

    source_report, report_resolver_used, report_details = resolve_source_report()
    if source_report is None:
        blockers.append("SOURCE_R55_1_REPORT_MISSING")

    dataset_path, dataset_resolver_used, dataset_details = resolve_dataset_path(features=feature_list)
    rows: List[Dict[str, str]] = []
    column_validation_failures: List[str] = []
    if dataset_path is None:
        blockers.append("SOURCE_R55_1_DATASET_MISSING_OR_INVALID")
    else:
        rows = load_csv_rows(dataset_path)
        column_validation_failures = validate_dataset_columns(rows, feature_list)
        blockers.extend(column_validation_failures)

    if not rows:
        blockers.append("DATASET_EMPTY")

    train_rows: List[Dict[str, Any]] = []
    holdout_count = 0
    results: List[Dict[str, Any]] = []
    eligible_count = 0
    feature_importance_created = False

    if rows and not column_validation_failures:
        train_rows, holdout_count = chronological_train_split(rows)
        results = scan_feature_importance(train_rows, feature_list)
        eligible_count = sum(1 for row in results if row.get("eligible") is True)
        write_csv(out_csv, results)
        feature_importance_created = out_csv.exists()
        if eligible_count < 3:
            blockers.append("ELIGIBLE_FEATURE_COUNT_BELOW_3")

    r56_1_passed = len(blockers) == 0 and eligible_count >= 3
    report: Dict[str, Any] = {
        "r56_1_status": "FEATURE_IMPORTANCE_SCANNER_COMPLETED" if r56_1_passed else "FEATURE_IMPORTANCE_SCANNER_HELD_FOR_REPAIR",
        "r56_1_decision": "FEATURE_IMPORTANCE_SCANNER_READY_FOR_R56_2_CONDITION_GENERATOR_NO_ACTIVATION" if r56_1_passed else "FEATURE_IMPORTANCE_SCANNER_BLOCKED_NO_NEXT_STEP",
        "version": VERSION,
        "step_name": STEP_NAME,
        "source_r55_1_dependency_check_passed": source_report is not None and dataset_path is not None,
        "source_report_path": str(source_report) if source_report else None,
        "source_report_resolver_used": bool(report_resolver_used),
        "dataset_path": str(dataset_path) if dataset_path else None,
        "dataset_resolver_used": bool(dataset_resolver_used),
        "dataset_resolution_details": dataset_details,
        "source_report_resolution_details": report_details,
        "logical_label_source": "directional_long_short_net_r_SIGN_WIN_LOSS",
        "previous_invalidated_label_source": "best_net_r_SIGN_WIN_LOSS",
        "best_net_r_used_for_feature_ranking": False,
        "directional_net_r_applied": True,
        "eligibility_mode": ELIGIBILITY_MODE,
        "label_col": LABEL_COL,
        "net_r_col": NET_R_COL,
        "long_net_r_col": LONG_NET_R_COL,
        "short_net_r_col": SHORT_NET_R_COL,
        "timestamp_col": TIMESTAMP_COL,
        "column_alias_map": COLUMN_ALIAS_MAP,
        "total_row_count": len(rows),
        "train_row_count": len(train_rows),
        "holdout_row_count_recorded_not_evaluated": holdout_count,
        "holdout_touched": False,
        "holdout_used_for_feature_ranking": False,
        "ranked_feature_count": len(results),
        "eligible_feature_count": eligible_count,
        "nmi_threshold": NMI_THRESHOLD,
        "t_stat_threshold": T_STAT_THRESHOLD,
        "fdr_q": FDR_Q,
        "max_condition_features": MAX_CONDITION_FEATURES,
        "feature_importance_output_created": feature_importance_created,
        "feature_importance_output_path": str(out_csv),
        "network_used": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_start_allowed": False,
        "real_order_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "r56_1_passed": r56_1_passed,
        "next_step_allowed": "r56.2_CONDITION_GENERATOR_NO_ACTIVATION" if r56_1_passed else "BLOCKED",
        "blocker_summary": blockers,
    }

    write_json(report_path, report)
    manifest = build_artifact_manifest([out_csv, report_path])
    write_json(manifest_path, manifest)
    report["artifact_manifest_path"] = str(manifest_path)
    write_json(report_path, report)

    if progress:
        progress_keys = [
            "r56_1_status",
            "r56_1_decision",
            "version",
            "source_r55_1_dependency_check_passed",
            "source_report_path",
            "source_report_resolver_used",
            "dataset_path",
            "dataset_resolver_used",
            "logical_label_source",
            "directional_net_r_applied",
            "best_net_r_used_for_feature_ranking",
            "total_row_count",
            "train_row_count",
            "holdout_row_count_recorded_not_evaluated",
            "holdout_touched",
            "ranked_feature_count",
            "eligible_feature_count",
            "feature_importance_output_created",
            "network_used",
            "paper_start_allowed",
            "real_order_created",
            "live_trading",
            "r56_1_passed",
            "next_step_allowed",
            "blocker_summary",
        ]
        for key in progress_keys:
            print(f"{key}={report.get(key)}")

    return report


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--output-dir", default=str(MEMORY_R56))
    args = parser.parse_args(argv)
    return run_feature_importance_scan(Path(args.output_dir), overwrite_output=args.overwrite_output, progress=args.progress)


if __name__ == "__main__":
    main()
