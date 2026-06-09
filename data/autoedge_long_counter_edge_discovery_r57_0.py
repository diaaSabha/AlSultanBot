"""AlSultanBot r57.0 - AutoEdge LONG Counter-Edge Discovery.

Research-only module. It consumes the r56.16 24h paper lifecycle review and
performs a LONG-only train-partition search with holdout validation. It does not
fetch data, does not create paper/real orders, and does not modify the existing
SHORT runtime edges.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.57-r57.0"
STEP_NAME = "AutoEdge LONG Counter-Edge Discovery"
DEFAULT_ROOT = Path(".")
DEFAULT_MEMORY_SUBDIR = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_R56_16_REPORT = "r56_16_24h_paper_lifecycle_observation_review_report.json"
R56_15_CLOSED_OBS = "r56_15_r3_closed_observations.csv"
DEFAULT_DATASET_CANDIDATES = [
    Path("memory") / "bybit_expanded_derivatives_dataset_builder_r55_1" / "r55_1_bybit_expanded_derivatives_feature_dataset.csv",
    Path("memory") / "bybit_expanded_derivatives_dataset_builder_r55" / "r55_1_bybit_expanded_derivatives_feature_dataset.csv",
    Path("memory") / "auto_edge_discovery_engine_r56" / "r56_1_feature_importance_dataset.csv",
    Path("memory") / "auto_edge_discovery_engine_r56" / "r56_feature_dataset.csv",
]

REPORT_NAME = "r57_0_autoedge_long_counter_edge_discovery_report.json"
TRAIN_CANDIDATES_NAME = "r57_0_long_candidates_train.csv"
HOLDOUT_CANDIDATES_NAME = "r57_0_long_candidates_holdout.csv"
PORTFOLIO_OVERLAP_NAME = "r57_0_long_portfolio_overlap_review.csv"
READINESS_NAME = "r57_0_long_counter_edge_readiness.csv"
SEARCH_SPACE_NAME = "r57_0_frozen_long_search_space.csv"

SAFETY_FALSE_FIELDS = {
    "paper_order_request_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading": False,
    "live_trading_enabled": False,
    "order_endpoint_used": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "api_key_required": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
    "short_edge_runtime_modified": False,
    "existing_short_edges_modified": False,
    "risk_percent_increase_applied": False,
    "capital_runtime_change_allowed": False,
}

LONG_NET_R_ALIASES = [
    "long_net_r", "net_r_long", "long_return_r", "long_outcome_r", "long_r",
    "long_label_net_r", "long_realized_r", "long_pnl_r", "best_long_net_r",
]
TIMESTAMP_ALIASES = ["timestamp", "timestamp_utc", "time", "open_time", "datetime", "date", "event_time"]
SYMBOL_ALIASES = ["symbol", "ticker", "asset"]
DIRECTION_ALIASES = ["direction", "side", "trade_direction"]
GENERIC_NET_R_ALIASES = ["net_r", "pnl_r", "outcome_r", "realized_r"]

FEATURE_ALIASES: Dict[str, List[str]] = {
    "funding_rate": ["funding_rate", "funding", "fundingrate"],
    "funding_zscore": ["funding_zscore", "funding_z", "funding_rate_zscore", "funding_rate_z"],
    "open_interest_change": ["open_interest_change", "oi_change", "oi_change_pct", "open_interest_delta", "oi_delta"],
    "rsi": ["rsi", "rsi_14", "rsi14"],
    "price_return": ["price_return", "return", "ret", "close_return", "pct_change", "price_change_pct"],
    "volume_ratio": ["volume_ratio", "vol_ratio", "volume_zscore", "volume_z", "volume_change"],
    "liquidation_proxy": ["liquidation_proxy", "liq_proxy", "liquidation_pressure", "liquidations", "long_short_liq_proxy"],
    "adx": ["adx", "adx_14", "adx14"],
    "atr_pct": ["atr_pct", "atr_percent", "atrp", "atr_ratio"],
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def to_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        if math.isfinite(float(value)):
            return float(value)
        return None
    text = str(value).strip().replace("%", "")
    if text == "" or text.lower() in {"none", "nan", "null"}:
        return None
    try:
        val = float(text)
    except ValueError:
        return None
    return val if math.isfinite(val) else None


def read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)


def write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Optional[Sequence[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        keys: List[str] = []
        for row in rows:
            for key in row.keys():
                if key not in keys:
                    keys.append(key)
        fieldnames = keys
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def read_csv_rows(path: Path) -> List[Dict[str, Any]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def normalize_name(name: str) -> str:
    return "".join(ch for ch in name.lower() if ch.isalnum())


def resolve_column(columns: Sequence[str], aliases: Sequence[str], *, forbid: Sequence[str] = ()) -> Optional[str]:
    if not columns:
        return None
    normalized = {normalize_name(col): col for col in columns}
    forbidden = {normalize_name(item) for item in forbid}
    for alias in aliases:
        key = normalize_name(alias)
        if key in normalized and key not in forbidden:
            return normalized[key]
    for col in columns:
        ncol = normalize_name(col)
        if ncol in forbidden:
            continue
        for alias in aliases:
            nalias = normalize_name(alias)
            if nalias and (nalias in ncol or ncol in nalias):
                return col
    return None


def percentile(values: Sequence[float], q: float) -> Optional[float]:
    clean = sorted(v for v in values if math.isfinite(v))
    if not clean:
        return None
    if len(clean) == 1:
        return clean[0]
    pos = (len(clean) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return clean[lo]
    return clean[lo] + (clean[hi] - clean[lo]) * (pos - lo)


def max_drawdown(values: Sequence[float]) -> float:
    peak = 0.0
    equity = 0.0
    max_dd = 0.0
    for value in values:
        equity += value
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
    return round(max_dd, 6)


@dataclass(frozen=True)
class CandidateSpec:
    candidate_id: str
    family: str
    description: str
    required_features: Tuple[str, ...]
    condition: Callable[[Dict[str, Optional[float]]], bool]
    frozen_thresholds: Dict[str, Any]


def resolve_feature_map(columns: Sequence[str]) -> Dict[str, Optional[str]]:
    return {name: resolve_column(columns, aliases) for name, aliases in FEATURE_ALIASES.items()}


def row_features(row: Dict[str, Any], feature_map: Dict[str, Optional[str]]) -> Dict[str, Optional[float]]:
    return {name: to_float(row.get(column)) if column else None for name, column in feature_map.items()}


def has_required_features(spec: CandidateSpec, feature_map: Dict[str, Optional[str]]) -> bool:
    return all(feature_map.get(feature) for feature in spec.required_features)


def build_search_space(train_rows: Sequence[Dict[str, Any]], feature_map: Dict[str, Optional[str]]) -> List[CandidateSpec]:
    values: Dict[str, List[float]] = {name: [] for name in feature_map}
    for row in train_rows:
        feats = row_features(row, feature_map)
        for key, val in feats.items():
            if val is not None:
                values[key].append(val)

    def q(feature: str, prob: float, fallback: float) -> float:
        return percentile(values.get(feature, []), prob) if percentile(values.get(feature, []), prob) is not None else fallback

    funding_low = q("funding_rate", 0.20, -0.0001)
    funding_extreme = q("funding_rate", 0.10, -0.0002)
    funding_z_low = q("funding_zscore", 0.20, -0.75)
    funding_z_extreme = q("funding_zscore", 0.10, -1.25)
    oi_high = q("open_interest_change", 0.65, 0.0)
    rsi_low = q("rsi", 0.25, 35.0)
    rsi_extreme = q("rsi", 0.15, 30.0)
    price_drop = q("price_return", 0.20, -0.001)
    price_rise = q("price_return", 0.75, 0.001)
    vol_high = q("volume_ratio", 0.65, 1.0)
    liq_high = q("liquidation_proxy", 0.70, 0.0)
    adx_mid = q("adx", 0.50, 20.0)

    specs: List[CandidateSpec] = []

    specs.append(CandidateSpec(
        "LONG_FUNDING_EXTREME_SHORT_01",
        "LONG_FUNDING_EXTREME_SHORT",
        "Long only when funding is deeply negative and OI is not weak.",
        ("funding_rate", "open_interest_change"),
        lambda f, fr=funding_extreme, oi=oi_high: (f["funding_rate"] is not None and f["open_interest_change"] is not None and f["funding_rate"] <= fr and f["open_interest_change"] >= oi),
        {"funding_rate_lte": funding_extreme, "open_interest_change_gte": oi_high},
    ))
    specs.append(CandidateSpec(
        "LONG_FUNDING_ZSCORE_EXTREME_02",
        "LONG_FUNDING_EXTREME_SHORT",
        "Long only when funding z-score is in the lowest train quantile.",
        ("funding_zscore",),
        lambda f, fz=funding_z_extreme: (f["funding_zscore"] is not None and f["funding_zscore"] <= fz),
        {"funding_zscore_lte": funding_z_extreme},
    ))
    specs.append(CandidateSpec(
        "LONG_FUNDING_NEGATIVE_RSI_03",
        "LONG_FUNDING_EXTREME_SHORT",
        "Long only when funding is negative and RSI is depressed.",
        ("funding_rate", "rsi"),
        lambda f, fr=funding_low, rsi=rsi_low: (f["funding_rate"] is not None and f["rsi"] is not None and f["funding_rate"] <= fr and f["rsi"] <= rsi),
        {"funding_rate_lte": funding_low, "rsi_lte": rsi_low},
    ))
    specs.append(CandidateSpec(
        "LONG_OVERSOLD_RSI_REVERSAL_01",
        "LONG_OVERSOLD_RSI_REVERSAL",
        "Long only after oversold RSI and prior price drop.",
        ("rsi", "price_return"),
        lambda f, rsi=rsi_extreme, pr=price_drop: (f["rsi"] is not None and f["price_return"] is not None and f["rsi"] <= rsi and f["price_return"] <= pr),
        {"rsi_lte": rsi_extreme, "price_return_lte": price_drop},
    ))
    specs.append(CandidateSpec(
        "LONG_LIQUIDATION_CASCADE_01",
        "LONG_LIQUIDATION_CASCADE_LONG",
        "Long only when liquidation proxy and volume expansion are high after stress.",
        ("liquidation_proxy", "volume_ratio"),
        lambda f, liq=liq_high, vol=vol_high: (f["liquidation_proxy"] is not None and f["volume_ratio"] is not None and f["liquidation_proxy"] >= liq and f["volume_ratio"] >= vol),
        {"liquidation_proxy_gte": liq_high, "volume_ratio_gte": vol_high},
    ))
    specs.append(CandidateSpec(
        "LONG_LIQUIDATION_DROP_CONFIRM_02",
        "LONG_LIQUIDATION_CASCADE_LONG",
        "Long only when liquidations coincide with a negative price impulse.",
        ("liquidation_proxy", "price_return"),
        lambda f, liq=liq_high, pr=price_drop: (f["liquidation_proxy"] is not None and f["price_return"] is not None and f["liquidation_proxy"] >= liq and f["price_return"] <= pr),
        {"liquidation_proxy_gte": liq_high, "price_return_lte": price_drop},
    ))
    specs.append(CandidateSpec(
        "LONG_BULL_SPIKE_CONFIRMATION_01",
        "LONG_BULL_SPIKE_CONFIRMATION",
        "Long only when price and volume confirm upward continuation.",
        ("price_return", "volume_ratio"),
        lambda f, pr=price_rise, vol=vol_high: (f["price_return"] is not None and f["volume_ratio"] is not None and f["price_return"] >= pr and f["volume_ratio"] >= vol),
        {"price_return_gte": price_rise, "volume_ratio_gte": vol_high},
    ))
    specs.append(CandidateSpec(
        "LONG_TREND_REVERSAL_ADX_01",
        "LONG_BULL_SPIKE_CONFIRMATION",
        "Long only when upward price impulse has acceptable ADX context.",
        ("price_return", "adx"),
        lambda f, pr=price_rise, adx=adx_mid: (f["price_return"] is not None and f["adx"] is not None and f["price_return"] >= pr and f["adx"] >= adx),
        {"price_return_gte": price_rise, "adx_gte": adx_mid},
    ))

    return [spec for spec in specs if has_required_features(spec, feature_map)]


def detect_label_columns(columns: Sequence[str]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    long_col = resolve_column(columns, LONG_NET_R_ALIASES, forbid=["best_net_r", "bestnetr"])
    direction_col = resolve_column(columns, DIRECTION_ALIASES)
    generic_net_col = resolve_column(columns, GENERIC_NET_R_ALIASES, forbid=["best_net_r", "bestnetr"])
    return long_col, direction_col, generic_net_col


def filter_directional_long_rows(rows: Sequence[Dict[str, Any]], direction_col: Optional[str]) -> List[Dict[str, Any]]:
    if not direction_col:
        return list(rows)
    out = []
    for row in rows:
        direction = str(row.get(direction_col, "")).upper()
        if "LONG" in direction or "BUY" in direction:
            out.append(row)
    return out


def row_long_net_r(row: Dict[str, Any], long_col: Optional[str], generic_net_col: Optional[str]) -> Optional[float]:
    if long_col:
        return to_float(row.get(long_col))
    if generic_net_col:
        return to_float(row.get(generic_net_col))
    return None


def evaluate_spec(
    spec: CandidateSpec,
    rows: Sequence[Dict[str, Any]],
    feature_map: Dict[str, Optional[str]],
    long_col: Optional[str],
    generic_net_col: Optional[str],
    min_events: int,
) -> Dict[str, Any]:
    selected_values: List[float] = []
    symbol_counts: Dict[str, int] = {}
    symbol_col = resolve_column(list(rows[0].keys()), SYMBOL_ALIASES) if rows else None
    for row in rows:
        feats = row_features(row, feature_map)
        if not spec.condition(feats):
            continue
        value = row_long_net_r(row, long_col, generic_net_col)
        if value is None:
            continue
        selected_values.append(value)
        if symbol_col:
            symbol = str(row.get(symbol_col, "UNKNOWN")) or "UNKNOWN"
            symbol_counts[symbol] = symbol_counts.get(symbol, 0) + 1
    count = len(selected_values)
    wins = sum(1 for v in selected_values if v > 0)
    losses = sum(1 for v in selected_values if v < 0)
    flats = count - wins - losses
    total = round(sum(selected_values), 6)
    avg = round(total / count, 6) if count else 0.0
    win_rate = round(wins / count * 100.0, 6) if count else 0.0
    pf_profit = sum(v for v in selected_values if v > 0)
    pf_loss = abs(sum(v for v in selected_values if v < 0))
    profit_factor = round(pf_profit / pf_loss, 6) if pf_loss > 0 else (999.0 if pf_profit > 0 else 0.0)
    dd = max_drawdown(selected_values)
    concentration = 0.0
    if count and symbol_counts:
        concentration = round(max(symbol_counts.values()) / count * 100.0, 6)
    passed = bool(count >= min_events and avg > 0 and win_rate >= 50.0 and profit_factor > 1.0)
    return {
        "candidate_id": spec.candidate_id,
        "family": spec.family,
        "description": spec.description,
        "event_count": count,
        "win_count": wins,
        "loss_count": losses,
        "flat_count": flats,
        "win_rate_percent": win_rate,
        "net_r_total": total,
        "avg_net_r": avg,
        "profit_factor": profit_factor,
        "max_drawdown_r": dd,
        "top_symbol_concentration_percent": concentration,
        "passed": passed,
        "frozen_thresholds": json.dumps(spec.frozen_thresholds, sort_keys=True),
    }


def choose_dataset(root: Path, explicit: Optional[str]) -> Tuple[Optional[Path], List[str]]:
    attempted: List[str] = []
    if explicit:
        path = Path(explicit)
        if not path.is_absolute():
            path = root / path
        attempted.append(str(path))
        return (path if path.exists() else None), attempted
    for rel in DEFAULT_DATASET_CANDIDATES:
        path = root / rel
        attempted.append(str(path))
        if path.exists():
            return path, attempted
    return None, attempted


def train_holdout_split(rows: Sequence[Dict[str, Any]], train_fraction: float = 0.70) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    n = len(rows)
    cut = max(1, min(n - 1, int(n * train_fraction))) if n > 1 else n
    return list(rows[:cut]), list(rows[cut:])


def review_short_overlap(memory_dir: Path) -> Dict[str, Any]:
    closed_path = memory_dir / R56_15_CLOSED_OBS
    if not closed_path.exists():
        return {
            "short_closed_observation_file_loaded": False,
            "short_loss_observation_count": 0,
            "largest_short_loss_r": 0.0,
            "short_loss_cluster_count_estimate": 0,
        }
    try:
        rows = read_csv_rows(closed_path)
    except Exception:
        return {
            "short_closed_observation_file_loaded": False,
            "short_loss_observation_count": 0,
            "largest_short_loss_r": 0.0,
            "short_loss_cluster_count_estimate": 0,
        }
    loss_values = [to_float(row.get("net_r")) for row in rows]
    loss_values = [v for v in loss_values if v is not None and v < 0]
    # Very conservative estimate: count loss-heavy UTC minute buckets from close timestamps.
    buckets: Dict[str, int] = {}
    for row in rows:
        v = to_float(row.get("net_r"))
        if v is None or v >= 0:
            continue
        ts = str(row.get("closed_at") or row.get("close_time") or "")
        bucket = ts[:13] if len(ts) >= 13 else "UNKNOWN"
        buckets[bucket] = buckets.get(bucket, 0) + 1
    return {
        "short_closed_observation_file_loaded": True,
        "short_loss_observation_count": len(loss_values),
        "largest_short_loss_r": round(min(loss_values), 6) if loss_values else 0.0,
        "short_loss_cluster_count_estimate": sum(1 for count in buckets.values() if count >= 4),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--root", default=str(DEFAULT_ROOT), help="Project root path")
    parser.add_argument("--dataset-path", default=None, help="Optional explicit feature dataset CSV path")
    parser.add_argument("--output-dir", default=None, help="Output directory; default memory/auto_edge_discovery_engine_r56")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite outputs")
    parser.add_argument("--progress", action="store_true", help="Print key=value progress")
    parser.add_argument("--min-train-events", type=int, default=40)
    parser.add_argument("--min-holdout-events", type=int, default=20)
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    memory_dir = Path(args.output_dir).resolve() if args.output_dir else (root / DEFAULT_MEMORY_SUBDIR).resolve()
    memory_dir.mkdir(parents=True, exist_ok=True)
    report_path = memory_dir / REPORT_NAME
    if report_path.exists() and not args.overwrite:
        raise SystemExit(f"Output exists: {report_path}. Use --overwrite.")

    blockers: List[str] = []
    source_path = memory_dir / SOURCE_R56_16_REPORT
    source = read_json(source_path)
    source_loaded = bool(source)
    source_passed = bool(source.get("r56_16_passed"))
    source_short_delta = bool(source.get("short_delta_exposure_detected"))
    source_long_required = bool(source.get("long_counter_edge_required"))
    source_price_integrity = bool(source.get("price_integrity_passed"))
    source_safety = bool(source.get("safety_review_passed", True))

    if not source_loaded:
        blockers.append("SOURCE_R56_16_REPORT_NOT_FOUND")
    if source_loaded and not source_passed:
        blockers.append("SOURCE_R56_16_NOT_PASSED")
    if source_loaded and not source_long_required:
        blockers.append("SOURCE_LONG_COUNTER_EDGE_NOT_REQUIRED")
    if source_loaded and not source_price_integrity:
        blockers.append("SOURCE_PRICE_INTEGRITY_NOT_PASSED")

    dataset_path, dataset_attempts = choose_dataset(root, args.dataset_path)
    rows: List[Dict[str, Any]] = []
    if not dataset_path:
        blockers.append("LONG_FEATURE_DATASET_NOT_FOUND")
    else:
        try:
            rows = read_csv_rows(dataset_path)
        except UnicodeDecodeError:
            with dataset_path.open("r", encoding="cp1252", newline="") as fh:
                rows = list(csv.DictReader(fh))
        except Exception as exc:
            blockers.append(f"LONG_FEATURE_DATASET_READ_FAILED:{type(exc).__name__}")
            rows = []

    columns = list(rows[0].keys()) if rows else []
    long_col, direction_col, generic_net_col = detect_label_columns(columns)
    used_direction_filter = False
    if not long_col and direction_col and generic_net_col:
        rows = filter_directional_long_rows(rows, direction_col)
        used_direction_filter = True
    elif not long_col:
        blockers.append("DIRECTIONAL_LONG_NET_R_LABEL_NOT_FOUND")

    if rows and any(normalize_name(col) == "bestnetr" for col in columns) and not long_col:
        blockers.append("BEST_NET_R_DIRECTION_LEAKAGE_REJECTED")

    feature_map = resolve_feature_map(columns)
    train_rows, holdout_rows = train_holdout_split(rows)
    search_space = build_search_space(train_rows, feature_map) if rows else []
    if not search_space:
        blockers.append("NO_LONG_SEARCH_SPACE_CONDITIONS_AVAILABLE")

    write_csv(memory_dir / SEARCH_SPACE_NAME, [
        {
            "candidate_id": spec.candidate_id,
            "family": spec.family,
            "description": spec.description,
            "required_features": "|".join(spec.required_features),
            "frozen_thresholds": json.dumps(spec.frozen_thresholds, sort_keys=True),
        }
        for spec in search_space
    ], fieldnames=["candidate_id", "family", "description", "required_features", "frozen_thresholds"])

    train_results: List[Dict[str, Any]] = []
    holdout_results: List[Dict[str, Any]] = []
    for spec in search_space:
        train_result = evaluate_spec(spec, train_rows, feature_map, long_col, generic_net_col, args.min_train_events)
        train_results.append(train_result)
        if train_result["passed"]:
            holdout_result = evaluate_spec(spec, holdout_rows, feature_map, long_col, generic_net_col, args.min_holdout_events)
            holdout_result["selected_from_train_only"] = True
            holdout_result["holdout_touched_for_selection"] = False
            holdout_results.append(holdout_result)

    train_results.sort(key=lambda r: (bool(r.get("passed")), float(r.get("avg_net_r", 0)), float(r.get("net_r_total", 0))), reverse=True)
    holdout_results.sort(key=lambda r: (bool(r.get("passed")), float(r.get("avg_net_r", 0)), float(r.get("net_r_total", 0))), reverse=True)

    selected_train_count = sum(1 for row in train_results if row.get("passed") is True)
    validated_holdout = [row for row in holdout_results if row.get("passed") is True]
    validated_count = len(validated_holdout)
    candidate_found = validated_count > 0
    if rows and not candidate_found:
        blockers.append("NO_LONG_COUNTER_EDGE_CANDIDATE_VALIDATED")

    overlap = review_short_overlap(memory_dir)
    overlap_rows = [{
        "review_item": "source_short_loss_overlap_basis",
        **overlap,
        "long_candidate_found": candidate_found,
        "note": "Long hedge benefit remains research-only until validated candidate is promoted by a separate step.",
    }]

    readiness_rows = [{
        "readiness_item": "long_counter_edge_research",
        "ready": candidate_found,
        "selected_train_candidate_count": selected_train_count,
        "holdout_validated_candidate_count": validated_count,
        "next_step_allowed": "R57_1_LONG_COUNTER_EDGE_PORTFOLIO_BLEND_REVIEW_NO_ACTIVATION" if candidate_found else "R57_0_REMEDIATION_REQUIRED_NO_ACTIVATION",
        "runtime_activation_allowed": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "live_trading": False,
    }]

    write_csv(memory_dir / TRAIN_CANDIDATES_NAME, train_results)
    write_csv(memory_dir / HOLDOUT_CANDIDATES_NAME, holdout_results)
    write_csv(memory_dir / PORTFOLIO_OVERLAP_NAME, overlap_rows)
    write_csv(memory_dir / READINESS_NAME, readiness_rows)

    safety_review_passed = source_safety and all(value is False for value in SAFETY_FALSE_FIELDS.values())
    analysis_completed = source_loaded and source_passed and source_price_integrity and bool(rows) and long_col is not None and bool(search_space)

    if candidate_found:
        decision = "R57_0_LONG_COUNTER_EDGE_DISCOVERY_PASSED_READY_FOR_PORTFOLIO_BLEND_REVIEW_NO_ACTIVATION"
    elif analysis_completed:
        decision = "R57_0_LONG_COUNTER_EDGE_DISCOVERY_COMPLETED_HELD_NO_VALIDATED_LONG_EDGE_NO_ACTIVATION"
    else:
        decision = "R57_0_LONG_COUNTER_EDGE_DISCOVERY_HELD_INPUT_REPAIR_REQUIRED_NO_ACTIVATION"

    report: Dict[str, Any] = {
        "r57_0_status": "AUTOEDGE_LONG_COUNTER_EDGE_DISCOVERY_COMPLETED",
        "r57_0_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": utc_now_iso(),
        "source_r56_16_report_path": str(source_path),
        "source_r56_16_report_loaded": source_loaded,
        "source_r56_16_passed": source_passed,
        "source_short_delta_exposure_detected": source_short_delta,
        "source_long_counter_edge_required": source_long_required,
        "source_price_integrity_passed": source_price_integrity,
        "source_safety_review_passed": source_safety,
        "source_max_drawdown_r": source.get("max_drawdown_r"),
        "source_portfolio_net_r_total": source.get("portfolio_net_r_total_dashboard"),
        "source_paper_return_percent": source.get("paper_return_percent_dashboard"),
        "dataset_path": str(dataset_path) if dataset_path else None,
        "dataset_attempts": dataset_attempts,
        "dataset_loaded": bool(rows),
        "total_row_count": len(rows),
        "train_row_count": len(train_rows),
        "holdout_row_count": len(holdout_rows),
        "train_fraction": 0.70,
        "holdout_touched_for_selection": False,
        "direction_scope": "LONG_ONLY",
        "long_net_r_column": long_col,
        "direction_column_used": direction_col if used_direction_filter else None,
        "generic_net_r_column_used": generic_net_col if used_direction_filter else None,
        "best_net_r_used_for_direction_selection": False,
        "feature_map": feature_map,
        "candidate_family_count": len(set(spec.family for spec in search_space)),
        "frozen_search_condition_count": len(search_space),
        "train_candidate_count": len(train_results),
        "selected_train_candidate_count": selected_train_count,
        "holdout_validated_candidate_count": validated_count,
        "long_counter_edge_candidate_found": candidate_found,
        "best_train_candidate_id": train_results[0]["candidate_id"] if train_results else None,
        "best_holdout_candidate_id": holdout_results[0]["candidate_id"] if holdout_results else None,
        "short_delta_exposure_detected": source_short_delta,
        "long_counter_edge_required": True,
        "portfolio_hedge_review_created": True,
        "safety_review_passed": safety_review_passed,
        "r57_0_passed": bool(analysis_completed and safety_review_passed and candidate_found),
        "next_step_allowed": "R57_1_LONG_COUNTER_EDGE_PORTFOLIO_BLEND_REVIEW_NO_ACTIVATION" if candidate_found else None,
        "blocker_summary": blockers,
        "output_report_path": str(report_path),
        "train_candidates_path": str(memory_dir / TRAIN_CANDIDATES_NAME),
        "holdout_candidates_path": str(memory_dir / HOLDOUT_CANDIDATES_NAME),
        "portfolio_overlap_path": str(memory_dir / PORTFOLIO_OVERLAP_NAME),
        "readiness_path": str(memory_dir / READINESS_NAME),
        **SAFETY_FALSE_FIELDS,
    }

    write_json(report_path, report)

    if args.progress:
        for key in [
            "r57_0_status", "r57_0_decision", "version", "source_r56_16_report_loaded",
            "source_r56_16_passed", "source_short_delta_exposure_detected", "source_long_counter_edge_required",
            "dataset_loaded", "total_row_count", "train_row_count", "holdout_row_count", "long_net_r_column",
            "frozen_search_condition_count", "selected_train_candidate_count", "holdout_validated_candidate_count",
            "long_counter_edge_candidate_found", "r57_0_passed", "next_step_allowed", "blocker_summary", "output_report_path",
        ]:
            print(f"{key}={report.get(key)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
