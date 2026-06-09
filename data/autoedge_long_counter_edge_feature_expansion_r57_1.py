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

VERSION = "0.45.7.57-r57.1-r1"
STEP_NAME = "r57.1 — LONG Counter-Edge Feature Expansion Research"
DEFAULT_MEMORY_SUBDIR = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_R57_0_R1_REPORT = "r57_0_r1_autoedge_long_counter_edge_source_bridge_repair_report.json"
SOURCE_R56_16_REPORT = "r56_16_24h_paper_lifecycle_observation_review_report.json"

DEFAULT_DATASET_CANDIDATES = [
    Path("memory") / "bybit_expanded_derivatives_dataset_builder_r55_1" / "r55_1_bybit_expanded_derivatives_feature_dataset.csv",
    Path("memory") / "bybit_expanded_derivatives_dataset_builder_r55_1" / "r55_1_bybit_expanded_derivatives_feature_dataset_with_labels.csv",
    Path("memory") / "auto_edge_discovery_engine_r56" / "r56_autoedge_feature_dataset.csv",
    Path("memory") / "auto_edge_discovery_engine_r56" / "r56_0_autoedge_feature_dataset.csv",
]

REPORT_NAME = "r57_1_long_counter_edge_feature_expansion_report.json"
SOURCE_REVIEW_CSV = "r57_1_source_review.csv"
EXPANDED_FEATURE_COVERAGE_CSV = "r57_1_expanded_feature_coverage.csv"
EXPANDED_FEATURE_SAMPLE_CSV = "r57_1_expanded_feature_dataset_sample.csv"
FROZEN_SEARCH_SPACE_CSV = "r57_1_frozen_expanded_long_search_space.csv"
TRAIN_CANDIDATES_CSV = "r57_1_long_feature_expansion_candidates_train.csv"
HOLDOUT_CANDIDATES_CSV = "r57_1_long_feature_expansion_candidates_holdout.csv"
READINESS_CSV = "r57_1_long_counter_edge_feature_expansion_readiness.csv"
FORBIDDEN_FEATURE_AUDIT_CSV = "r57_1_forbidden_feature_audit.csv"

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

SYMBOL_CANDIDATES = ["symbol", "pair", "instrument", "market", "ticker"]
TIME_CANDIDATES = ["timestamp", "time", "open_time", "close_time", "datetime", "date", "cycle", "bar_time"]

ALIAS_GROUPS: Dict[str, List[str]] = {
    "funding": ["funding", "funding_rate", "fundingrate"],
    "open_interest": ["open_interest", "openinterest", "oi_", "_oi", "oi"],
    "rsi": ["rsi"],
    "liquidation": ["liquidation", "liq_", "_liq", "liquidation_proxy"],
    "momentum": ["momentum", "return", "ret_", "price_change", "change_pct", "roc"],
    "volume": ["volume", "vol_", "volratio", "volume_ratio", "taker", "turnover"],
    "volatility": ["atr", "volatility", "range", "realized_vol", "rv_"],
    "price": ["close", "last", "price", "mark_price", "index_price"],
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
    parsed = [bool_from_any(v) for v in recursive_values(obj, key)]
    parsed = [v for v in parsed if v is not None]
    if not parsed:
        return None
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


def load_csv_rows(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def find_default_dataset(root: Path) -> Path:
    for candidate in DEFAULT_DATASET_CANDIDATES:
        path = root / candidate
        if path.exists():
            return path
    raise FileNotFoundError("No default r55/r56 feature dataset found. Pass --dataset-path explicitly.")


def normalize_name(name: str) -> str:
    return "".join(ch.lower() for ch in name if ch.isalnum() or ch == "_")


def is_forbidden_feature(column: str, label_column: str) -> bool:
    normalized = normalize_name(column)
    if normalized == normalize_name(label_column):
        return True
    return any(token in normalized for token in FORBIDDEN_FEATURE_TOKENS)


def numeric_values(rows: Sequence[Dict[str, Any]], column: str) -> List[float]:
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


def feature_coverage(rows: Sequence[Dict[str, Any]], column: str) -> Dict[str, Any]:
    values = numeric_values(rows, column)
    if not values:
        return {"column": column, "numeric_count": 0, "coverage_percent": 0.0, "distinct_numeric_count": 0, "usable": False}
    distinct_count = len(set(round(v, 12) for v in values))
    return {
        "column": column,
        "numeric_count": len(values),
        "coverage_percent": round(len(values) / max(1, len(rows)) * 100, 6),
        "distinct_numeric_count": distinct_count,
        "usable": distinct_count > 1 and len(values) >= max(30, int(len(rows) * 0.01)),
    }


def find_first_column(columns: Sequence[str], names: Sequence[str]) -> Optional[str]:
    normalized_map = {normalize_name(c): c for c in columns}
    for name in names:
        normalized = normalize_name(name)
        if normalized in normalized_map:
            return normalized_map[normalized]
    for column in columns:
        normalized = normalize_name(column)
        if any(normalize_name(name) in normalized for name in names):
            return column
    return None


def safe_numeric_feature_columns(rows: Sequence[Dict[str, Any]], columns: Sequence[str], label_column: str) -> List[str]:
    usable: List[Tuple[int, int, str]] = []
    for column in columns:
        if is_forbidden_feature(column, label_column):
            continue
        coverage = feature_coverage(rows, column)
        if coverage["usable"]:
            usable.append((int(coverage["numeric_count"]), int(coverage["distinct_numeric_count"]), column))
    usable.sort(reverse=True)
    return [col for _, _, col in usable]


def columns_for_alias(columns: Sequence[str], alias_key: str, train_rows: Sequence[Dict[str, Any]], label_column: str, limit: int = 3) -> List[str]:
    aliases = ALIAS_GROUPS[alias_key]
    ranked: List[Tuple[int, int, str]] = []
    for column in columns:
        if is_forbidden_feature(column, label_column):
            continue
        normalized = normalize_name(column)
        if any(alias in normalized for alias in aliases):
            coverage = feature_coverage(train_rows, column)
            if coverage["usable"]:
                ranked.append((int(coverage["numeric_count"]), int(coverage["distinct_numeric_count"]), column))
    ranked.sort(reverse=True)
    return [col for _, _, col in ranked[:limit]]


def positive_part(value: Optional[float]) -> float:
    if value is None:
        return 0.0
    return max(0.0, value)


def negative_part(value: Optional[float]) -> float:
    if value is None:
        return 0.0
    return max(0.0, -value)


def median_abs(values: Sequence[float]) -> float:
    if not values:
        return 1.0
    return max(1e-12, statistics.median(abs(v) for v in values))


def scale_value(value: Optional[float], scale: float) -> float:
    if value is None:
        return 0.0
    return value / max(1e-12, scale)


def build_feature_scales(train_rows: Sequence[Dict[str, Any]], columns: Sequence[str]) -> Dict[str, float]:
    return {column: median_abs(numeric_values(train_rows, column)) for column in columns}


def previous_key(row: Dict[str, Any], symbol_column: Optional[str]) -> str:
    if symbol_column and row.get(symbol_column):
        return str(row.get(symbol_column))
    return "__GLOBAL__"


def compute_market_breadth(rows: Sequence[Dict[str, Any]], time_column: Optional[str], momentum_column: Optional[str]) -> Dict[str, float]:
    if not time_column or not momentum_column:
        return {}
    buckets: Dict[str, List[float]] = {}
    for row in rows:
        key = str(row.get(time_column, ""))
        value = safe_float(row.get(momentum_column))
        if key and value is not None:
            buckets.setdefault(key, []).append(value)
    breadth: Dict[str, float] = {}
    for key, values in buckets.items():
        if not values:
            continue
        positive_share = sum(1 for v in values if v > 0) / len(values)
        avg = statistics.fmean(values)
        breadth[key] = positive_share + positive_part(avg)
    return breadth


def expand_long_counter_features(
    rows: Sequence[Dict[str, str]],
    train_count: int,
    columns: Sequence[str],
    label_column: str,
) -> Tuple[List[Dict[str, Any]], List[str], List[Dict[str, Any]]]:
    """Create current/prior-only LONG squeeze/rebound features without future labels or best-net-r leakage."""
    train_rows = rows[:train_count]
    symbol_column = find_first_column(columns, SYMBOL_CANDIDATES)
    time_column = find_first_column(columns, TIME_CANDIDATES)

    alias_cols: Dict[str, List[str]] = {
        key: columns_for_alias(columns, key, train_rows, label_column, limit=3) for key in ALIAS_GROUPS.keys()
    }
    representative = {key: (cols[0] if cols else None) for key, cols in alias_cols.items()}

    raw_feature_columns = sorted({col for cols in alias_cols.values() for col in cols})
    if not raw_feature_columns:
        raw_feature_columns = safe_numeric_feature_columns(train_rows, columns, label_column)[:10]
    scales = build_feature_scales(train_rows, raw_feature_columns)
    momentum_column = representative.get("momentum")
    market_breadth = compute_market_breadth(rows, time_column, momentum_column)

    expanded_rows: List[Dict[str, Any]] = []
    previous_by_key: Dict[str, Dict[str, Optional[float]]] = {}
    expanded_feature_names = [
        "r57_1_bull_spike_velocity",
        "r57_1_short_squeeze_rebound_pressure",
        "r57_1_funding_compression_reversal",
        "r57_1_oversold_rebound_pressure",
        "r57_1_volatility_expansion_long",
        "r57_1_oi_price_upside_confirmation",
        "r57_1_multi_symbol_upside_impulse",
        "r57_1_btc_eth_lead_lag_proxy",
    ]

    delta_feature_columns: List[str] = []
    for col in raw_feature_columns[:12]:
        delta_feature_columns.append(f"r57_1_delta__{normalize_name(col)}")
        delta_feature_columns.append(f"r57_1_velocity__{normalize_name(col)}")
    expanded_feature_names.extend(delta_feature_columns)

    funding = representative.get("funding")
    oi = representative.get("open_interest")
    rsi = representative.get("rsi")
    liquidation = representative.get("liquidation")
    momentum = representative.get("momentum")
    volume = representative.get("volume")
    volatility = representative.get("volatility")
    price = representative.get("price")

    for index, row in enumerate(rows):
        out: Dict[str, Any] = dict(row)
        key = previous_key(row, symbol_column)
        prev = previous_by_key.get(key, {})

        current_values = {col: safe_float(row.get(col)) for col in raw_feature_columns}
        deltas: Dict[str, float] = {}
        velocities: Dict[str, float] = {}
        for col in raw_feature_columns[:12]:
            current = current_values.get(col)
            previous = prev.get(col)
            delta = 0.0 if current is None or previous is None else current - previous
            scale = scales.get(col, 1.0)
            deltas[col] = delta
            velocities[col] = delta / max(1e-12, scale)
            out[f"r57_1_delta__{normalize_name(col)}"] = round(deltas[col], 12)
            out[f"r57_1_velocity__{normalize_name(col)}"] = round(velocities[col], 12)

        funding_v = current_values.get(funding) if funding else None
        oi_v = current_values.get(oi) if oi else None
        rsi_v = current_values.get(rsi) if rsi else None
        liquidation_v = current_values.get(liquidation) if liquidation else None
        momentum_v = current_values.get(momentum) if momentum else None
        volume_v = current_values.get(volume) if volume else None
        volatility_v = current_values.get(volatility) if volatility else None
        price_v = current_values.get(price) if price else None

        funding_delta = deltas.get(funding, 0.0) if funding else 0.0
        oi_delta = deltas.get(oi, 0.0) if oi else 0.0
        rsi_delta = deltas.get(rsi, 0.0) if rsi else 0.0
        liquidation_delta = deltas.get(liquidation, 0.0) if liquidation else 0.0
        momentum_delta = deltas.get(momentum, 0.0) if momentum else 0.0
        volume_delta = deltas.get(volume, 0.0) if volume else 0.0
        volatility_delta = deltas.get(volatility, 0.0) if volatility else 0.0
        price_delta = deltas.get(price, 0.0) if price else 0.0

        funding_scale = scales.get(funding, 1.0) if funding else 1.0
        oi_scale = scales.get(oi, 1.0) if oi else 1.0
        rsi_scale = scales.get(rsi, 1.0) if rsi else 1.0
        liquidation_scale = scales.get(liquidation, 1.0) if liquidation else 1.0
        momentum_scale = scales.get(momentum, 1.0) if momentum else 1.0
        volume_scale = scales.get(volume, 1.0) if volume else 1.0
        volatility_scale = scales.get(volatility, 1.0) if volatility else 1.0
        price_scale = scales.get(price, 1.0) if price else 1.0

        prev_momentum = prev.get(momentum) if momentum else None
        prev_price = prev.get(price) if price else None
        rsi_oversold_base = 30.0 if rsi_v is not None and rsi_v > 1.5 else 0.30

        out["r57_1_bull_spike_velocity"] = round(
            positive_part(scale_value(momentum_v, momentum_scale)) + positive_part(momentum_delta / max(1e-12, momentum_scale)) + positive_part(price_delta / max(1e-12, price_scale)),
            12,
        )
        out["r57_1_short_squeeze_rebound_pressure"] = round(
            negative_part(scale_value(funding_v, funding_scale))
            + positive_part(scale_value(liquidation_v, liquidation_scale))
            + positive_part(volume_delta / max(1e-12, volume_scale))
            + positive_part(momentum_delta / max(1e-12, momentum_scale))
            + positive_part(price_delta / max(1e-12, price_scale)),
            12,
        )
        out["r57_1_funding_compression_reversal"] = round(
            negative_part(scale_value(funding_v, funding_scale)) + positive_part(funding_delta / max(1e-12, funding_scale)) + positive_part(momentum_delta / max(1e-12, momentum_scale)),
            12,
        )
        out["r57_1_oversold_rebound_pressure"] = round(
            positive_part((rsi_oversold_base - (rsi_v if rsi_v is not None else rsi_oversold_base)) / max(1e-12, rsi_scale))
            + positive_part(rsi_delta / max(1e-12, rsi_scale))
            + positive_part(momentum_delta / max(1e-12, momentum_scale)),
            12,
        )
        out["r57_1_volatility_expansion_long"] = round(
            positive_part(volatility_delta / max(1e-12, volatility_scale)) + positive_part(momentum_delta / max(1e-12, momentum_scale)) + positive_part(volume_delta / max(1e-12, volume_scale)),
            12,
        )
        out["r57_1_oi_price_upside_confirmation"] = round(
            positive_part(oi_delta / max(1e-12, oi_scale)) + positive_part(price_delta / max(1e-12, price_scale)) + positive_part(momentum_delta / max(1e-12, momentum_scale)),
            12,
        )
        time_key = str(row.get(time_column, "")) if time_column else ""
        out["r57_1_multi_symbol_upside_impulse"] = round(market_breadth.get(time_key, 0.0), 12)
        symbol = str(row.get(symbol_column, "")).upper() if symbol_column else ""
        is_leader = 1.0 if symbol.startswith("BTC") or symbol.startswith("ETH") else 0.0
        out["r57_1_btc_eth_lead_lag_proxy"] = round(is_leader * positive_part(scale_value(momentum_v, momentum_scale)) + positive_part(price_delta / max(1e-12, price_scale)), 12)

        previous_by_key[key] = current_values
        expanded_rows.append(out)

    coverage_rows: List[Dict[str, Any]] = []
    for feature in expanded_feature_names:
        cov = feature_coverage(expanded_rows[:train_count], feature)
        cov["expanded_feature"] = True
        coverage_rows.append(cov)
    return expanded_rows, expanded_feature_names, coverage_rows


def constraint_matches(row: Dict[str, Any], constraint: Constraint) -> bool:
    value = safe_float(row.get(constraint.column))
    if value is None:
        return False
    if constraint.operator == "<=":
        return value <= constraint.threshold
    if constraint.operator == ">=":
        return value >= constraint.threshold
    raise ValueError(f"Unsupported operator: {constraint.operator}")


def candidate_matches(row: Dict[str, Any], spec: CandidateSpec) -> bool:
    return all(constraint_matches(row, c) for c in spec.constraints)


def evaluate_candidate(rows: Sequence[Dict[str, Any]], spec: CandidateSpec, label_column: str) -> Dict[str, Any]:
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
        "constraints": " & ".join(f"{c.column}{c.operator}{round(c.threshold, 10)}[{c.quantile}]" for c in spec.constraints),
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
    min_samples = max(50, int(train_count * 0.0007))
    return (
        metrics["sample_count"] >= min_samples
        and metrics["avg_long_net_r"] > 0.0
        and metrics["sum_long_net_r"] > 0.0
        and metrics["profit_factor"] >= 1.02
        and metrics["win_rate_percent"] >= 48.0
    )


def holdout_candidate_passes(metrics: Dict[str, Any], holdout_count: int) -> bool:
    min_samples = max(25, int(holdout_count * 0.0005))
    return (
        metrics["sample_count"] >= min_samples
        and metrics["avg_long_net_r"] > 0.0
        and metrics["sum_long_net_r"] > 0.0
        and metrics["profit_factor"] >= 1.0
        and metrics["win_rate_percent"] >= 47.5
    )


def make_constraint(rows: Sequence[Dict[str, Any]], column: str, operator: str, q: float) -> Constraint:
    values = numeric_values(rows, column)
    return Constraint(column=column, operator=operator, threshold=percentile(values, q), quantile=f"q{int(q * 100)}")


def build_expanded_search_space(train_rows: Sequence[Dict[str, Any]], expanded_feature_names: Sequence[str], label_column: str) -> List[CandidateSpec]:
    specs: List[CandidateSpec] = []
    cid = 1

    def add(family: str, constraints: List[Constraint], source: str) -> None:
        nonlocal cid
        clean = [c for c in constraints if c.column in expanded_feature_names and not is_forbidden_feature(c.column, label_column)]
        if not clean:
            return
        specs.append(CandidateSpec(candidate_id=f"R57E-{cid:03d}", family=family, constraints=tuple(clean), source=source))
        cid += 1

    usable_features = [f for f in expanded_feature_names if feature_coverage(train_rows, f)["usable"]]
    family_map = {
        "r57_1_bull_spike_velocity": "LONG_BULL_SPIKE_VELOCITY",
        "r57_1_short_squeeze_rebound_pressure": "LONG_SHORT_SQUEEZE_REBOUND",
        "r57_1_funding_compression_reversal": "LONG_FUNDING_COMPRESSION_REVERSAL",
        "r57_1_oversold_rebound_pressure": "LONG_OVERSOLD_REBOUND",
        "r57_1_volatility_expansion_long": "LONG_VOLATILITY_EXPANSION_AFTER_OVERSOLD",
        "r57_1_oi_price_upside_confirmation": "LONG_OI_PRICE_UPSIDE_CONFIRMATION",
        "r57_1_multi_symbol_upside_impulse": "LONG_MULTI_SYMBOL_UPSIDE_IMPULSE",
        "r57_1_btc_eth_lead_lag_proxy": "LONG_BTC_ETH_LEAD_LAG_UPSIDE_PROXY",
    }

    for feature in usable_features:
        family = family_map.get(feature, "LONG_EXPANDED_FEATURE_PRESSURE")
        add(family, [make_constraint(train_rows, feature, ">=", 0.70)], "expanded_feature:frozen")
        add(family + "_EXTREME", [make_constraint(train_rows, feature, ">=", 0.85)], "expanded_feature:frozen")

    def maybe_pair(f1: str, f2: str, family: str) -> None:
        if f1 in usable_features and f2 in usable_features:
            add(family, [make_constraint(train_rows, f1, ">=", 0.65), make_constraint(train_rows, f2, ">=", 0.65)], "expanded_pair:frozen")

    maybe_pair("r57_1_funding_compression_reversal", "r57_1_bull_spike_velocity", "LONG_FUNDING_COMPRESSION_BULL_SPIKE")
    maybe_pair("r57_1_short_squeeze_rebound_pressure", "r57_1_multi_symbol_upside_impulse", "LONG_SHORT_SQUEEZE_MARKET_BREADTH")
    maybe_pair("r57_1_oversold_rebound_pressure", "r57_1_volatility_expansion_long", "LONG_OVERSOLD_VOL_EXPANSION_REVERSAL")
    maybe_pair("r57_1_oi_price_upside_confirmation", "r57_1_btc_eth_lead_lag_proxy", "LONG_OI_UPSIDE_LEADER_CONFIRMATION")

    unique: List[CandidateSpec] = []
    signatures = set()
    for spec in specs:
        signature = tuple((c.column, c.operator, round(c.threshold, 12)) for c in spec.constraints)
        if signature in signatures:
            continue
        signatures.add(signature)
        unique.append(spec)
    return unique


def source_review(memory_dir: Path) -> Dict[str, Any]:
    r57_path = memory_dir / SOURCE_R57_0_R1_REPORT
    r56_path = memory_dir / SOURCE_R56_16_REPORT
    r57_loaded = r57_path.exists()
    r56_loaded = r56_path.exists()
    r57_report = load_json(r57_path) if r57_loaded else {}
    r56_report = load_json(r56_path) if r56_loaded else {}

    source_bridge_repair_passed = bool(recursive_bool(r57_report, "source_bridge_repair_passed")) if r57_loaded else False
    search_gate_repair_passed = bool(recursive_bool(r57_report, "search_gate_repair_passed")) if r57_loaded else False
    previous_long_candidate_found = bool(recursive_bool(r57_report, "long_counter_edge_candidate_found")) if r57_loaded else False
    source_short_delta = bool(recursive_bool(r57_report, "source_short_delta_exposure_detected") or recursive_bool(r56_report, "short_delta_exposure_detected"))
    source_long_required = bool(recursive_bool(r57_report, "source_long_counter_edge_required") or recursive_bool(r56_report, "long_counter_edge_required"))
    source_max_drawdown_r = recursive_number(r57_report, "source_max_drawdown_r") or recursive_number(r56_report, "max_drawdown_r")
    previous_no_candidate_confirmed = bool(r57_loaded and not previous_long_candidate_found)
    source_ready = bool(
        r57_loaded
        and r56_loaded
        and source_bridge_repair_passed
        and search_gate_repair_passed
        and source_short_delta
        and source_long_required
        and previous_no_candidate_confirmed
    )
    return {
        "source_r57_0_r1_report_path": str(r57_path),
        "source_r57_0_r1_report_loaded": r57_loaded,
        "source_r56_16_report_path": str(r56_path),
        "source_r56_16_report_loaded": r56_loaded,
        "source_bridge_repair_passed": source_bridge_repair_passed,
        "source_search_gate_repair_passed": search_gate_repair_passed,
        "source_short_delta_exposure_detected": source_short_delta,
        "source_long_counter_edge_required": source_long_required,
        "source_max_drawdown_r": source_max_drawdown_r,
        "source_previous_long_counter_edge_candidate_found": previous_long_candidate_found,
        "source_previous_no_long_candidate_confirmed": previous_no_candidate_confirmed,
        "source_ready_for_feature_expansion": source_ready,
    }


def run_review(project_root: Path, memory_dir: Path, dataset_path: Optional[Path], overwrite: bool = False) -> Dict[str, Any]:
    memory_dir.mkdir(parents=True, exist_ok=True)
    output_report_path = memory_dir / REPORT_NAME
    if output_report_path.exists() and not overwrite:
        raise FileExistsError(f"Output exists; pass --overwrite: {output_report_path}")

    source = source_review(memory_dir)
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
    holdout_row_count = total_row_count - train_row_count
    expanded_rows, expanded_features, coverage_rows = expand_long_counter_features(rows, train_row_count, columns, label_column)
    train_rows = expanded_rows[:train_row_count]
    holdout_rows = expanded_rows[train_row_count:]

    write_csv(memory_dir / EXPANDED_FEATURE_COVERAGE_CSV, coverage_rows)
    write_csv(memory_dir / EXPANDED_FEATURE_SAMPLE_CSV, expanded_rows[: min(250, len(expanded_rows))])

    specs = build_expanded_search_space(train_rows, expanded_features, label_column)
    search_space_rows: List[Dict[str, Any]] = []
    for spec in specs:
        for idx, c in enumerate(spec.constraints, start=1):
            search_space_rows.append({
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
            })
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

    forbidden_search_space_count = sum(1 for row in search_space_rows if row["uses_best_net_r"] or row["uses_short_net_r"] or row["uses_long_net_r_as_feature"])
    forbidden_audit_rows = [
        {"item": "forbidden_search_space_count", "value": forbidden_search_space_count},
        {"item": "label_column", "value": label_column},
        {"item": "best_net_r_feature_usage_blocked", "value": True},
        {"item": "short_net_r_feature_usage_blocked", "value": True},
        {"item": "long_net_r_used_as_label_only", "value": True},
    ]
    write_csv(memory_dir / FORBIDDEN_FEATURE_AUDIT_CSV, forbidden_audit_rows, ["item", "value"])

    source_blockers: List[str] = []
    if not source["source_r57_0_r1_report_loaded"]:
        source_blockers.append("SOURCE_R57_0_R1_REPORT_NOT_FOUND")
    if not source["source_r56_16_report_loaded"]:
        source_blockers.append("SOURCE_R56_16_REPORT_NOT_FOUND")
    if not source["source_bridge_repair_passed"]:
        source_blockers.append("SOURCE_R57_0_R1_BRIDGE_REPAIR_NOT_PASSED")
    if not source["source_search_gate_repair_passed"]:
        source_blockers.append("SOURCE_R57_0_R1_SEARCH_GATE_NOT_PASSED")
    if not source["source_short_delta_exposure_detected"]:
        source_blockers.append("SOURCE_SHORT_DELTA_EXPOSURE_NOT_DETECTED")
    if not source["source_long_counter_edge_required"]:
        source_blockers.append("SOURCE_LONG_COUNTER_EDGE_NOT_REQUIRED")
    if source["source_previous_long_counter_edge_candidate_found"]:
        source_blockers.append("SOURCE_R57_0_R1_ALREADY_FOUND_LONG_EDGE")

    feature_expansion_completed = bool(expanded_features and len(specs) > 0 and forbidden_search_space_count == 0)
    expanded_feature_count = len(expanded_features)
    usable_expanded_feature_count = sum(1 for row in coverage_rows if row["usable"])
    long_counter_edge_candidate_found = bool(validated_candidates)

    safety_review_passed = True
    paper_order_request_created = False
    real_order_request_created = False
    real_order_submitted = False
    live_trading = False
    network_used = False
    runtime_activation_created = False

    blockers = list(source_blockers)
    if not feature_expansion_completed:
        blockers.append("FEATURE_EXPANSION_NOT_COMPLETED")
    if usable_expanded_feature_count <= 0:
        blockers.append("NO_USABLE_EXPANDED_LONG_FEATURES")
    if not selected_specs:
        blockers.append("NO_LONG_COUNTER_EDGE_TRAIN_CANDIDATE_SELECTED_AFTER_FEATURE_EXPANSION")
    if not long_counter_edge_candidate_found:
        blockers.append("NO_LONG_COUNTER_EDGE_CANDIDATE_VALIDATED_AFTER_FEATURE_EXPANSION")

    r57_1_passed = bool(source["source_ready_for_feature_expansion"] and feature_expansion_completed and long_counter_edge_candidate_found and safety_review_passed)
    if r57_1_passed:
        decision = "R57_1_LONG_COUNTER_EDGE_FEATURE_EXPANSION_VALIDATED_LONG_EDGE_READY_FOR_CATALOG_REVIEW_NO_ACTIVATION"
        next_step_allowed = "R57_2_LONG_COUNTER_EDGE_CATALOG_REVIEW_NO_ACTIVATION"
    elif source["source_ready_for_feature_expansion"] and feature_expansion_completed:
        decision = "R57_1_FEATURE_EXPANSION_COMPLETED_HELD_NO_VALIDATED_LONG_EDGE_NO_ACTIVATION"
        next_step_allowed = "R57_2_LONG_COUNTER_EDGE_DATA_ENRICHMENT_RESEARCH_NO_ACTIVATION"
    else:
        decision = "R57_1_FEATURE_EXPANSION_SOURCE_OR_SEARCH_REPAIR_REQUIRED_NO_ACTIVATION"
        next_step_allowed = None

    readiness_rows = [
        {"item": "source_ready_for_feature_expansion", "value": source["source_ready_for_feature_expansion"]},
        {"item": "feature_expansion_completed", "value": feature_expansion_completed},
        {"item": "long_counter_edge_candidate_found", "value": long_counter_edge_candidate_found},
        {"item": "r57_1_passed", "value": r57_1_passed},
    ]
    write_csv(memory_dir / READINESS_CSV, readiness_rows, ["item", "value"])
    write_csv(memory_dir / SOURCE_REVIEW_CSV, [{"field": key, "value": value} for key, value in source.items()], ["field", "value"])

    best_validated_candidate = validated_candidates[0] if validated_candidates else None
    report = {
        "r57_1_status": "LONG_COUNTER_EDGE_FEATURE_EXPANSION_RESEARCH_COMPLETED",
        "r57_1_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": utc_now(),
        **source,
        "dataset_loaded": True,
        "dataset_path": str(resolved_dataset_path),
        "total_row_count": total_row_count,
        "train_row_count": train_row_count,
        "holdout_row_count": holdout_row_count,
        "holdout_touched_after_train_selection_only": True,
        "long_net_r_column": label_column,
        "expanded_feature_count": expanded_feature_count,
        "usable_expanded_feature_count": usable_expanded_feature_count,
        "frozen_expanded_search_condition_count": len(specs),
        "frozen_expanded_search_constraint_count": len(search_space_rows),
        "selected_train_candidate_count": len(selected_specs),
        "holdout_validated_candidate_count": len(validated_candidates),
        "long_counter_edge_candidate_found": long_counter_edge_candidate_found,
        "best_validated_candidate": best_validated_candidate,
        "feature_expansion_completed": feature_expansion_completed,
        "forbidden_search_space_count": forbidden_search_space_count,
        "best_net_r_feature_usage_blocked": True,
        "short_net_r_feature_usage_blocked": True,
        "long_net_r_used_as_label_only": True,
        "safety_review_passed": safety_review_passed,
        "paper_order_request_created": paper_order_request_created,
        "real_order_request_created": real_order_request_created,
        "real_order_submitted": real_order_submitted,
        "live_trading": live_trading,
        "network_used": network_used,
        "runtime_activation_created": runtime_activation_created,
        "r57_1_passed": r57_1_passed,
        "next_step_allowed": next_step_allowed,
        "blocker_summary": blockers,
        "report_path": str(output_report_path),
        "source_review_path": str(memory_dir / SOURCE_REVIEW_CSV),
        "expanded_feature_coverage_path": str(memory_dir / EXPANDED_FEATURE_COVERAGE_CSV),
        "expanded_feature_sample_path": str(memory_dir / EXPANDED_FEATURE_SAMPLE_CSV),
        "frozen_search_space_path": str(memory_dir / FROZEN_SEARCH_SPACE_CSV),
        "train_candidates_path": str(memory_dir / TRAIN_CANDIDATES_CSV),
        "holdout_candidates_path": str(memory_dir / HOLDOUT_CANDIDATES_CSV),
        "readiness_path": str(memory_dir / READINESS_CSV),
        "forbidden_feature_audit_path": str(memory_dir / FORBIDDEN_FEATURE_AUDIT_CSV),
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
    report = run_review(project_root, memory_dir, dataset_path, overwrite=args.overwrite)
    if args.progress:
        ordered_keys = [
            "r57_1_status",
            "r57_1_decision",
            "version",
            "source_r57_0_r1_report_loaded",
            "source_ready_for_feature_expansion",
            "source_short_delta_exposure_detected",
            "source_long_counter_edge_required",
            "source_max_drawdown_r",
            "dataset_loaded",
            "dataset_path",
            "total_row_count",
            "train_row_count",
            "holdout_row_count",
            "long_net_r_column",
            "expanded_feature_count",
            "usable_expanded_feature_count",
            "frozen_expanded_search_condition_count",
            "selected_train_candidate_count",
            "holdout_validated_candidate_count",
            "long_counter_edge_candidate_found",
            "feature_expansion_completed",
            "forbidden_search_space_count",
            "r57_1_passed",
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
