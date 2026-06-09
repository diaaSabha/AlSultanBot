import ast
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.56-r56.4-r2"
STEP_NAME = "Train Candidate Builder / Directional Label Columns + Net-R / Train Only + Candidate Lock / No Holdout"

try:
    from research.auto_edge_discovery_engine_r56 import (  # type: ignore
        DEFAULT_OUTPUT_DIR as _R56_MEMORY_DIR,
        MAX_CONDITION_FEATURES as _MAX_CONDITION_FEATURES,
        TRAIN_WIN_RATE_MIN as _TRAIN_WIN_RATE_MIN,
        TRAIN_NET_R_MIN as _TRAIN_NET_R_MIN,
        TRAIN_PF_MIN as _TRAIN_PF_MIN,
        TRAIN_SAMPLE_COUNT_MIN as _TRAIN_SAMPLE_COUNT_MIN,
        TRAIN_SYMBOL_COUNT_MIN as _TRAIN_SYMBOL_COUNT_MIN,
        TRAIN_TOP_SYMBOL_SHARE_MAX as _TRAIN_TOP_SYMBOL_SHARE_MAX,
        TRAIN_SHARE as _TRAIN_SHARE,
    )
except Exception:
    _R56_MEMORY_DIR = Path("memory/auto_edge_discovery_engine_r56")
    _MAX_CONDITION_FEATURES = 3
    _TRAIN_WIN_RATE_MIN = 0.50
    _TRAIN_NET_R_MIN = 0.0
    _TRAIN_PF_MIN = 1.05
    _TRAIN_SAMPLE_COUNT_MIN = 500
    _TRAIN_SYMBOL_COUNT_MIN = 4
    _TRAIN_TOP_SYMBOL_SHARE_MAX = 0.35
    _TRAIN_SHARE = 0.70

MEMORY_R56 = Path(_R56_MEMORY_DIR)
MAX_CONDITION_FEATURES = int(_MAX_CONDITION_FEATURES)
TRAIN_WIN_RATE_MIN = float(_TRAIN_WIN_RATE_MIN)
TRAIN_NET_R_MIN = float(_TRAIN_NET_R_MIN)
TRAIN_PF_MIN = float(_TRAIN_PF_MIN)
TRAIN_SAMPLE_COUNT_MIN = int(_TRAIN_SAMPLE_COUNT_MIN)
TRAIN_SYMBOL_COUNT_MIN = int(_TRAIN_SYMBOL_COUNT_MIN)
TRAIN_TOP_SYMBOL_SHARE_MAX = float(_TRAIN_TOP_SYMBOL_SHARE_MAX)
TRAIN_SHARE = float(_TRAIN_SHARE)

R55_1_MEMORY_DIR = Path("memory/bybit_expanded_derivatives_dataset_builder_r55_1")
DATASET_PATH = R55_1_MEMORY_DIR / "r55_1_bybit_expanded_derivatives_feature_dataset.csv"
LEGACY_DATASET_PATH = R55_1_MEMORY_DIR / "r55_1_bybit_augmented_feature_dataset.csv"
OUTPUT_R56_3 = MEMORY_R56 / "r56_3_candidate_conditions_filtered.csv"
OUTPUT_R56_4 = MEMORY_R56 / "r56_4_oos_eligible_candidates.csv"
EVALUATIONS_R56_4 = MEMORY_R56 / "r56_4_train_candidate_evaluations.csv"
REJECTED_R56_4 = MEMORY_R56 / "r56_4_rejected_train_candidates.csv"
LOCKED_JSON_DIR_R56_4 = MEMORY_R56 / "r56_4_locked_candidates"
REPORT_R56_4 = MEMORY_R56 / "r56_4_train_candidate_builder_report.json"
MANIFEST_R56_4 = MEMORY_R56 / "r56_4_artifact_manifest.json"

# r55.1 physical schema established after r56.5 label-bias diagnosis.
# IMPORTANT: r56.4 metrics must be directional. best_net_r is a best-direction label and
# creates a biased baseline; it is retained only for baseline diagnostics, not for gates.
BEST_NET_R_COL = "best_net_r"
LONG_NET_R_COL = "long_net_r"
SHORT_NET_R_COL = "short_net_r"
LONG_LABEL_COL = "long_label"
SHORT_LABEL_COL = "short_label"
LABEL_COL = "directional_long_short_label_SIGN_WIN_LOSS"
NET_R_COL = "directional_long_short_net_r"
SYMBOL_COL = "symbol"
TIMESTAMP_COL = "open_time_ms"

# Logical feature names in r56.2/r56.3 conditions -> actual r55.1 dataset columns.
COLUMN_ALIAS_MAP: Dict[str, str] = {
    "bybit_funding_z": "bybit_funding_zscore_30",
    "bybit_ls_ratio": "bybit_long_short_account_ratio",
    "oi_price_divergence": "bybit_oi_price_divergence",
}

BUCKET_EVAL = {
    "FUNDING_EXTREME_SHORT": lambda v: float(v) < -2.0,
    "FUNDING_HIGH_SHORT": lambda v: -2.0 <= float(v) < -1.0,
    "FUNDING_NEUTRAL": lambda v: -1.0 <= float(v) < 1.0,
    "FUNDING_HIGH_LONG": lambda v: 1.0 <= float(v) < 2.0,
    "FUNDING_EXTREME_LONG": lambda v: float(v) >= 2.0,
    "OI_FALLING_FAST": lambda v: float(v) < -2.0,
    "OI_FALLING": lambda v: -2.0 <= float(v) < -0.5,
    "OI_STABLE": lambda v: -0.5 <= float(v) < 0.5,
    "OI_RISING": lambda v: 0.5 <= float(v) < 2.0,
    "OI_RISING_FAST": lambda v: float(v) >= 2.0,
    "LS_CROWDED_SHORT": lambda v: float(v) < 0.7,
    "LS_SLIGHT_SHORT": lambda v: 0.7 <= float(v) < 0.9,
    "LS_NEUTRAL": lambda v: 0.9 <= float(v) < 1.1,
    "LS_SLIGHT_LONG": lambda v: 1.1 <= float(v) < 1.8,
    "LS_CROWDED_LONG": lambda v: float(v) >= 1.8,
    "REGIME_VOLATILE_TRANSITION": lambda v: str(v) == "VOLATILE_TRANSITION",
    "REGIME_TREND_BULL": lambda v: str(v) == "TREND_BULL",
    "REGIME_TREND_BEAR": lambda v: str(v) == "TREND_BEAR",
    "REGIME_RANGE": lambda v: str(v) == "RANGE",
    "ADX_LOW": lambda v: float(v) < 18.0,
    "ADX_MEDIUM": lambda v: 18.0 <= float(v) < 28.0,
    "ADX_HIGH": lambda v: float(v) >= 28.0,
    "RSI_OVERSOLD": lambda v: float(v) < 30.0,
    "RSI_NEUTRAL": lambda v: 30.0 <= float(v) <= 70.0,
    "RSI_OVERBOUGHT": lambda v: float(v) > 70.0,
    "VOLUME_DRY": lambda v: float(v) < 0.75,
    "VOLUME_NORMAL": lambda v: 0.75 <= float(v) < 1.5,
    "VOLUME_EXPANSION": lambda v: float(v) >= 1.5,
    "ATR_LOW": lambda v: float(v) < 0.003,
    "ATR_MEDIUM": lambda v: 0.003 <= float(v) < 0.01,
    "ATR_HIGH": lambda v: float(v) >= 0.01,
    "OI_PRICE_DIVERGENCE_TRUE": lambda v: str(v).lower() in ("true", "1"),
    "FOUR_HOUR_ALIGNED": lambda v: str(v).lower() in ("true", "1"),
    "FOUR_HOUR_NOT_ALIGNED": lambda v: str(v).lower() in ("false", "0"),
}

SAFETY_FLAGS = {
    "dataset_read": True,
    "train_partition_only": True,
    "holdout_rows_materialized": False,
    "holdout_evaluated": False,
    "holdout_used_for_selection": False,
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
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def parse_jsonish_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    text = str(value).strip()
    if not text:
        return []
    for parser in (json.loads, ast.literal_eval):
        try:
            parsed = parser(text)
            if isinstance(parsed, list):
                return [str(v).strip() for v in parsed if str(v).strip()]
        except Exception:
            pass
    if "|" in text:
        return [part.strip() for part in text.split("|") if part.strip()]
    if ";" in text:
        return [part.strip() for part in text.split(";") if part.strip()]
    if "," in text:
        return [part.strip() for part in text.split(",") if part.strip()]
    return [text]


def encode_list(values: Iterable[str]) -> str:
    return json.dumps(list(values), ensure_ascii=False, separators=(",", ":"))


def parse_bool(value: Any) -> bool:
    return str(value).strip().lower() in ("true", "1", "yes", "y")


def parse_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    text = str(value).strip()
    if text == "" or text.lower() in ("nan", "none", "null"):
        return None
    try:
        number = float(text)
        if math.isnan(number) or math.isinf(number):
            return None
        return number
    except (TypeError, ValueError):
        return None


def parse_label(value: Any) -> Optional[int]:
    """Parse explicit r55.1 directional label values: 1 win, -1 loss, 0 neutral."""
    text = "" if value is None else str(value).strip()
    if text in ("1", "+1", "1.0"):
        return 1
    if text in ("-1", "-1.0"):
        return -1
    if text in ("0", "0.0"):
        return 0
    return None


def directional_net_r_source(direction: str) -> str:
    direction = str(direction).strip().upper()
    if direction == "LONG":
        return LONG_NET_R_COL
    if direction == "SHORT":
        return SHORT_NET_R_COL
    return ""

def directional_label_source(direction: str) -> str:
    direction = str(direction).strip().upper()
    if direction == "LONG":
        return LONG_LABEL_COL
    if direction == "SHORT":
        return SHORT_LABEL_COL
    return ""


def _get_directional_label(row: Dict[str, str], direction: str) -> Optional[int]:
    """Return the explicit r55.1 label for the candidate direction.

    r56.4-r2 uses long_label/short_label for WIN/LOSS classification and
    long_net_r/short_net_r only for R-multiple economics. This keeps the
    directional baseline around the real 41-43% range instead of best_net_r bias.
    """
    source = directional_label_source(direction)
    if not source:
        return None
    return parse_label(row.get(source))


def _get_directional_net_r(row: Dict[str, str], direction: str) -> Optional[float]:
    """Return the trade outcome for the condition direction only.

    This is the r56.4-r1 root-cause repair: LONG candidates are measured with
    long_net_r and SHORT candidates are measured with short_net_r. best_net_r is
    not valid for candidate gates because it pre-selects the better direction.
    """
    source = directional_net_r_source(direction)
    if not source:
        return None
    return parse_float(row.get(source))


def resolve_dataset_path(root: Path = Path(".")) -> Tuple[Path, bool]:
    candidates = [root / DATASET_PATH, root / LEGACY_DATASET_PATH]
    for candidate in candidates:
        if candidate.exists() and candidate.is_file() and candidate.stat().st_size > 0:
            return candidate, candidate.name != DATASET_PATH.name
    return root / DATASET_PATH, False


def count_csv_rows(path: Path) -> int:
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        try:
            next(reader)
        except StopIteration:
            return 0
        return sum(1 for _ in reader)


def load_train_rows_only(dataset_path: Path, train_share: float = TRAIN_SHARE) -> Tuple[List[Dict[str, str]], int, int, int]:
    """Count all rows, then materialize only the first chronological Train partition.

    The Holdout partition is counted but never materialized or evaluated.
    """
    total_rows = count_csv_rows(dataset_path)
    train_row_count = int(total_rows * train_share)
    holdout_row_count = max(total_rows - train_row_count, 0)
    train_rows: List[Dict[str, str]] = []
    if total_rows == 0:
        return train_rows, total_rows, train_row_count, holdout_row_count
    with dataset_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for idx, row in enumerate(reader):
            if idx >= train_row_count:
                break
            train_rows.append(row)
    return train_rows, total_rows, train_row_count, holdout_row_count


def validate_train_dataset_columns(train_rows: List[Dict[str, str]], conditions: List[Dict[str, Any]]) -> List[str]:
    if not train_rows:
        return ["TRAIN_DATASET_EMPTY"]
    columns = set(train_rows[0].keys())
    required = {SYMBOL_COL, TIMESTAMP_COL, LONG_NET_R_COL, SHORT_NET_R_COL, LONG_LABEL_COL, SHORT_LABEL_COL}
    # best_net_r is optional for diagnostics only. It must not be required for gates.
    for condition in conditions:
        for feature in condition.get("features_used", []):
            required.add(COLUMN_ALIAS_MAP.get(feature, feature))
    missing = sorted(required - columns)
    return ["MISSING_COLUMN:" + col for col in missing]


def load_filtered_conditions(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            features = parse_jsonish_list(row.get("features_used"))
            bucket_ids = parse_jsonish_list(row.get("bucket_ids"))
            row["features_used"] = features
            row["bucket_ids"] = bucket_ids
            try:
                row["feature_count"] = int(str(row.get("feature_count", len(features))).strip())
            except (TypeError, ValueError):
                row["feature_count"] = len(features)
            row["direction"] = str(row.get("direction", "")).strip().upper()
            row["mechanism_hint"] = str(row.get("mechanism_hint", "")).strip()
            row["condition_id"] = str(row.get("condition_id", "")).strip()
            rows.append(row)
    return rows


def _evaluate_bucket(bucket_id: str, val: Any) -> bool:
    fn = BUCKET_EVAL.get(str(bucket_id))
    if fn is None:
        raise ValueError("Unknown bucket_id: " + str(bucket_id))
    try:
        return bool(fn(val))
    except (ValueError, TypeError):
        return False


def _row_matches_buckets(row: Dict[str, str], features: List[str], bucket_ids: List[str]) -> bool:
    for feature, bucket_id in zip(features, bucket_ids):
        actual_col = COLUMN_ALIAS_MAP.get(feature, feature)
        val = row.get(actual_col)
        if val in (None, "", "nan"):
            return False
        if not _evaluate_bucket(bucket_id, val):
            return False
    return True


def evaluate_condition_on_train(condition: Dict[str, Any], train_rows: List[Dict[str, str]]) -> Dict[str, Any]:
    direction = str(condition.get("direction", "")).strip().upper()
    features = list(condition.get("features_used", []))
    bucket_ids = list(condition.get("bucket_ids", []))
    if len(features) != len(bucket_ids):
        return {
            "sample_count": 0,
            "win_rate": 0.0,
            "avg_net_r": 0.0,
            "profit_factor": 0.0,
            "symbol_count": 0,
            "top_symbol_share": 1.0,
            "symbols_active": [],
            "evaluation_blocker": "FEATURE_BUCKET_LENGTH_MISMATCH",
        }
    if len(features) > MAX_CONDITION_FEATURES:
        return {
            "sample_count": 0,
            "win_rate": 0.0,
            "avg_net_r": 0.0,
            "profit_factor": 0.0,
            "symbol_count": 0,
            "top_symbol_share": 1.0,
            "symbols_active": [],
            "evaluation_blocker": "COMPLEXITY_EXCEEDS_3_FEATURES",
        }

    matching: List[Dict[str, str]] = []
    for row in train_rows:
        if _row_matches_buckets(row, features, bucket_ids):
            matching.append(row)

    n = len(matching)
    if n == 0:
        return {
            "sample_count": 0,
            "win_rate": 0.0,
            "avg_net_r": 0.0,
            "profit_factor": 0.0,
            "symbol_count": 0,
            "top_symbol_share": 1.0,
            "symbols_active": [],
            "evaluation_blocker": "ZERO_MATCHING_SAMPLES",
        }

    net_r_vals: List[float] = []
    evaluated_symbols: List[str] = []
    wins = 0
    losses = 0
    for row in matching:
        label = _get_directional_label(row, direction)
        net_r = _get_directional_net_r(row, direction)
        if net_r is None or label is None or label == 0:
            continue
        net_r_vals.append(net_r)
        symbol = row.get(SYMBOL_COL, "")
        if symbol:
            evaluated_symbols.append(symbol)
        if label > 0:
            wins += 1
        elif label < 0:
            losses += 1

    valid_n = len(net_r_vals)
    if valid_n == 0:
        return {
            "sample_count": 0,
            "raw_bucket_match_count": n,
            "valid_net_r_count": 0,
            "win_rate": 0.0,
            "avg_net_r": 0.0,
            "profit_factor": 0.0,
            "gross_profit_r": 0.0,
            "gross_loss_r": 0.0,
            "symbol_count": 0,
            "top_symbol_share": 1.0,
            "symbols_active": [],
            "directional_label_source": directional_label_source(direction),
            "directional_net_r_source": directional_net_r_source(direction),
            "best_net_r_used_for_metrics": False,
            "evaluation_blocker": "NO_VALID_DIRECTIONAL_LABEL_OR_NET_R_VALUES",
        }

    win_rate = wins / valid_n
    avg_net_r = sum(net_r_vals) / valid_n
    gross_profit = sum(max(v, 0.0) for v in net_r_vals)
    gross_loss = abs(sum(min(v, 0.0) for v in net_r_vals))
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else 999.0

    symbol_counts = Counter(symbol for symbol in evaluated_symbols if symbol)
    symbol_count = len(symbol_counts)
    top_symbol_share = (max(symbol_counts.values()) / valid_n) if symbol_counts and valid_n > 0 else 1.0

    return {
        "condition_id": condition.get("condition_id", ""),
        "direction": direction,
        "sample_count": valid_n,
        "raw_bucket_match_count": n,
        "valid_net_r_count": valid_n,
        "win_count": wins,
        "loss_count": losses,
        "win_rate": round(win_rate, 6),
        "avg_net_r": round(avg_net_r, 6),
        "profit_factor": round(profit_factor, 6),
        "gross_profit_r": round(gross_profit, 6),
        "gross_loss_r": round(gross_loss, 6),
        "symbol_count": symbol_count,
        "top_symbol_share": round(top_symbol_share, 6),
        "symbols_active": sorted(symbol_counts.keys()),
        "directional_label_source": directional_label_source(direction),
        "directional_net_r_source": directional_net_r_source(direction),
        "best_net_r_used_for_metrics": False,
        "evaluation_blocker": "",
    }


def apply_train_gates(metrics: Dict[str, Any]) -> Tuple[bool, List[str]]:
    blockers: List[str] = []
    if int(metrics.get("sample_count", 0)) < TRAIN_SAMPLE_COUNT_MIN:
        blockers.append("TRAIN_SAMPLE_COUNT_BELOW_FLOOR")
    if float(metrics.get("win_rate", 0.0)) <= TRAIN_WIN_RATE_MIN:
        blockers.append("TRAIN_WIN_RATE_BELOW_FLOOR")
    if float(metrics.get("avg_net_r", 0.0)) <= TRAIN_NET_R_MIN:
        blockers.append("TRAIN_NET_R_NOT_POSITIVE")
    if float(metrics.get("profit_factor", 0.0)) < TRAIN_PF_MIN:
        blockers.append("TRAIN_PF_BELOW_FLOOR")
    if int(metrics.get("symbol_count", 0)) < TRAIN_SYMBOL_COUNT_MIN:
        blockers.append("TRAIN_SYMBOL_COVERAGE_INSUFFICIENT")
    if float(metrics.get("top_symbol_share", 1.0)) > TRAIN_TOP_SYMBOL_SHARE_MAX:
        blockers.append("TRAIN_TOP_SYMBOL_DOMINATES")
    return len(blockers) == 0, blockers


def _condition_rule_hash_payload(condition: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "features_used": list(condition.get("features_used", [])),
        "bucket_ids": list(condition.get("bucket_ids", [])),
        "direction": condition.get("direction", ""),
        "mechanism_hint": condition.get("mechanism_hint", ""),
    }


def compute_rule_hash(condition: Dict[str, Any]) -> str:
    payload = _condition_rule_hash_payload(condition)
    return "sha256:" + hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def lock_candidate(condition: Dict[str, Any], train_metrics: Dict[str, Any]) -> Dict[str, Any]:
    locked = {
        "candidate_id": condition.get("condition_id", ""),
        "features_used": list(condition.get("features_used", [])),
        "bucket_ids": list(condition.get("bucket_ids", [])),
        "direction": condition.get("direction", ""),
        "mechanism_hint": condition.get("mechanism_hint", ""),
        "economic_rationale": condition.get("economic_rationale", ""),
        "source_condition_hash": condition.get("condition_hash", ""),
        "train_win_rate": train_metrics.get("win_rate", 0.0),
        "train_avg_net_r": train_metrics.get("avg_net_r", 0.0),
        "train_profit_factor": train_metrics.get("profit_factor", 0.0),
        "train_sample_count": train_metrics.get("sample_count", 0),
        "train_valid_net_r_count": train_metrics.get("valid_net_r_count", 0),
        "train_symbol_count": train_metrics.get("symbol_count", 0),
        "train_top_symbol_share": train_metrics.get("top_symbol_share", 1.0),
        "train_symbols_active": list(train_metrics.get("symbols_active", [])),
        "directional_label_source": train_metrics.get("directional_label_source", directional_label_source(condition.get("direction", ""))),
        "directional_net_r_source": train_metrics.get("directional_net_r_source", directional_net_r_source(condition.get("direction", ""))),
        "best_net_r_used_for_metrics": False,
        "locked_at_utc": _utc_now(),
        "oos_validated": False,
        "parameter_tuning_on_oos": False,
        "holdout_seen_at_lock": False,
    }
    locked["rule_hash"] = compute_rule_hash(condition)
    return locked


def _candidate_csv_row(candidate: Dict[str, Any]) -> Dict[str, Any]:
    row = dict(candidate)
    row["features_used"] = encode_list(candidate.get("features_used", []))
    row["bucket_ids"] = encode_list(candidate.get("bucket_ids", []))
    row["train_symbols_active"] = encode_list(candidate.get("train_symbols_active", []))
    row["oos_validated"] = str(candidate.get("oos_validated", False))
    row["parameter_tuning_on_oos"] = str(candidate.get("parameter_tuning_on_oos", False))
    row["holdout_seen_at_lock"] = str(candidate.get("holdout_seen_at_lock", False))
    row["best_net_r_used_for_metrics"] = str(candidate.get("best_net_r_used_for_metrics", False))
    return row


def _evaluation_csv_row(condition: Dict[str, Any], metrics: Dict[str, Any], passed: bool, blockers: List[str]) -> Dict[str, Any]:
    return {
        "condition_id": condition.get("condition_id", ""),
        "features_used": encode_list(condition.get("features_used", [])),
        "bucket_ids": encode_list(condition.get("bucket_ids", [])),
        "direction": condition.get("direction", ""),
        "mechanism_hint": condition.get("mechanism_hint", ""),
        "feature_count": condition.get("feature_count", len(condition.get("features_used", []))),
        "sample_count": metrics.get("sample_count", 0),
        "raw_bucket_match_count": metrics.get("raw_bucket_match_count", metrics.get("sample_count", 0)),
        "valid_net_r_count": metrics.get("valid_net_r_count", 0),
        "win_rate": metrics.get("win_rate", 0.0),
        "avg_net_r": metrics.get("avg_net_r", 0.0),
        "profit_factor": metrics.get("profit_factor", 0.0),
        "symbol_count": metrics.get("symbol_count", 0),
        "top_symbol_share": metrics.get("top_symbol_share", 1.0),
        "symbols_active": encode_list(metrics.get("symbols_active", [])),
        "directional_label_source": metrics.get("directional_label_source", directional_label_source(condition.get("direction", ""))),
        "directional_net_r_source": metrics.get("directional_net_r_source", directional_net_r_source(condition.get("direction", ""))),
        "best_net_r_used_for_metrics": str(bool(metrics.get("best_net_r_used_for_metrics", False))),
        "passed_train_gates": str(bool(passed)),
        "train_gate_blockers": encode_list(blockers),
        "evaluation_blocker": metrics.get("evaluation_blocker", ""),
    }


def write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def write_locked_candidate_jsons(candidates: List[Dict[str, Any]], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for old in output_dir.glob("*.json"):
        old.unlink()
    for candidate in candidates:
        safe_id = str(candidate.get("candidate_id", "candidate")).replace("/", "_").replace("\\", "_")
        with (output_dir / (safe_id + ".json")).open("w", encoding="utf-8") as handle:
            json.dump(candidate, handle, indent=2, sort_keys=True)


def compute_net_r_baseline(rows: List[Dict[str, str]]) -> Dict[str, Any]:
    def rate_for(column: str) -> Dict[str, Any]:
        vals = [parse_float(row.get(column)) for row in rows]
        vals = [v for v in vals if v is not None and v != 0]
        if not vals:
            return {"count": 0, "positive_rate": 0.0}
        return {"count": len(vals), "positive_rate": round(sum(1 for v in vals if v > 0) / len(vals), 6)}
    best = rate_for(BEST_NET_R_COL)
    long = rate_for(LONG_NET_R_COL)
    short = rate_for(SHORT_NET_R_COL)
    return {
        "train_best_net_r_positive_rate_diagnostic_only": best["positive_rate"],
        "train_best_net_r_count_diagnostic_only": best["count"],
        "train_long_net_r_positive_rate": long["positive_rate"],
        "train_long_net_r_count": long["count"],
        "train_short_net_r_positive_rate": short["positive_rate"],
        "train_short_net_r_count": short["count"],
    }


def build_artifact_manifest(paths: List[Path]) -> Dict[str, Any]:
    artifacts = []
    for path in paths:
        if path.exists():
            artifacts.append({
                "path": str(path),
                "size_bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "",
            })
    return {
        "manifest_created_utc": _utc_now(),
        "artifact_count": len(artifacts),
        "artifacts": artifacts,
    }


def run_train_candidate_builder(root: Path = Path("."), overwrite_output: bool = False, progress: bool = False) -> Dict[str, Any]:
    root = Path(root)
    memory_dir = root / MEMORY_R56
    memory_dir.mkdir(parents=True, exist_ok=True)

    filtered_path = root / OUTPUT_R56_3
    dataset_path, dataset_resolver_used = resolve_dataset_path(root)
    output_candidates = root / OUTPUT_R56_4
    evaluations_path = root / EVALUATIONS_R56_4
    rejected_path = root / REJECTED_R56_4
    locked_json_dir = root / LOCKED_JSON_DIR_R56_4
    report_path = root / REPORT_R56_4
    manifest_path = root / MANIFEST_R56_4

    blockers: List[str] = []
    if output_candidates.exists() and not overwrite_output:
        blockers.append("OUTPUT_EXISTS_USE_OVERWRITE_OUTPUT")

    conditions = load_filtered_conditions(filtered_path)
    source_r56_3_filtered_conditions_loaded = bool(conditions)
    if not source_r56_3_filtered_conditions_loaded:
        blockers.append("SOURCE_R56_3_FILTERED_CONDITIONS_MISSING_OR_EMPTY")

    train_rows: List[Dict[str, str]] = []
    total_row_count = 0
    train_row_count = 0
    holdout_row_count = 0
    if dataset_path.exists() and dataset_path.is_file() and dataset_path.stat().st_size > 0:
        train_rows, total_row_count, train_row_count, holdout_row_count = load_train_rows_only(dataset_path, TRAIN_SHARE)
    else:
        blockers.append("SOURCE_R55_1_DATASET_MISSING_OR_EMPTY")

    column_blockers: List[str] = []
    if train_rows and conditions:
        column_blockers = validate_train_dataset_columns(train_rows, conditions)
        blockers.extend(column_blockers)
    elif not train_rows:
        blockers.append("TRAIN_PARTITION_EMPTY")

    evaluations: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    locked_candidates: List[Dict[str, Any]] = []
    blocker_counter: Counter = Counter()

    if not blockers:
        for condition in conditions:
            metrics = evaluate_condition_on_train(condition, train_rows)
            passed, gate_blockers = apply_train_gates(metrics)
            if metrics.get("evaluation_blocker"):
                gate_blockers = list(gate_blockers) + [str(metrics["evaluation_blocker"])]
            for gate_blocker in gate_blockers:
                blocker_counter[gate_blocker] += 1
            evaluations.append(_evaluation_csv_row(condition, metrics, passed, gate_blockers))
            if passed:
                locked_candidates.append(lock_candidate(condition, metrics))
            else:
                rejected_row = _evaluation_csv_row(condition, metrics, False, gate_blockers)
                rejected.append(rejected_row)

    oos_eligible_candidate_count = len(locked_candidates)
    if not blockers and oos_eligible_candidate_count < 1:
        blockers.append("OOS_ELIGIBLE_CANDIDATE_COUNT_BELOW_1")

    all_candidates_holdout_seen_false = all(not parse_bool(c.get("holdout_seen_at_lock")) for c in locked_candidates)
    all_rule_hashes_sha256 = all(str(c.get("rule_hash", "")).startswith("sha256:") for c in locked_candidates)
    if locked_candidates and not all_candidates_holdout_seen_false:
        blockers.append("LOCKED_CANDIDATE_HOLDOUT_SEEN_TRUE")
    if locked_candidates and not all_rule_hashes_sha256:
        blockers.append("LOCKED_CANDIDATE_RULE_HASH_INVALID")

    r56_4_passed = len(blockers) == 0 and oos_eligible_candidate_count >= 1
    status = "TRAIN_CANDIDATE_BUILDER_COMPLETED" if r56_4_passed else "TRAIN_CANDIDATE_BUILDER_HELD_FOR_REPAIR"
    decision = (
        "TRAIN_CANDIDATE_BUILDER_READY_FOR_R56_5_OOS_WALK_FORWARD_VALIDATOR_NO_ACTIVATION"
        if r56_4_passed else
        "TRAIN_CANDIDATE_BUILDER_BLOCKED_NO_NEXT_STEP"
    )

    candidate_fieldnames = [
        "candidate_id", "features_used", "bucket_ids", "direction", "mechanism_hint", "economic_rationale",
        "source_condition_hash", "rule_hash", "train_win_rate", "train_avg_net_r", "train_profit_factor",
        "train_sample_count", "train_valid_net_r_count", "train_symbol_count", "train_top_symbol_share",
        "train_symbols_active", "directional_label_source", "directional_net_r_source", "best_net_r_used_for_metrics",
        "locked_at_utc", "oos_validated", "parameter_tuning_on_oos", "holdout_seen_at_lock",
    ]
    evaluation_fieldnames = [
        "condition_id", "features_used", "bucket_ids", "direction", "mechanism_hint", "feature_count",
        "sample_count", "raw_bucket_match_count", "valid_net_r_count", "win_rate", "avg_net_r", "profit_factor", "symbol_count",
        "top_symbol_share", "symbols_active", "directional_label_source", "directional_net_r_source", "best_net_r_used_for_metrics",
        "passed_train_gates", "train_gate_blockers", "evaluation_blocker",
    ]

    write_csv(output_candidates, [_candidate_csv_row(c) for c in locked_candidates], candidate_fieldnames)
    write_csv(evaluations_path, evaluations, evaluation_fieldnames)
    write_csv(rejected_path, rejected, evaluation_fieldnames)
    write_locked_candidate_jsons(locked_candidates, locked_json_dir)

    artifact_paths = [output_candidates, evaluations_path, rejected_path]
    for json_path in sorted(locked_json_dir.glob("*.json")):
        artifact_paths.append(json_path)
    manifest = build_artifact_manifest(artifact_paths)
    with manifest_path.open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, sort_keys=True)

    train_net_r_baseline = compute_net_r_baseline(train_rows) if train_rows else {}

    report: Dict[str, Any] = {
        "r56_4_status": status,
        "r56_4_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "source_r56_3_filtered_conditions_loaded": source_r56_3_filtered_conditions_loaded,
        "filtered_condition_count": len(conditions),
        "dataset_path": str(dataset_path.relative_to(root) if dataset_path.is_absolute() and root.is_absolute() and str(dataset_path).startswith(str(root)) else dataset_path),
        "dataset_resolver_used": dataset_resolver_used,
        "total_row_count": total_row_count,
        "train_row_count": train_row_count,
        "holdout_row_count_recorded_not_evaluated": holdout_row_count,
        "train_share": TRAIN_SHARE,
        "chronological_train_split_used": True,
        "train_rows_materialized": True,
        "holdout_rows_materialized": False,
        "holdout_evaluated": False,
        "holdout_used_for_selection": False,
        "column_alias_map_applied": True,
        "label_source": "long_label_OR_short_label_BY_CONDITION_DIRECTION",
        "net_r_source": "long_net_r_OR_short_net_r_BY_CONDITION_DIRECTION",
        "directional_label_columns_applied": True,
        "directional_net_r_applied": True,
        "best_net_r_used_for_train_metrics": False,
        **train_net_r_baseline,
        "symbol_source": SYMBOL_COL,
        "timestamp_source": TIMESTAMP_COL,
        "evaluated_condition_count": len(evaluations),
        "oos_eligible_candidate_count": oos_eligible_candidate_count,
        "rejected_train_candidate_count": len(rejected),
        "candidate_locked_json_count": len(locked_candidates),
        "all_candidates_holdout_seen_at_lock_false": all_candidates_holdout_seen_false,
        "all_rule_hashes_sha256": all_rule_hashes_sha256,
        "win_rate_gate_threshold": TRAIN_WIN_RATE_MIN,
        "net_r_gate_threshold": TRAIN_NET_R_MIN,
        "profit_factor_gate_threshold": TRAIN_PF_MIN,
        "sample_count_gate_threshold": TRAIN_SAMPLE_COUNT_MIN,
        "symbol_count_gate_threshold": TRAIN_SYMBOL_COUNT_MIN,
        "top_symbol_share_gate_threshold": TRAIN_TOP_SYMBOL_SHARE_MAX,
        "train_gate_blocker_counts": dict(sorted(blocker_counter.items())),
        "candidate_output_created": output_candidates.exists(),
        "evaluation_output_created": evaluations_path.exists(),
        "rejected_output_created": rejected_path.exists(),
        "locked_candidate_json_created": len(locked_candidates) > 0,
        "artifact_manifest_created": manifest_path.exists(),
        **SAFETY_FLAGS,
        "r56_4_passed": r56_4_passed,
        "next_step_allowed": "r56.5_OOS_WALK_FORWARD_VALIDATOR_NO_ACTIVATION" if r56_4_passed else "BLOCKED",
        "blocker_summary": blockers,
    }
    with report_path.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, sort_keys=True)

    return report


REPORT_PRINT_KEYS = [
    "r56_4_status", "r56_4_decision", "version", "source_r56_3_filtered_conditions_loaded",
    "filtered_condition_count", "dataset_path", "total_row_count", "train_row_count",
    "holdout_row_count_recorded_not_evaluated", "holdout_rows_materialized", "holdout_evaluated",
    "holdout_used_for_selection", "column_alias_map_applied", "label_source", "net_r_source",
    "directional_net_r_applied", "best_net_r_used_for_train_metrics",
    "evaluated_condition_count", "oos_eligible_candidate_count", "rejected_train_candidate_count",
    "candidate_locked_json_count", "all_candidates_holdout_seen_at_lock_false", "all_rule_hashes_sha256",
    "dataset_read", "network_used", "paper_start_allowed", "real_order_request_created", "live_trading",
    "r56_4_passed", "next_step_allowed", "blocker_summary",
]


def format_report_lines(report: Dict[str, Any]) -> List[str]:
    return [f"{key}={report.get(key)}" for key in REPORT_PRINT_KEYS]
