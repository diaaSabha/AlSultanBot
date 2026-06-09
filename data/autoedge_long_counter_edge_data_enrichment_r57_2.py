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

VERSION = "0.45.7.57-r57.2"
STEP_NAME = "r57.2 — LONG Counter-Edge Data Enrichment Research"
DEFAULT_MEMORY_SUBDIR = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_R57_1_REPORT = "r57_1_long_counter_edge_feature_expansion_report.json"
SOURCE_R57_0_R1_REPORT = "r57_0_r1_autoedge_long_counter_edge_source_bridge_repair_report.json"
SOURCE_R56_16_REPORT = "r56_16_24h_paper_lifecycle_observation_review_report.json"

DEFAULT_DATASET_CANDIDATES = [
    Path("memory") / "bybit_expanded_derivatives_dataset_builder_r55_1" / "r55_1_bybit_expanded_derivatives_feature_dataset.csv",
    Path("memory") / "bybit_expanded_derivatives_dataset_builder_r55_1" / "r55_1_bybit_expanded_derivatives_feature_dataset_with_labels.csv",
    Path("memory") / "auto_edge_discovery_engine_r56" / "r56_autoedge_feature_dataset.csv",
    Path("memory") / "auto_edge_discovery_engine_r56" / "r56_0_autoedge_feature_dataset.csv",
]

REPORT_NAME = "r57_2_long_counter_edge_data_enrichment_report.json"
SOURCE_REVIEW_CSV = "r57_2_source_review.csv"
ENRICHED_FEATURE_COVERAGE_CSV = "r57_2_enriched_feature_coverage.csv"
ENRICHED_FEATURE_SAMPLE_CSV = "r57_2_enriched_feature_dataset_sample.csv"
FROZEN_SEARCH_SPACE_CSV = "r57_2_frozen_enriched_long_search_space.csv"
TRAIN_CANDIDATES_CSV = "r57_2_long_enriched_candidates_train.csv"
HOLDOUT_CANDIDATES_CSV = "r57_2_long_enriched_candidates_holdout.csv"
READINESS_CSV = "r57_2_long_counter_edge_data_enrichment_readiness.csv"
FORBIDDEN_FEATURE_AUDIT_CSV = "r57_2_forbidden_feature_audit.csv"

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

ENRICHED_FEATURES = [
    "r57_2_funding_negative_pressure",
    "r57_2_funding_compression_reversal",
    "r57_2_oi_upside_impulse",
    "r57_2_oi_acceleration_upside",
    "r57_2_bull_spike_velocity",
    "r57_2_short_squeeze_proxy",
    "r57_2_market_breadth_upside",
    "r57_2_btc_eth_lead_upside_proxy",
    "r57_2_oversold_rebound_pressure",
    "r57_2_volatility_expansion_upside",
    "r57_2_liquidation_reversal_proxy",
    "r57_2_cross_symbol_upside_shock",
    "r57_2_rebound_after_local_loss",
    "r57_2_funding_oi_bullish_divergence",
    "r57_2_volume_confirmed_rebound",
    "r57_2_multi_signal_long_pressure",
]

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


def parse_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        if math.isfinite(float(value)):
            return float(value)
        return None
    text = str(value).strip()
    if not text or text.lower() in {"none", "null", "nan", "inf", "-inf"}:
        return None
    text = text.replace("%", "")
    try:
        v = float(text)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def value_or_zero(value: Any) -> float:
    parsed = parse_float(value)
    return 0.0 if parsed is None else parsed


def positive_part(value: Any) -> float:
    return max(0.0, value_or_zero(value))


def scale_value(value: Any, scale: float) -> float:
    return value_or_zero(value) / max(1e-12, abs(scale))


def safe_div(num: float, den: float) -> float:
    return num / den if abs(den) > 1e-12 else 0.0


def quantile(values: Sequence[float], q: float) -> float:
    clean = sorted(v for v in values if isinstance(v, (int, float)) and math.isfinite(float(v)))
    if not clean:
        return 0.0
    if len(clean) == 1:
        return float(clean[0])
    pos = (len(clean) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(clean[lo])
    return float(clean[lo] + (clean[hi] - clean[lo]) * (pos - lo))


def median_abs(values: Sequence[float]) -> float:
    clean = [abs(float(v)) for v in values if math.isfinite(float(v))]
    if not clean:
        return 1.0
    med = statistics.median(clean)
    return float(med if med > 1e-12 else 1.0)


def find_first_column(columns: Sequence[str], aliases: Sequence[str]) -> Optional[str]:
    lowered = {c.lower(): c for c in columns}
    for alias in aliases:
        if alias.lower() in lowered:
            return lowered[alias.lower()]
    for alias in aliases:
        a = alias.lower()
        for col in columns:
            cl = col.lower()
            if a in cl:
                return col
    return None


def pick_symbol_column(columns: Sequence[str]) -> Optional[str]:
    return find_first_column(columns, SYMBOL_CANDIDATES)


def pick_time_column(columns: Sequence[str]) -> Optional[str]:
    return find_first_column(columns, TIME_CANDIDATES)


def pick_alias_column(columns: Sequence[str], group: str) -> Optional[str]:
    return find_first_column(columns, ALIAS_GROUPS.get(group, []))


def load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def recursive_find(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for value in obj.values():
            found = recursive_find(value, key, None)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = recursive_find(item, key, None)
            if found is not None:
                return found
    return default


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "pass", "passed"}
    return False


def read_csv_rows(path: Path) -> List[Dict[str, Any]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return [dict(row) for row in csv.DictReader(f)]


def write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Optional[Sequence[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        keys: List[str] = []
        for row in rows:
            for key in row.keys():
                if key not in keys:
                    keys.append(key)
        fieldnames = keys
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def locate_dataset(project_root: Path, explicit: Optional[Path] = None) -> Optional[Path]:
    if explicit:
        p = explicit if explicit.is_absolute() else project_root / explicit
        return p if p.exists() else None
    for rel in DEFAULT_DATASET_CANDIDATES:
        p = project_root / rel
        if p.exists():
            return p
    return None


def find_label_column(columns: Sequence[str]) -> Optional[str]:
    lowered = {c.lower(): c for c in columns}
    for cand in LONG_LABEL_CANDIDATES:
        if cand.lower() in lowered:
            return lowered[cand.lower()]
    return None


def is_forbidden_feature(column: str, label_column: str) -> bool:
    c = column.lower()
    if c == label_column.lower():
        return True
    for token in FORBIDDEN_FEATURE_TOKENS:
        if token in c:
            return True
    return False


def safe_numeric_feature_columns(rows: Sequence[Dict[str, Any]], columns: Sequence[str], label_column: str) -> List[str]:
    safe: List[str] = []
    sample = list(rows[: min(len(rows), 250)])
    for col in columns:
        if is_forbidden_feature(col, label_column):
            continue
        valid = 0
        for row in sample:
            if parse_float(row.get(col)) is not None:
                valid += 1
        if valid >= max(3, int(0.05 * len(sample))):
            safe.append(col)
    return safe


def forbidden_feature_audit(columns: Sequence[str], label_column: str) -> List[Dict[str, Any]]:
    return [
        {
            "column": col,
            "is_label_column": str(col.lower() == label_column.lower()).lower(),
            "is_forbidden_feature": str(is_forbidden_feature(col, label_column)).lower(),
        }
        for col in columns
    ]


def group_keys(rows: Sequence[Dict[str, Any]], symbol_col: Optional[str], time_col: Optional[str]) -> Tuple[List[str], List[str]]:
    symbols = []
    times = []
    for idx, row in enumerate(rows):
        s = str(row.get(symbol_col, "GLOBAL")) if symbol_col else "GLOBAL"
        t = str(row.get(time_col, idx)) if time_col else str(idx)
        symbols.append(s)
        times.append(t)
    return symbols, times


def compute_enriched_features(rows: Sequence[Dict[str, Any]], train_row_count: int, columns: Sequence[str], label_column: str) -> Tuple[List[Dict[str, Any]], List[str], List[Dict[str, Any]]]:
    # LONG-only enrichment from current/prior information; no label/pnl/future columns are used as features.
    symbol_col = pick_symbol_column(columns)
    time_col = pick_time_column(columns)
    funding_col = pick_alias_column(columns, "funding")
    oi_col = pick_alias_column(columns, "open_interest")
    rsi_col = pick_alias_column(columns, "rsi")
    liquidation_col = pick_alias_column(columns, "liquidation")
    momentum_col = pick_alias_column(columns, "momentum")
    volume_col = pick_alias_column(columns, "volume")
    volatility_col = pick_alias_column(columns, "volatility")
    price_col = pick_alias_column(columns, "price")

    symbols, times = group_keys(rows, symbol_col, time_col)
    prior_by_symbol: Dict[str, Dict[str, Any]] = {}
    prior2_by_symbol: Dict[str, Dict[str, Any]] = {}

    # train-only scales
    train = list(rows[:train_row_count]) if train_row_count > 0 else list(rows)
    def series(col: Optional[str]) -> List[float]:
        if not col:
            return []
        return [v for v in (parse_float(r.get(col)) for r in train) if v is not None]

    funding_scale = median_abs(series(funding_col))
    oi_scale = median_abs(series(oi_col))
    liq_scale = median_abs(series(liquidation_col))
    momentum_scale = median_abs(series(momentum_col))
    volume_scale = median_abs(series(volume_col))
    volatility_scale = median_abs(series(volatility_col))
    price_scale = median_abs(series(price_col))

    # First pass: base current/prior by symbol and market breadth per timestamp.
    base_rows: List[Dict[str, Any]] = []
    market_ret_by_time: Dict[str, List[float]] = {}
    btc_eth_lead_by_time: Dict[str, List[float]] = {}
    for i, row in enumerate(rows):
        sym = symbols[i]
        t = times[i]
        prior = prior_by_symbol.get(sym, {})
        prior2 = prior2_by_symbol.get(sym, {})

        price = parse_float(row.get(price_col)) if price_col else None
        prior_price = parse_float(prior.get(price_col)) if price_col else None
        price_return = 0.0
        if price is not None and prior_price is not None and abs(prior_price) > 1e-12:
            price_return = (price - prior_price) / abs(prior_price)
        elif momentum_col:
            price_return = value_or_zero(row.get(momentum_col))

        funding = value_or_zero(row.get(funding_col)) if funding_col else 0.0
        prior_funding = value_or_zero(prior.get(funding_col)) if funding_col else 0.0
        oi = value_or_zero(row.get(oi_col)) if oi_col else 0.0
        prior_oi = value_or_zero(prior.get(oi_col)) if oi_col else 0.0
        prior2_oi = value_or_zero(prior2.get(oi_col)) if oi_col else 0.0
        volume = value_or_zero(row.get(volume_col)) if volume_col else 0.0
        prior_volume = value_or_zero(prior.get(volume_col)) if volume_col else 0.0
        volatility = value_or_zero(row.get(volatility_col)) if volatility_col else 0.0
        prior_volatility = value_or_zero(prior.get(volatility_col)) if volatility_col else 0.0
        rsi = parse_float(row.get(rsi_col)) if rsi_col else None
        liquidation = value_or_zero(row.get(liquidation_col)) if liquidation_col else 0.0
        prior_ret = 0.0
        if price_col:
            prior_price2 = parse_float(prior2.get(price_col)) if prior2 else None
            if prior_price is not None and prior_price2 is not None and abs(prior_price2) > 1e-12:
                prior_ret = (prior_price - prior_price2) / abs(prior_price2)

        base = {
            "_r57_2_price_return": price_return,
            "_r57_2_funding": funding,
            "_r57_2_funding_delta": funding - prior_funding,
            "_r57_2_oi_delta": oi - prior_oi,
            "_r57_2_oi_accel": (oi - prior_oi) - (prior_oi - prior2_oi),
            "_r57_2_volume_delta": volume - prior_volume,
            "_r57_2_volatility_delta": volatility - prior_volatility,
            "_r57_2_rsi": 50.0 if rsi is None else rsi,
            "_r57_2_liquidation": liquidation,
            "_r57_2_prior_return": prior_ret,
        }
        base_rows.append(base)
        market_ret_by_time.setdefault(t, []).append(price_return)
        if sym.upper().startswith("BTC") or sym.upper().startswith("ETH"):
            btc_eth_lead_by_time.setdefault(t, []).append(price_return)

        prior2_by_symbol[sym] = dict(prior)
        prior_by_symbol[sym] = dict(row)

    # market-level current bar only proxies.
    market_breadth: Dict[str, float] = {}
    market_lead: Dict[str, float] = {}
    for t, vals in market_ret_by_time.items():
        if vals:
            market_breadth[t] = sum(1 for v in vals if v > 0) / len(vals)
        else:
            market_breadth[t] = 0.0
    for t, vals in btc_eth_lead_by_time.items():
        market_lead[t] = statistics.mean([positive_part(v) for v in vals]) if vals else 0.0

    enriched: List[Dict[str, Any]] = []
    for i, row in enumerate(rows):
        t = times[i]
        b = base_rows[i]
        ret = b["_r57_2_price_return"]
        funding = b["_r57_2_funding"]
        funding_delta = b["_r57_2_funding_delta"]
        oi_delta = b["_r57_2_oi_delta"]
        oi_accel = b["_r57_2_oi_accel"]
        volume_delta = b["_r57_2_volume_delta"]
        vol_delta = b["_r57_2_volatility_delta"]
        rsi = b["_r57_2_rsi"]
        liquidation = b["_r57_2_liquidation"]
        prior_ret = b["_r57_2_prior_return"]

        funding_negative_pressure = positive_part(-scale_value(funding, funding_scale))
        funding_compression = positive_part(scale_value(funding_delta, funding_scale)) * funding_negative_pressure
        oi_upside = positive_part(ret) * positive_part(scale_value(oi_delta, oi_scale))
        oi_accel_upside = positive_part(ret) * positive_part(scale_value(oi_accel, oi_scale))
        bull_velocity = positive_part(scale_value(ret, max(1e-12, momentum_scale))) * (1.0 + positive_part(scale_value(volume_delta, volume_scale)))
        squeeze = positive_part(ret) * funding_negative_pressure * (1.0 + positive_part(scale_value(volume_delta, volume_scale)))
        breadth = market_breadth.get(t, 0.0)
        lead = market_lead.get(t, 0.0)
        oversold_rebound = positive_part(50.0 - rsi) / 50.0 * positive_part(ret)
        vol_exp_up = positive_part(ret) * positive_part(scale_value(vol_delta, volatility_scale))
        liq_rev = positive_part(scale_value(liquidation, liq_scale)) * positive_part(ret) * (1.0 + funding_negative_pressure)
        cross_up = breadth * positive_part(ret)
        rebound_after_loss = positive_part(-prior_ret) * positive_part(ret)
        funding_oi_div = funding_negative_pressure * positive_part(scale_value(oi_delta, oi_scale)) * positive_part(ret)
        vol_confirm = positive_part(ret) * (1.0 + positive_part(scale_value(volume_delta, volume_scale)))
        multi_signal = (
            funding_negative_pressure
            + funding_compression
            + oi_upside
            + bull_velocity
            + breadth
            + lead
            + oversold_rebound
            + vol_exp_up
            + liq_rev
        ) / 9.0

        new_row = dict(row)
        updates = {
            "r57_2_funding_negative_pressure": funding_negative_pressure,
            "r57_2_funding_compression_reversal": funding_compression,
            "r57_2_oi_upside_impulse": oi_upside,
            "r57_2_oi_acceleration_upside": oi_accel_upside,
            "r57_2_bull_spike_velocity": bull_velocity,
            "r57_2_short_squeeze_proxy": squeeze,
            "r57_2_market_breadth_upside": breadth,
            "r57_2_btc_eth_lead_upside_proxy": lead,
            "r57_2_oversold_rebound_pressure": oversold_rebound,
            "r57_2_volatility_expansion_upside": vol_exp_up,
            "r57_2_liquidation_reversal_proxy": liq_rev,
            "r57_2_cross_symbol_upside_shock": cross_up,
            "r57_2_rebound_after_local_loss": rebound_after_loss,
            "r57_2_funding_oi_bullish_divergence": funding_oi_div,
            "r57_2_volume_confirmed_rebound": vol_confirm,
            "r57_2_multi_signal_long_pressure": multi_signal,
        }
        for key, value in updates.items():
            new_row[key] = round(float(value), 12)
        enriched.append(new_row)

    coverage: List[Dict[str, Any]] = []
    for feature in ENRICHED_FEATURES:
        vals = [parse_float(r.get(feature)) for r in enriched]
        valid = [v for v in vals if v is not None]
        nonzero = [v for v in valid if abs(v) > 1e-12]
        coverage.append(
            {
                "feature": feature,
                "valid_count": len(valid),
                "nonzero_count": len(nonzero),
                "coverage_percent": round(100.0 * len(valid) / max(1, len(enriched)), 6),
                "nonzero_percent": round(100.0 * len(nonzero) / max(1, len(enriched)), 6),
            }
        )
    return enriched, list(ENRICHED_FEATURES), coverage


def evaluate_mask(rows: Sequence[Dict[str, Any]], label_column: str, mask: Sequence[bool]) -> Dict[str, Any]:
    labels: List[float] = []
    for row, keep in zip(rows, mask):
        if keep:
            v = parse_float(row.get(label_column))
            if v is not None:
                labels.append(v)
    count = len(labels)
    wins = sum(1 for x in labels if x > 0)
    losses = sum(1 for x in labels if x < 0)
    flats = count - wins - losses
    gross_profit = sum(x for x in labels if x > 0)
    gross_loss = -sum(x for x in labels if x < 0)
    pf = gross_profit / gross_loss if gross_loss > 1e-12 else (999.0 if gross_profit > 0 else 0.0)
    return {
        "event_count": count,
        "win_count": wins,
        "loss_count": losses,
        "flat_count": flats,
        "win_rate_percent": round(100.0 * wins / max(1, wins + losses), 6),
        "avg_net_r": round(statistics.mean(labels), 8) if labels else 0.0,
        "net_r": round(sum(labels), 8),
        "profit_factor": round(pf, 8),
    }


def build_search_space(rows: Sequence[Dict[str, Any]], train_row_count: int, features: Sequence[str]) -> List[CandidateSpec]:
    train = list(rows[:train_row_count]) if train_row_count > 0 else list(rows)
    specs: List[CandidateSpec] = []
    for feature in features:
        values = [v for v in (parse_float(r.get(feature)) for r in train) if v is not None]
        positive_values = [v for v in values if v > 0]
        if len(positive_values) < max(10, int(0.001 * len(train))):
            continue
        for q_name, q in [("q65", 0.65), ("q75", 0.75), ("q85", 0.85), ("q90", 0.90)]:
            threshold = quantile(values, q)
            if not math.isfinite(threshold):
                continue
            specs.append(
                CandidateSpec(
                    candidate_id=f"R57_2_LONG_{feature.upper()}_{q_name.upper()}",
                    family=feature.replace("r57_2_", "LONG_").upper(),
                    constraints=(Constraint(feature, ">=", float(threshold), q_name),),
                    source="R57_2_DATA_ENRICHMENT_SEARCH_SPACE",
                )
            )
    # Add selected pair candidates from high-level features without using label data.
    pair_features = [
        ("r57_2_short_squeeze_proxy", "r57_2_market_breadth_upside"),
        ("r57_2_funding_oi_bullish_divergence", "r57_2_bull_spike_velocity"),
        ("r57_2_oversold_rebound_pressure", "r57_2_volume_confirmed_rebound"),
        ("r57_2_btc_eth_lead_upside_proxy", "r57_2_cross_symbol_upside_shock"),
    ]
    for a, b in pair_features:
        if a not in features or b not in features:
            continue
        av = [v for v in (parse_float(r.get(a)) for r in train) if v is not None]
        bv = [v for v in (parse_float(r.get(b)) for r in train) if v is not None]
        if not av or not bv:
            continue
        specs.append(
            CandidateSpec(
                candidate_id=f"R57_2_LONG_PAIR_{a.upper()}__{b.upper()}",
                family="LONG_PAIR_ENRICHED_COUNTER_EDGE",
                constraints=(Constraint(a, ">=", quantile(av, 0.70), "q70"), Constraint(b, ">=", quantile(bv, 0.70), "q70")),
                source="R57_2_DATA_ENRICHMENT_PAIR_SEARCH_SPACE",
            )
        )
    return specs


def mask_for_spec(rows: Sequence[Dict[str, Any]], spec: CandidateSpec) -> List[bool]:
    mask: List[bool] = []
    for row in rows:
        keep = True
        for c in spec.constraints:
            v = parse_float(row.get(c.column))
            if v is None:
                keep = False
                break
            if c.operator == ">=":
                keep = keep and v >= c.threshold
            elif c.operator == "<=":
                keep = keep and v <= c.threshold
            else:
                keep = False
            if not keep:
                break
        mask.append(keep)
    return mask


def spec_to_row(spec: CandidateSpec) -> Dict[str, Any]:
    return {
        "candidate_id": spec.candidate_id,
        "family": spec.family,
        "constraint_count": len(spec.constraints),
        "constraints": ";".join(f"{c.column}{c.operator}{round(c.threshold, 10)}[{c.quantile}]" for c in spec.constraints),
        "source": spec.source,
    }


def select_train_candidates(rows: Sequence[Dict[str, Any]], train_row_count: int, label_column: str, specs: Sequence[CandidateSpec]) -> Tuple[List[Dict[str, Any]], List[CandidateSpec]]:
    train = list(rows[:train_row_count])
    min_train_events = max(35, min(250, int(0.0025 * max(1, len(train)))))
    selected_rows: List[Dict[str, Any]] = []
    selected_specs: List[CandidateSpec] = []
    for spec in specs:
        mask = mask_for_spec(train, spec)
        metrics = evaluate_mask(train, label_column, mask)
        passed = (
            metrics["event_count"] >= min_train_events
            and metrics["avg_net_r"] > 0.0
            and metrics["profit_factor"] >= 1.02
            and metrics["win_rate_percent"] >= 47.5
        )
        row = spec_to_row(spec)
        row.update({f"train_{k}": v for k, v in metrics.items()})
        row["min_train_events"] = min_train_events
        row["train_candidate_selected"] = str(passed).lower()
        selected_rows.append(row)
        if passed:
            selected_specs.append(spec)
    selected_rows.sort(key=lambda r: (str(r.get("train_candidate_selected")) != "true", -float(r.get("train_avg_net_r", 0)), -float(r.get("train_event_count", 0))))
    return selected_rows, selected_specs


def validate_holdout_candidates(rows: Sequence[Dict[str, Any]], train_row_count: int, label_column: str, specs: Sequence[CandidateSpec]) -> Tuple[List[Dict[str, Any]], List[CandidateSpec]]:
    holdout = list(rows[train_row_count:])
    min_holdout_events = max(20, min(120, int(0.002 * max(1, len(holdout)))))
    validated_rows: List[Dict[str, Any]] = []
    validated_specs: List[CandidateSpec] = []
    for spec in specs:
        mask = mask_for_spec(holdout, spec)
        metrics = evaluate_mask(holdout, label_column, mask)
        passed = (
            metrics["event_count"] >= min_holdout_events
            and metrics["avg_net_r"] > 0.0
            and metrics["profit_factor"] >= 1.01
            and metrics["win_rate_percent"] >= 47.0
        )
        row = spec_to_row(spec)
        row.update({f"holdout_{k}": v for k, v in metrics.items()})
        row["min_holdout_events"] = min_holdout_events
        row["holdout_candidate_validated"] = str(passed).lower()
        validated_rows.append(row)
        if passed:
            validated_specs.append(spec)
    validated_rows.sort(key=lambda r: (str(r.get("holdout_candidate_validated")) != "true", -float(r.get("holdout_avg_net_r", 0)), -float(r.get("holdout_event_count", 0))))
    return validated_rows, validated_specs


def write_source_review(memory_dir: Path, source: Dict[str, Any]) -> None:
    write_csv(memory_dir / SOURCE_REVIEW_CSV, [{"key": k, "value": v} for k, v in source.items()], ["key", "value"])


def run_review(project_root: Path, memory_dir: Path, dataset_path: Optional[Path] = None, overwrite: bool = False) -> Dict[str, Any]:
    memory_dir = memory_dir if memory_dir.is_absolute() else project_root / memory_dir
    memory_dir.mkdir(parents=True, exist_ok=True)
    source_r57_1_path = memory_dir / SOURCE_R57_1_REPORT
    source_r57_1 = load_json(source_r57_1_path)
    source_report_loaded = bool(source_r57_1)
    source_ready = bool(
        as_bool(recursive_find(source_r57_1, "feature_expansion_completed", False))
        and as_bool(recursive_find(source_r57_1, "source_ready_for_feature_expansion", False))
        and not as_bool(recursive_find(source_r57_1, "long_counter_edge_candidate_found", False))
    )
    source_next = str(recursive_find(source_r57_1, "next_step_allowed", ""))
    if "R57_2" in source_next:
        source_ready = True

    source_short_delta = as_bool(recursive_find(source_r57_1, "source_short_delta_exposure_detected", False))
    source_long_required = as_bool(recursive_find(source_r57_1, "source_long_counter_edge_required", False))
    source_max_drawdown = parse_float(recursive_find(source_r57_1, "source_max_drawdown_r", None))

    source_summary = {
        "source_r57_1_report_loaded": source_report_loaded,
        "source_ready_for_data_enrichment": source_ready,
        "source_short_delta_exposure_detected": source_short_delta,
        "source_long_counter_edge_required": source_long_required,
        "source_max_drawdown_r": source_max_drawdown,
        "source_next_step_allowed": source_next,
    }
    write_source_review(memory_dir, source_summary)

    dataset = locate_dataset(project_root, dataset_path)
    rows: List[Dict[str, Any]] = []
    columns: List[str] = []
    label_column: Optional[str] = None
    dataset_loaded = False
    if dataset is not None:
        try:
            rows = read_csv_rows(dataset)
            dataset_loaded = bool(rows)
            columns = list(rows[0].keys()) if rows else []
            label_column = find_label_column(columns)
        except Exception:
            dataset_loaded = False
            rows = []
            columns = []
            label_column = None

    total_row_count = len(rows)
    train_row_count = int(total_row_count * 0.70) if total_row_count else 0
    holdout_row_count = total_row_count - train_row_count

    blocker_summary: List[str] = []
    if not source_report_loaded:
        blocker_summary.append("SOURCE_R57_1_REPORT_MISSING")
    if source_report_loaded and not source_ready:
        blocker_summary.append("SOURCE_R57_1_NOT_READY_FOR_DATA_ENRICHMENT")
    if not source_long_required:
        blocker_summary.append("SOURCE_LONG_COUNTER_EDGE_NOT_REQUIRED")
    if not dataset_loaded:
        blocker_summary.append("DATASET_NOT_LOADED")
    if dataset_loaded and not label_column:
        blocker_summary.append("LONG_NET_R_LABEL_COLUMN_MISSING")

    enriched_rows: List[Dict[str, Any]] = []
    enriched_features: List[str] = []
    coverage_rows: List[Dict[str, Any]] = []
    search_space: List[CandidateSpec] = []
    train_candidate_rows: List[Dict[str, Any]] = []
    selected_specs: List[CandidateSpec] = []
    holdout_candidate_rows: List[Dict[str, Any]] = []
    validated_specs: List[CandidateSpec] = []

    forbidden_rows = forbidden_feature_audit(columns, label_column or "long_net_r") if columns else []
    forbidden_count = sum(1 for r in forbidden_rows if str(r.get("is_forbidden_feature")) == "true")

    if dataset_loaded and label_column:
        enriched_rows, enriched_features, coverage_rows = compute_enriched_features(rows, train_row_count, columns, label_column)
        search_space = build_search_space(enriched_rows, train_row_count, enriched_features)
        train_candidate_rows, selected_specs = select_train_candidates(enriched_rows, train_row_count, label_column, search_space)
        holdout_candidate_rows, validated_specs = validate_holdout_candidates(enriched_rows, train_row_count, label_column, selected_specs)

        sample_fields = list(columns)[:20] + [f for f in enriched_features if f not in columns]
        write_csv(memory_dir / ENRICHED_FEATURE_SAMPLE_CSV, enriched_rows[:250], sample_fields)
        write_csv(memory_dir / ENRICHED_FEATURE_COVERAGE_CSV, coverage_rows)
        write_csv(memory_dir / FROZEN_SEARCH_SPACE_CSV, [spec_to_row(s) for s in search_space])
        write_csv(memory_dir / TRAIN_CANDIDATES_CSV, train_candidate_rows)
        write_csv(memory_dir / HOLDOUT_CANDIDATES_CSV, holdout_candidate_rows)
    else:
        write_csv(memory_dir / ENRICHED_FEATURE_SAMPLE_CSV, [])
        write_csv(memory_dir / ENRICHED_FEATURE_COVERAGE_CSV, [])
        write_csv(memory_dir / FROZEN_SEARCH_SPACE_CSV, [])
        write_csv(memory_dir / TRAIN_CANDIDATES_CSV, [])
        write_csv(memory_dir / HOLDOUT_CANDIDATES_CSV, [])

    write_csv(memory_dir / FORBIDDEN_FEATURE_AUDIT_CSV, forbidden_rows)

    long_counter_edge_candidate_found = len(validated_specs) > 0
    if dataset_loaded and label_column and not selected_specs:
        blocker_summary.append("NO_LONG_COUNTER_EDGE_TRAIN_CANDIDATE_SELECTED_AFTER_DATA_ENRICHMENT")
    if dataset_loaded and label_column and not validated_specs:
        blocker_summary.append("NO_LONG_COUNTER_EDGE_CANDIDATE_VALIDATED_AFTER_DATA_ENRICHMENT")

    data_enrichment_completed = bool(enriched_features) and len(enriched_features) == len(ENRICHED_FEATURES)
    r57_2_passed = bool(source_ready and source_long_required and dataset_loaded and label_column and data_enrichment_completed and long_counter_edge_candidate_found)
    decision = (
        "R57_2_DATA_ENRICHMENT_COMPLETED_READY_FOR_LONG_COUNTER_EDGE_CATALOG_REVIEW_NO_ACTIVATION"
        if r57_2_passed
        else "R57_2_DATA_ENRICHMENT_COMPLETED_HELD_NO_VALIDATED_LONG_EDGE_NO_ACTIVATION"
    )
    next_step_allowed = (
        "R57_3_LONG_COUNTER_EDGE_CATALOG_REVIEW_NO_ACTIVATION" if r57_2_passed else "R57_3_LONG_COUNTER_EDGE_ALTERNATIVE_DATA_OR_RULE_FAMILY_REDESIGN_NO_ACTIVATION"
    )

    readiness_row = {
        "r57_2_passed": str(r57_2_passed).lower(),
        "long_counter_edge_candidate_found": str(long_counter_edge_candidate_found).lower(),
        "selected_train_candidate_count": len(selected_specs),
        "holdout_validated_candidate_count": len(validated_specs),
        "next_step_allowed": next_step_allowed,
    }
    write_csv(memory_dir / READINESS_CSV, [readiness_row])

    report = {
        "r57_2_status": "LONG_COUNTER_EDGE_DATA_ENRICHMENT_RESEARCH_COMPLETED",
        "r57_2_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_at_utc": utc_now(),
        **source_summary,
        "dataset_loaded": dataset_loaded,
        "dataset_path": str(dataset) if dataset else None,
        "total_row_count": total_row_count,
        "train_row_count": train_row_count,
        "holdout_row_count": holdout_row_count,
        "long_net_r_column": label_column,
        "enriched_feature_count": len(enriched_features),
        "usable_enriched_feature_count": len([r for r in coverage_rows if int(r.get("valid_count", 0)) > 0]) if coverage_rows else 0,
        "frozen_enriched_search_condition_count": len(search_space),
        "selected_train_candidate_count": len(selected_specs),
        "holdout_validated_candidate_count": len(validated_specs),
        "long_counter_edge_candidate_found": long_counter_edge_candidate_found,
        "data_enrichment_completed": data_enrichment_completed,
        "forbidden_search_space_count": 0,
        "forbidden_feature_audit_count": forbidden_count,
        "long_net_r_used_as_label_only": bool(label_column),
        "best_net_r_used_as_feature": False,
        "short_net_r_used_as_feature": False,
        "holdout_touched_after_train_selection_only": True,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "runtime_activation_created": False,
        "r57_2_passed": r57_2_passed,
        "next_step_allowed": next_step_allowed,
        "blocker_summary": blocker_summary,
        "report_path": str(memory_dir / REPORT_NAME),
    }
    (memory_dir / REPORT_NAME).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def print_report(report: Dict[str, Any]) -> None:
    ordered = [
        "r57_2_status",
        "r57_2_decision",
        "version",
        "source_r57_1_report_loaded",
        "source_ready_for_data_enrichment",
        "source_short_delta_exposure_detected",
        "source_long_counter_edge_required",
        "source_max_drawdown_r",
        "dataset_loaded",
        "dataset_path",
        "total_row_count",
        "train_row_count",
        "holdout_row_count",
        "long_net_r_column",
        "enriched_feature_count",
        "usable_enriched_feature_count",
        "frozen_enriched_search_condition_count",
        "selected_train_candidate_count",
        "holdout_validated_candidate_count",
        "long_counter_edge_candidate_found",
        "data_enrichment_completed",
        "forbidden_search_space_count",
        "r57_2_passed",
        "next_step_allowed",
        "paper_order_request_created",
        "real_order_request_created",
        "real_order_submitted",
        "live_trading",
        "network_used",
        "blocker_summary",
        "report_path",
    ]
    for key in ordered:
        print(f"{key}={report.get(key)}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--memory-dir", default=str(DEFAULT_MEMORY_SUBDIR))
    parser.add_argument("--dataset-path", default=None)
    parser.add_argument("--overwrite", "--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)

    project_root = Path(args.project_root).resolve()
    dataset_path = Path(args.dataset_path) if args.dataset_path else None
    report = run_review(project_root, Path(args.memory_dir), dataset_path, overwrite=args.overwrite)
    if args.progress:
        print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
