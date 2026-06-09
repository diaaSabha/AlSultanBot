import ast
import csv
import hashlib
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.56-r56.5-r1"
STEP_NAME = "OOS Walk-Forward Validator / Directional Net-R Repair / Holdout First-and-Only Read / No Tuning / No Activation"

try:
    from research.auto_edge_discovery_engine_r56 import (  # type: ignore
        DEFAULT_OUTPUT_DIR as _R56_MEMORY_DIR,
        TRAIN_SHARE as _TRAIN_SHARE,
        OOS_WIN_RATE_MIN as _OOS_WIN_RATE_MIN,
        OOS_NET_R_MIN as _OOS_NET_R_MIN,
        OOS_PF_MIN as _OOS_PF_MIN,
        OOS_SAMPLE_COUNT_MIN as _OOS_SAMPLE_COUNT_MIN,
        OOS_WINDOWS_PASS_MIN as _OOS_WINDOWS_PASS_MIN,
        OOS_WINDOWS_TOTAL as _OOS_WINDOWS_TOTAL,
        MAX_CONDITION_FEATURES as _MAX_CONDITION_FEATURES,
    )
except Exception:
    _R56_MEMORY_DIR = Path("memory/auto_edge_discovery_engine_r56")
    _TRAIN_SHARE = 0.70
    _OOS_WIN_RATE_MIN = 0.50
    _OOS_NET_R_MIN = 0.0
    _OOS_PF_MIN = 1.00
    _OOS_SAMPLE_COUNT_MIN = 100
    _OOS_WINDOWS_PASS_MIN = 3
    _OOS_WINDOWS_TOTAL = 6
    _MAX_CONDITION_FEATURES = 3

MEMORY_R56 = Path(_R56_MEMORY_DIR)
TRAIN_SHARE = float(_TRAIN_SHARE)
OOS_WIN_RATE_MIN = float(_OOS_WIN_RATE_MIN)
OOS_NET_R_MIN = float(_OOS_NET_R_MIN)
OOS_PF_MIN = float(_OOS_PF_MIN)
OOS_SAMPLE_COUNT_MIN = int(_OOS_SAMPLE_COUNT_MIN)
OOS_WINDOWS_PASS_MIN = int(_OOS_WINDOWS_PASS_MIN)
OOS_WINDOWS_TOTAL = int(_OOS_WINDOWS_TOTAL)
MAX_CONDITION_FEATURES = int(_MAX_CONDITION_FEATURES)

R55_1_MEMORY_DIR = Path("memory/bybit_expanded_derivatives_dataset_builder_r55_1")
DATASET_PATH = R55_1_MEMORY_DIR / "r55_1_bybit_expanded_derivatives_feature_dataset.csv"
LEGACY_DATASET_PATH = R55_1_MEMORY_DIR / "r55_1_bybit_augmented_feature_dataset.csv"

OUTPUT_R56_4 = MEMORY_R56 / "r56_4_oos_eligible_candidates.csv"
LOCKED_JSON_DIR_R56_4 = MEMORY_R56 / "r56_4_locked_candidates"
OUTPUT_R56_5 = MEMORY_R56 / "r56_5_validated_edge_catalog.csv"
REJECTED_R56_5 = MEMORY_R56 / "r56_5_rejected_oos_candidates.csv"
WINDOW_RESULTS_R56_5 = MEMORY_R56 / "r56_5_oos_window_results.csv"
OOS_EVALUATIONS_R56_5 = MEMORY_R56 / "r56_5_oos_candidate_evaluations.csv"
POLICY_DIR_R56_5 = MEMORY_R56 / "r56_5_edge_signal_policies"
REPORT_R56_5 = MEMORY_R56 / "r56_5_oos_walk_forward_validator_report.json"
MANIFEST_R56_5 = MEMORY_R56 / "r56_5_artifact_manifest.json"

# r55.1 physical schema consumed after r56.5 label-bias diagnosis.
# best_net_r is a biased best-direction field and is diagnostic-only here.
BEST_NET_R_COL = "best_net_r"
LONG_NET_R_COL = "long_net_r"
SHORT_NET_R_COL = "short_net_r"
LABEL_COL = "directional_net_r_SIGN_WIN_LOSS"
NET_R_COL = "directional_long_short_net_r"
SYMBOL_COL = "symbol"
TIMESTAMP_COL = "open_time_ms"

# Logical feature names in r56.2/r56.3/r56.4 conditions -> actual r55.1 dataset columns.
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
    "holdout_first_and_only_read": True,
    "holdout_materialized": True,
    "holdout_used_for_selection": False,
    "parameter_tuning_on_oos": False,
    "thresholds_modified_after_oos": False,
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


def encode_list(values: Iterable[Any]) -> str:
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
    net_r = parse_float(value)
    if net_r is None:
        return None
    if net_r > 0:
        return 1
    if net_r < 0:
        return -1
    return 0


def directional_net_r_source(direction: str) -> str:
    direction = str(direction).strip().upper()
    if direction == "LONG":
        return LONG_NET_R_COL
    if direction == "SHORT":
        return SHORT_NET_R_COL
    return ""


def _get_directional_net_r(row: Dict[str, str], direction: str) -> Optional[float]:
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


def load_holdout_rows_only(dataset_path: Path, train_share: float = TRAIN_SHARE) -> Tuple[List[Dict[str, str]], int, int, int]:
    """Materialize only the chronological Holdout partition for the first and only OOS validation read."""
    total_rows = count_csv_rows(dataset_path)
    train_row_count = int(total_rows * train_share)
    holdout_row_count = max(total_rows - train_row_count, 0)
    holdout_rows: List[Dict[str, str]] = []
    if total_rows == 0:
        return holdout_rows, total_rows, train_row_count, holdout_row_count
    with dataset_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for idx, row in enumerate(reader):
            if idx < train_row_count:
                continue
            holdout_rows.append(row)
    return holdout_rows, total_rows, train_row_count, holdout_row_count


def load_locked_candidates(csv_path: Path, json_dir: Path) -> Tuple[List[Dict[str, Any]], str]:
    rows: List[Dict[str, Any]] = []
    if csv_path.exists() and csv_path.is_file() and csv_path.stat().st_size > 0:
        with csv_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                rows.append(normalize_locked_candidate(row))
        return rows, str(csv_path)
    if json_dir.exists() and json_dir.is_dir():
        for path in sorted(json_dir.glob("*.json")):
            try:
                with path.open("r", encoding="utf-8") as handle:
                    payload = json.load(handle)
                rows.append(normalize_locked_candidate(payload))
            except Exception:
                continue
        return rows, str(json_dir)
    return [], str(csv_path)


def normalize_locked_candidate(row: Dict[str, Any]) -> Dict[str, Any]:
    features = parse_jsonish_list(row.get("features_used"))
    bucket_ids = parse_jsonish_list(row.get("bucket_ids"))
    symbols = parse_jsonish_list(row.get("train_symbols_active"))
    return {
        **row,
        "candidate_id": str(row.get("candidate_id") or row.get("condition_id") or "").strip(),
        "features_used": features,
        "bucket_ids": bucket_ids,
        "direction": str(row.get("direction", "")).strip().upper(),
        "mechanism_hint": str(row.get("mechanism_hint", "")).strip(),
        "economic_rationale": str(row.get("economic_rationale", "")).strip(),
        "rule_hash": str(row.get("rule_hash", "")).strip(),
        "source_condition_hash": str(row.get("source_condition_hash", "")).strip(),
        "train_symbols_active": symbols,
        "holdout_seen_at_lock": parse_bool(row.get("holdout_seen_at_lock")),
        "parameter_tuning_on_oos": parse_bool(row.get("parameter_tuning_on_oos")),
        "oos_validated": parse_bool(row.get("oos_validated")),
        "directional_net_r_source": str(row.get("directional_net_r_source", "")).strip(),
        "best_net_r_used_for_metrics": parse_bool(row.get("best_net_r_used_for_metrics")),
    }


def validate_holdout_dataset_columns(holdout_rows: List[Dict[str, str]], candidates: List[Dict[str, Any]]) -> List[str]:
    if not holdout_rows:
        return ["HOLDOUT_DATASET_EMPTY"]
    columns = set(holdout_rows[0].keys())
    required = {SYMBOL_COL, TIMESTAMP_COL, LONG_NET_R_COL, SHORT_NET_R_COL}
    for candidate in candidates:
        for feature in candidate.get("features_used", []):
            required.add(COLUMN_ALIAS_MAP.get(feature, feature))
    missing = sorted(required - columns)
    return ["MISSING_COLUMN:" + col for col in missing]


def build_oos_windows(holdout_rows: List[Dict[str, str]], n_windows: int = OOS_WINDOWS_TOTAL) -> List[Dict[str, Any]]:
    n = len(holdout_rows)
    windows: List[Dict[str, Any]] = []
    previous_end = 0
    for k in range(1, n_windows + 1):
        end_idx = int(n * k / n_windows)
        if k == n_windows:
            end_idx = n
        if end_idx < previous_end:
            raise ValueError("OOS windows are not expanding chronologically")
        windows.append({
            "window_id": "W" + str(k).zfill(2),
            "rows": holdout_rows[:end_idx],
            "row_count": end_idx,
            "start_index": 0,
            "end_index_exclusive": end_idx,
        })
        previous_end = end_idx
    return windows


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


def evaluate_condition_on_rows(condition: Dict[str, Any], rows: List[Dict[str, str]]) -> Dict[str, Any]:
    direction = str(condition.get("direction", "")).strip().upper()
    features = list(condition.get("features_used", []))
    bucket_ids = list(condition.get("bucket_ids", []))
    if len(features) != len(bucket_ids):
        return empty_metrics(direction, "FEATURE_BUCKET_LENGTH_MISMATCH")
    if len(features) > MAX_CONDITION_FEATURES:
        return empty_metrics(direction, "COMPLEXITY_EXCEEDS_3_FEATURES")

    matching: List[Dict[str, str]] = []
    for row in rows:
        if _row_matches_buckets(row, features, bucket_ids):
            matching.append(row)

    n = len(matching)
    if n == 0:
        return empty_metrics(direction, "ZERO_MATCHING_SAMPLES")

    net_r_vals: List[float] = []
    evaluated_symbols: List[str] = []
    wins = 0
    losses = 0
    for row in matching:
        net_r = _get_directional_net_r(row, direction)
        label = parse_label(net_r)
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
        metrics = empty_metrics(direction, "NO_VALID_DIRECTIONAL_NET_R_VALUES")
        metrics["raw_bucket_match_count"] = n
        return metrics

    win_rate = wins / valid_n
    avg_net_r = sum(net_r_vals) / valid_n
    gross_profit = sum(max(v, 0.0) for v in net_r_vals)
    gross_loss = abs(sum(min(v, 0.0) for v in net_r_vals))
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else 999.0
    symbol_counts = Counter(symbol for symbol in evaluated_symbols if symbol)
    symbol_count = len(symbol_counts)
    top_symbol_share = (max(symbol_counts.values()) / valid_n) if symbol_counts and valid_n > 0 else 1.0

    return {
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
        "directional_net_r_source": directional_net_r_source(direction),
        "best_net_r_used_for_metrics": False,
        "evaluation_blocker": "",
    }


def empty_metrics(direction: str, blocker: str) -> Dict[str, Any]:
    return {
        "direction": direction,
        "sample_count": 0,
        "raw_bucket_match_count": 0,
        "valid_net_r_count": 0,
        "win_count": 0,
        "loss_count": 0,
        "win_rate": 0.0,
        "avg_net_r": 0.0,
        "profit_factor": 0.0,
        "gross_profit_r": 0.0,
        "gross_loss_r": 0.0,
        "symbol_count": 0,
        "top_symbol_share": 1.0,
        "symbols_active": [],
        "directional_net_r_source": directional_net_r_source(direction),
        "best_net_r_used_for_metrics": False,
        "evaluation_blocker": blocker,
    }


def _condition_rule_hash_payload(condition: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "features_used": list(condition.get("features_used", [])),
        "bucket_ids": list(condition.get("bucket_ids", [])),
        "direction": condition.get("direction", ""),
        "mechanism_hint": condition.get("mechanism_hint", ""),
    }


def compute_rule_hash(condition: Dict[str, Any]) -> str:
    payload = _condition_rule_hash_payload(condition)
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def confidence_interval_95(win_rate: float, n: int) -> Tuple[float, float]:
    if n < 2:
        return 0.0, 1.0
    margin = 1.96 * math.sqrt(win_rate * (1 - win_rate) / n)
    return round(max(win_rate - margin, 0.0), 6), round(min(win_rate + margin, 1.0), 6)


def window_passed(metrics: Dict[str, Any]) -> bool:
    return (
        int(metrics.get("sample_count", 0)) >= OOS_SAMPLE_COUNT_MIN and
        float(metrics.get("win_rate", 0.0)) > OOS_WIN_RATE_MIN and
        float(metrics.get("avg_net_r", 0.0)) > OOS_NET_R_MIN and
        float(metrics.get("profit_factor", 0.0)) > OOS_PF_MIN
    )


def evaluate_candidate_oos(locked_candidate: Dict[str, Any], oos_windows: List[Dict[str, Any]]) -> Dict[str, Any]:
    blockers: List[str] = []
    expected_hash = compute_rule_hash(locked_candidate)
    rule_hash_intact = locked_candidate.get("rule_hash") == expected_hash
    if not rule_hash_intact:
        blockers.append("RULE_HASH_TAMPERED_CANDIDATE_INVALID")
    if parse_bool(locked_candidate.get("holdout_seen_at_lock")):
        blockers.append("CANDIDATE_HOLDOUT_SEEN_AT_LOCK_TRUE")
    if parse_bool(locked_candidate.get("parameter_tuning_on_oos")):
        blockers.append("CANDIDATE_PARAMETER_TUNING_ON_OOS_TRUE")
    if blockers:
        return {
            "candidate_id": locked_candidate.get("candidate_id", ""),
            "rule_hash": locked_candidate.get("rule_hash", ""),
            "expected_rule_hash": expected_hash,
            "rule_hash_intact": rule_hash_intact,
            "oos_passed": False,
            "oos_win_rate": 0.0,
            "oos_avg_net_r": 0.0,
            "oos_profit_factor": 0.0,
            "oos_sample_count": 0,
            "oos_valid_net_r_count": 0,
            "oos_windows_passed": 0,
            "oos_windows_total": len(oos_windows),
            "oos_ci_lower": 0.0,
            "oos_ci_upper": 1.0,
            "window_results": [],
            "blockers": blockers,
            "parameter_tuning_on_oos": False,
            "holdout_used_for_selection": False,
        }

    window_results: List[Dict[str, Any]] = []
    for window in oos_windows:
        metrics = evaluate_condition_on_rows(locked_candidate, window["rows"])
        passed = window_passed(metrics)
        result = {
            "candidate_id": locked_candidate.get("candidate_id", ""),
            "window_id": window["window_id"],
            "window_row_count": window["row_count"],
            "sample_count": metrics.get("sample_count", 0),
            "raw_bucket_match_count": metrics.get("raw_bucket_match_count", metrics.get("sample_count", 0)),
            "valid_net_r_count": metrics.get("valid_net_r_count", 0),
            "win_rate": metrics.get("win_rate", 0.0),
            "avg_net_r": metrics.get("avg_net_r", 0.0),
            "profit_factor": metrics.get("profit_factor", 0.0),
            "gross_profit_r": metrics.get("gross_profit_r", 0.0),
            "gross_loss_r": metrics.get("gross_loss_r", 0.0),
            "symbol_count": metrics.get("symbol_count", 0),
            "top_symbol_share": metrics.get("top_symbol_share", 1.0),
            "directional_net_r_source": metrics.get("directional_net_r_source", directional_net_r_source(locked_candidate.get("direction", ""))),
            "best_net_r_used_for_metrics": metrics.get("best_net_r_used_for_metrics", False),
            "window_passed": passed,
            "evaluation_blocker": metrics.get("evaluation_blocker", ""),
        }
        window_results.append(result)

    final = window_results[-1] if window_results else {
        "sample_count": 0,
        "raw_bucket_match_count": 0,
        "valid_net_r_count": 0,
        "win_rate": 0.0,
        "avg_net_r": 0.0,
        "profit_factor": 0.0,
    }
    windows_passed = sum(1 for w in window_results if w.get("window_passed"))
    final_sample_count = int(final.get("sample_count", 0))
    final_win_rate = float(final.get("win_rate", 0.0))
    ci_lower, ci_upper = confidence_interval_95(final_win_rate, final_sample_count)

    if final_sample_count < OOS_SAMPLE_COUNT_MIN:
        blockers.append("OOS_SAMPLE_COUNT_BELOW_" + str(OOS_SAMPLE_COUNT_MIN))
    if final_win_rate <= OOS_WIN_RATE_MIN:
        blockers.append("OOS_WIN_RATE_BELOW_FLOOR")
    if float(final.get("avg_net_r", 0.0)) <= OOS_NET_R_MIN:
        blockers.append("OOS_NET_R_NOT_POSITIVE")
    if float(final.get("profit_factor", 0.0)) <= OOS_PF_MIN:
        blockers.append("OOS_PF_BELOW_FLOOR")
    if windows_passed < OOS_WINDOWS_PASS_MIN:
        blockers.append("OOS_WINDOWS_PASSED_" + str(windows_passed) + "_BELOW_" + str(OOS_WINDOWS_PASS_MIN))

    return {
        "candidate_id": locked_candidate.get("candidate_id", ""),
        "features_used": list(locked_candidate.get("features_used", [])),
        "bucket_ids": list(locked_candidate.get("bucket_ids", [])),
        "direction": locked_candidate.get("direction", ""),
        "mechanism_hint": locked_candidate.get("mechanism_hint", ""),
        "economic_rationale": locked_candidate.get("economic_rationale", ""),
        "rule_hash": locked_candidate.get("rule_hash", ""),
        "expected_rule_hash": expected_hash,
        "rule_hash_intact": rule_hash_intact,
        "oos_passed": len(blockers) == 0,
        "oos_win_rate": final_win_rate,
        "oos_avg_net_r": float(final.get("avg_net_r", 0.0)),
        "oos_profit_factor": float(final.get("profit_factor", 0.0)),
        "oos_sample_count": final_sample_count,
        "oos_valid_net_r_count": int(final.get("valid_net_r_count", 0)),
        "oos_raw_bucket_match_count": int(final.get("raw_bucket_match_count", final.get("sample_count", 0))),
        "directional_net_r_source": directional_net_r_source(locked_candidate.get("direction", "")),
        "best_net_r_used_for_metrics": False,
        "oos_windows_passed": windows_passed,
        "oos_windows_total": len(window_results),
        "oos_ci_lower": ci_lower,
        "oos_ci_upper": ci_upper,
        "window_results": window_results,
        "blockers": blockers,
        "parameter_tuning_on_oos": False,
        "holdout_used_for_selection": False,
    }


def _catalog_row(result: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "candidate_id": result.get("candidate_id", ""),
        "features_used": encode_list(result.get("features_used", [])),
        "bucket_ids": encode_list(result.get("bucket_ids", [])),
        "direction": result.get("direction", ""),
        "mechanism_hint": result.get("mechanism_hint", ""),
        "economic_rationale": result.get("economic_rationale", ""),
        "rule_hash": result.get("rule_hash", ""),
        "rule_hash_intact": str(bool(result.get("rule_hash_intact"))),
        "oos_passed": str(bool(result.get("oos_passed"))),
        "oos_win_rate": result.get("oos_win_rate", 0.0),
        "oos_avg_net_r": result.get("oos_avg_net_r", 0.0),
        "oos_profit_factor": result.get("oos_profit_factor", 0.0),
        "oos_sample_count": result.get("oos_sample_count", 0),
        "oos_valid_net_r_count": result.get("oos_valid_net_r_count", 0),
        "oos_raw_bucket_match_count": result.get("oos_raw_bucket_match_count", result.get("oos_sample_count", 0)),
        "directional_net_r_source": result.get("directional_net_r_source", directional_net_r_source(result.get("direction", ""))),
        "best_net_r_used_for_metrics": str(bool(result.get("best_net_r_used_for_metrics", False))),
        "oos_windows_passed": result.get("oos_windows_passed", 0),
        "oos_windows_total": result.get("oos_windows_total", OOS_WINDOWS_TOTAL),
        "oos_ci_lower": result.get("oos_ci_lower", 0.0),
        "oos_ci_upper": result.get("oos_ci_upper", 1.0),
        "parameter_tuning_on_oos": str(False),
        "holdout_used_for_selection": str(False),
        "blockers": encode_list(result.get("blockers", [])),
    }


def _window_row(result: Dict[str, Any], window: Dict[str, Any]) -> Dict[str, Any]:
    row = dict(window)
    row["candidate_id"] = result.get("candidate_id", "")
    row["window_passed"] = str(bool(row.get("window_passed")))
    return row


def create_signal_policy(validated_edge: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "policy_id": "signal_policy_" + str(validated_edge.get("candidate_id", "")),
        "candidate_id": validated_edge.get("candidate_id", ""),
        "features_used": list(validated_edge.get("features_used", [])),
        "bucket_ids": list(validated_edge.get("bucket_ids", [])),
        "direction": validated_edge.get("direction", ""),
        "mechanism_hint": validated_edge.get("mechanism_hint", ""),
        "economic_rationale": validated_edge.get("economic_rationale", ""),
        "rule_hash": validated_edge.get("rule_hash", ""),
        "oos_win_rate": validated_edge.get("oos_win_rate", 0.0),
        "oos_avg_net_r": validated_edge.get("oos_avg_net_r", 0.0),
        "oos_profit_factor": validated_edge.get("oos_profit_factor", 0.0),
        "oos_sample_count": validated_edge.get("oos_sample_count", 0),
        "directional_net_r_source": validated_edge.get("directional_net_r_source", directional_net_r_source(validated_edge.get("direction", ""))),
        "best_net_r_used_for_metrics": False,
        "oos_ci_lower": validated_edge.get("oos_ci_lower", 0.0),
        "oos_ci_upper": validated_edge.get("oos_ci_upper", 1.0),
        "created_at_utc": _utc_now(),
        "policy_status": "OOS_VALIDATED_NO_ACTIVATION",
        "activation_allowed": False,
        "paper_start_allowed": False,
        "live_trading_allowed": False,
        "real_order_request_allowed": False,
        "parameter_tuning_on_oos": False,
        "holdout_used_for_selection": False,
    }


def write_signal_policies(validated_edges: List[Dict[str, Any]], policy_dir: Path) -> int:
    policy_dir.mkdir(parents=True, exist_ok=True)
    for old in policy_dir.glob("signal_policy_*.json"):
        old.unlink()
    count = 0
    for edge in validated_edges:
        safe_id = str(edge.get("candidate_id", "edge")).replace("/", "_").replace("\\", "_")
        path = policy_dir / ("signal_policy_" + safe_id + ".json")
        with path.open("w", encoding="utf-8") as handle:
            json.dump(create_signal_policy(edge), handle, indent=2, sort_keys=True)
        count += 1
    return count


def write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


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
        "holdout_best_net_r_positive_rate_diagnostic_only": best["positive_rate"],
        "holdout_best_net_r_count_diagnostic_only": best["count"],
        "holdout_long_net_r_positive_rate": long["positive_rate"],
        "holdout_long_net_r_count": long["count"],
        "holdout_short_net_r_positive_rate": short["positive_rate"],
        "holdout_short_net_r_count": short["count"],
    }


def build_artifact_manifest(paths: List[Path]) -> Dict[str, Any]:
    artifacts = []
    for path in paths:
        if path.exists() and path.is_file():
            artifacts.append({
                "path": str(path),
                "size_bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            })
    return {
        "manifest_created_utc": _utc_now(),
        "artifact_count": len(artifacts),
        "artifacts": artifacts,
    }


def run_oos_edge_validator(root: Path = Path("."), overwrite_output: bool = False, progress: bool = False) -> Dict[str, Any]:
    root = Path(root)
    memory_dir = root / MEMORY_R56
    memory_dir.mkdir(parents=True, exist_ok=True)

    output_catalog = root / OUTPUT_R56_5
    rejected_path = root / REJECTED_R56_5
    window_results_path = root / WINDOW_RESULTS_R56_5
    evaluations_path = root / OOS_EVALUATIONS_R56_5
    policy_dir = root / POLICY_DIR_R56_5
    report_path = root / REPORT_R56_5
    manifest_path = root / MANIFEST_R56_5
    blockers: List[str] = []

    if output_catalog.exists() and not overwrite_output:
        blockers.append("OUTPUT_EXISTS_USE_OVERWRITE_OUTPUT")

    candidates, candidate_source = load_locked_candidates(root / OUTPUT_R56_4, root / LOCKED_JSON_DIR_R56_4)
    source_r56_4_locked_candidates_loaded = bool(candidates)
    if not source_r56_4_locked_candidates_loaded:
        blockers.append("SOURCE_R56_4_LOCKED_CANDIDATES_MISSING_OR_EMPTY")

    dataset_path, dataset_resolver_used = resolve_dataset_path(root)
    holdout_rows: List[Dict[str, str]] = []
    total_row_count = 0
    train_row_count = 0
    holdout_row_count = 0
    if dataset_path.exists() and dataset_path.is_file() and dataset_path.stat().st_size > 0:
        holdout_rows, total_row_count, train_row_count, holdout_row_count = load_holdout_rows_only(dataset_path, TRAIN_SHARE)
    else:
        blockers.append("SOURCE_R55_1_DATASET_MISSING_OR_EMPTY")

    if holdout_rows and candidates:
        column_blockers = validate_holdout_dataset_columns(holdout_rows, candidates)
        blockers.extend(column_blockers)
    elif not holdout_rows:
        blockers.append("HOLDOUT_PARTITION_EMPTY")

    oos_windows: List[Dict[str, Any]] = []
    if holdout_rows:
        oos_windows = build_oos_windows(holdout_rows, OOS_WINDOWS_TOTAL)
        if len(oos_windows) != OOS_WINDOWS_TOTAL:
            blockers.append("OOS_WINDOW_COUNT_MISMATCH")
        if any(oos_windows[i]["row_count"] > oos_windows[i + 1]["row_count"] for i in range(len(oos_windows) - 1)):
            blockers.append("OOS_WINDOWS_NOT_EXPANDING_CHRONOLOGICALLY")

    candidate_results: List[Dict[str, Any]] = []
    validated_edges: List[Dict[str, Any]] = []
    rejected_edges: List[Dict[str, Any]] = []
    all_window_rows: List[Dict[str, Any]] = []

    if not blockers:
        for candidate in candidates:
            result = evaluate_candidate_oos(candidate, oos_windows)
            candidate_results.append(result)
            if result.get("oos_passed"):
                validated_edges.append(result)
            else:
                rejected_edges.append(result)
            for window_result in result.get("window_results", []):
                all_window_rows.append(_window_row(result, window_result))

    validated_edge_count = len(validated_edges)
    if not blockers and validated_edge_count < 1:
        blockers.append("VALIDATED_EDGE_COUNT_BELOW_1")

    rule_hash_verified_count = sum(1 for r in candidate_results if r.get("rule_hash_intact"))
    rule_hash_tampered_count = sum(1 for r in candidate_results if not r.get("rule_hash_intact"))
    all_validated_edges_hash_intact = all(bool(r.get("rule_hash_intact")) for r in validated_edges)
    all_parameter_tuning_false = all(not bool(r.get("parameter_tuning_on_oos")) for r in candidate_results)
    all_holdout_used_for_selection_false = all(not bool(r.get("holdout_used_for_selection")) for r in candidate_results)

    if validated_edges and not all_validated_edges_hash_intact:
        blockers.append("VALIDATED_EDGE_RULE_HASH_NOT_INTACT")
    if not all_parameter_tuning_false:
        blockers.append("PARAMETER_TUNING_ON_OOS_DETECTED")
    if not all_holdout_used_for_selection_false:
        blockers.append("HOLDOUT_USED_FOR_SELECTION_DETECTED")

    policy_count = write_signal_policies(validated_edges, policy_dir)

    catalog_fieldnames = [
        "candidate_id", "features_used", "bucket_ids", "direction", "mechanism_hint", "economic_rationale",
        "rule_hash", "rule_hash_intact", "oos_passed", "oos_win_rate", "oos_avg_net_r", "oos_profit_factor",
        "oos_sample_count", "oos_valid_net_r_count", "oos_raw_bucket_match_count",
        "directional_net_r_source", "best_net_r_used_for_metrics",
        "oos_windows_passed", "oos_windows_total",
        "oos_ci_lower", "oos_ci_upper", "parameter_tuning_on_oos", "holdout_used_for_selection", "blockers",
    ]
    window_fieldnames = [
        "candidate_id", "window_id", "window_row_count", "sample_count", "raw_bucket_match_count",
        "valid_net_r_count", "win_rate",
        "avg_net_r", "profit_factor", "gross_profit_r", "gross_loss_r", "symbol_count", "top_symbol_share",
        "directional_net_r_source", "best_net_r_used_for_metrics",
        "window_passed", "evaluation_blocker",
    ]

    write_csv(output_catalog, [_catalog_row(edge) for edge in validated_edges], catalog_fieldnames)
    write_csv(rejected_path, [_catalog_row(edge) for edge in rejected_edges], catalog_fieldnames)
    write_csv(evaluations_path, [_catalog_row(edge) for edge in candidate_results], catalog_fieldnames)
    write_csv(window_results_path, all_window_rows, window_fieldnames)

    artifact_paths = [output_catalog, rejected_path, evaluations_path, window_results_path]
    for policy_path in sorted(policy_dir.glob("signal_policy_*.json")):
        artifact_paths.append(policy_path)
    manifest = build_artifact_manifest(artifact_paths)
    with manifest_path.open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, sort_keys=True)

    r56_5_passed = len(blockers) == 0 and validated_edge_count >= 1
    status = "OOS_WALK_FORWARD_VALIDATOR_COMPLETED" if r56_5_passed else "OOS_WALK_FORWARD_VALIDATOR_HELD_FOR_REVIEW"
    decision = (
        "OOS_WALK_FORWARD_VALIDATOR_READY_FOR_R56_6_EDGE_CATALOG_MANAGER_NO_ACTIVATION"
        if r56_5_passed else
        "OOS_WALK_FORWARD_VALIDATOR_BLOCKED_NO_VALIDATED_EDGES_NO_ACTIVATION"
    )

    holdout_net_r_baseline = compute_net_r_baseline(holdout_rows) if holdout_rows else {}

    report: Dict[str, Any] = {
        "r56_5_status": status,
        "r56_5_decision": decision,
        "version": VERSION,
        "source_r56_4_locked_candidates_loaded": source_r56_4_locked_candidates_loaded,
        "candidate_source": candidate_source,
        "locked_candidate_count": len(candidates),
        "dataset_path": str(dataset_path.relative_to(root) if dataset_path.is_absolute() and str(dataset_path).startswith(str(root)) else dataset_path),
        "dataset_resolver_used": dataset_resolver_used,
        "total_row_count": total_row_count,
        "train_row_count_recorded_not_evaluated": train_row_count,
        "holdout_row_count": holdout_row_count,
        "holdout_rows_materialized": bool(holdout_rows),
        "holdout_first_and_only_read": True,
        "holdout_used_for_selection": False,
        "train_rows_evaluated": False,
        "label_source": "directional_long_short_net_r_SIGN_WIN_LOSS",
        "net_r_source": "long_net_r_OR_short_net_r_BY_CONDITION_DIRECTION",
        "directional_net_r_applied": True,
        "best_net_r_used_for_oos_metrics": False,
        **holdout_net_r_baseline,
        "oos_window_count": len(oos_windows),
        "oos_windows_total": OOS_WINDOWS_TOTAL,
        "oos_window_row_counts": [w["row_count"] for w in oos_windows],
        "oos_windows_expanding_chronological": all(
            oos_windows[i]["row_count"] <= oos_windows[i + 1]["row_count"] for i in range(len(oos_windows) - 1)
        ) if oos_windows else False,
        "evaluated_candidate_count": len(candidate_results),
        "validated_edge_count": validated_edge_count,
        "rejected_oos_candidate_count": len(rejected_edges),
        "rule_hash_verified_count": rule_hash_verified_count,
        "rule_hash_tampered_count": rule_hash_tampered_count,
        "all_validated_edges_rule_hash_intact": all_validated_edges_hash_intact,
        "all_validated_edges_oos_passed": all(bool(edge.get("oos_passed")) for edge in validated_edges),
        "all_parameter_tuning_on_oos_false": all_parameter_tuning_false,
        "all_holdout_used_for_selection_false": all_holdout_used_for_selection_false,
        "signal_policy_json_count": policy_count,
        "oos_win_rate_min": OOS_WIN_RATE_MIN,
        "oos_net_r_min": OOS_NET_R_MIN,
        "oos_profit_factor_min": OOS_PF_MIN,
        "oos_sample_count_min": OOS_SAMPLE_COUNT_MIN,
        "oos_windows_pass_min": OOS_WINDOWS_PASS_MIN,
        "parameter_tuning_on_oos": False,
        "thresholds_modified_after_oos": False,
        "dataset_read": True,
        "network_used": False,
        "paper_start_allowed": False,
        "real_order_request_created": False,
        "live_trading": False,
        "r56_5_passed": r56_5_passed,
        "next_step_allowed": "r56.6_EDGE_CATALOG_MANAGER_NO_ACTIVATION" if r56_5_passed else "BLOCKED",
        "blocker_summary": blockers,
    }
    report.update(SAFETY_FLAGS)

    with report_path.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, sort_keys=True)

    if progress:
        for key in [
            "r56_5_status", "r56_5_decision", "version", "source_r56_4_locked_candidates_loaded",
            "locked_candidate_count", "dataset_path", "total_row_count", "train_row_count_recorded_not_evaluated",
            "holdout_row_count", "holdout_first_and_only_read", "label_source", "net_r_source",
            "directional_net_r_applied", "best_net_r_used_for_oos_metrics", "oos_window_count", "evaluated_candidate_count",
            "validated_edge_count", "rejected_oos_candidate_count", "rule_hash_verified_count", "rule_hash_tampered_count",
            "all_parameter_tuning_on_oos_false", "all_holdout_used_for_selection_false", "signal_policy_json_count",
            "network_used", "paper_start_allowed", "real_order_request_created", "live_trading", "r56_5_passed",
            "next_step_allowed", "blocker_summary",
        ]:
            print(f"{key}={report.get(key)}")

    return report
