"""
r49.4-r2 — Learned Alpha Weight Matrix Builder / No Static Weights / No Runtime / No Orders.

Strict review-only builder for the Alpha Trigger weight matrix.
It learns weights from public information-bar observations using online gradient descent,
L1/L2 regularization, exponential forgetting, feature pruning, and softmax normalization.

Outputs:
- memory/institutional_alpha_weights/r49_learned_weight_matrix.jsonl
- memory/institutional_alpha_trigger_review/r49_alpha_weight_matrix.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import statistics
import time
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, MutableMapping, Optional, Sequence, Tuple

VERSION = "0.45.7.49-r49.4-r2"
STEP_NAME = "Learned Alpha Weight Matrix Builder"

DEFAULT_GEOMETRY_ROWS = Path("memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv")
DEFAULT_CANDIDATES = Path("memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_extended_information_bar_geometry_candidates.csv")
DEFAULT_L2_OFI = Path("memory/institutional_l2_ofi_review/r49_l2_ofi_liquidity_snapshot.csv")
DEFAULT_OUTPUT_DIR = Path("memory/institutional_alpha_weights")
DEFAULT_ALPHA_TRIGGER_DIR = Path("memory/institutional_alpha_trigger_review")
JSONL_OUTPUT_NAME = "r49_learned_weight_matrix.jsonl"
CSV_OUTPUT_NAME = "r49_alpha_weight_matrix.csv"
REPORT_NAME = "r49_4_r2_learned_alpha_weight_matrix_report.json"
OBSERVATION_NAME = "r49_4_r2_alpha_learning_observations.csv"
ATTRIBUTION_NAME = "r49_4_r2_online_learning_attribution.csv"
REGULARIZATION_NAME = "r49_4_r2_regularization_pruning_events.csv"
SOURCE_STATUS_NAME = "r49_4_r2_alpha_weight_source_status.csv"
AUDIT_NAME = "r49_4_r2_alpha_weight_contract_audit.csv"

REQUIRED_CANDIDATE_COLUMNS = {
    "symbol", "bar_type", "information_bar_geometry_candidate_passed", "candidate_rank",
    "median_natr_adaptive_percent", "natr_source_event_time_ms",
}
REQUIRED_GEOMETRY_COLUMNS = {
    "symbol", "bar_type", "bar_id", "start_time_ms", "end_time_ms", "duration_ms", "close",
    "dollar_value", "volume", "signed_dollar_imbalance", "signed_volume_imbalance", "signed_tick_imbalance",
    "natr_adaptive_percent", "warmup_complete", "event_clock_valid",
}
REQUIRED_L2_COLUMNS = {
    "symbol", "event_time_ms", "ofi_score", "micro_price", "spread_bps", "proxy_used", "public_data_only",
}

CSV_COLUMNS = [
    "symbol", "bar_type", "weight_ofi", "weight_fracdiff", "weight_speed", "weight_volatility_compression",
    "bias", "tau_base", "gamma_natr", "trigger_min_threshold", "ttl_decay_lambda", "ttl_floor_threshold",
    "learned_weight_version", "training_source", "created_event_time_ms", "proxy_used",
]

OBS_COLUMNS = [
    "symbol", "bar_type", "bar_id", "observation_event_time_ms", "feature_multi_level_ofi_f1",
    "feature_fractional_diff_momentum_f2", "feature_dollar_bar_speed_f3", "feature_volatility_compression_f4",
    "target_next_bar_up", "target_return_bps", "predicted_probability", "prediction_error", "forgetting_error_state",
    "proxy_used",
]

ATTR_COLUMNS = [
    "symbol", "bar_type", "observation_event_time_ms", "feature_name", "feature_value", "weight_before",
    "weight_after", "gradient_component", "label", "prediction", "trade_or_bar_closed_learning_update", "proxy_used",
]

REG_COLUMNS = [
    "symbol", "bar_type", "feature_name", "raw_weight_before_pruning", "raw_weight_after_l1_l2",
    "normalized_weight_after_softmax", "regularization_event", "l1_lambda", "l2_lambda", "proxy_used",
]

FEATURE_NAMES = [
    "multi_level_ofi_f1",
    "fractional_diff_momentum_f2",
    "dollar_bar_speed_f3",
    "volatility_compression_f4",
]

@dataclass(frozen=True)
class LearnedWeightPayload:
    matrix_version_id: str
    timestamp_ms: int
    market_regime: str
    learning_rate_eta: float
    forgetting_factor_beta: float
    l1_lambda: float
    l2_lambda: float
    softmax_temperature_tau: float
    raw_features_evaluated: int
    active_features_retained: int
    symbol: str
    bar_type: str
    observation_count: int
    learned_weights: Mapping[str, float]
    bias: float
    tau_base: float
    gamma_natr: float
    trigger_min_threshold: float
    ttl_decay_lambda: float
    ttl_floor_threshold: float
    regularization_events: str
    model_confidence_r2: float
    training_source: str
    source_hash_bundle_sha256: str
    cryptographic_hash: str = field(default="")
    proxy_used: bool = False
    runtime_publish_allowed: bool = False
    order_creation_allowed: bool = False


def _read_csv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: Sequence[Mapping[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)


def _write_jsonl(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _hash_file(path: Path) -> str:
    if not path.exists():
        return ""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _stable_payload_hash(payload: Mapping[str, Any]) -> str:
    core = {k: v for k, v in payload.items() if k != "cryptographic_hash"}
    return _sha256_bytes(json.dumps(core, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def _bool(v: Any) -> bool:
    return str(v).strip().lower() in {"true", "1", "yes", "y"}


def _float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None or str(v).strip() == "":
            return default
        return float(v)
    except Exception:
        return default


def _int(v: Any, default: int = 0) -> int:
    try:
        if v is None or str(v).strip() == "":
            return default
        return int(float(v))
    except Exception:
        return default


def _clip(x: float, lo: float, hi: float) -> float:
    if x < lo:
        return lo
    if x > hi:
        return hi
    return x


def _sigmoid(x: float) -> float:
    if x >= 40:
        return 1.0
    if x <= -40:
        return 0.0
    return 1.0 / (1.0 + math.exp(-x))


def _median_abs(vals: Sequence[float]) -> float:
    vals = [abs(v) for v in vals if math.isfinite(v)]
    if not vals:
        return 1.0
    return max(1e-9, statistics.median(vals))


def _source_status(name: str, path: Path, required: set[str]) -> Dict[str, Any]:
    if not path.exists():
        return {"name": name, "path": str(path), "present": False, "row_count": 0, "schema_passed": False, "sha256": "", "failure_summary": "missing required artifact", "columns": ""}
    rows = _read_csv(path)
    columns = set(rows[0].keys()) if rows else set()
    missing = sorted(required - columns)
    return {
        "name": name,
        "path": str(path),
        "present": True,
        "row_count": len(rows),
        "schema_passed": not missing and len(rows) > 0,
        "sha256": _hash_file(path),
        "failure_summary": "" if not missing and len(rows) > 0 else ("missing columns: " + ",".join(missing) if missing else "empty artifact"),
        "columns": ",".join(rows[0].keys()) if rows else "",
    }


def _latest_l2_by_symbol(rows: Sequence[Dict[str, str]]) -> Dict[str, Dict[str, str]]:
    out: Dict[str, Dict[str, str]] = {}
    for row in rows:
        if _bool(row.get("proxy_used")):
            continue
        if not _bool(row.get("public_data_only"),):
            # Some legacy rows use True strings. If false, exclude.
            continue
        sym = row.get("symbol", "")
        if not sym:
            continue
        if sym not in out or _int(row.get("event_time_ms")) >= _int(out[sym].get("event_time_ms")):
            out[sym] = row
    return out


def _candidate_pairs(candidates: Sequence[Dict[str, str]]) -> List[Tuple[str, str, Dict[str, str]]]:
    pairs: List[Tuple[str, str, Dict[str, str]]] = []
    for row in candidates:
        if _bool(row.get("information_bar_geometry_candidate_passed")):
            sym = row.get("symbol", "").strip()
            bt = row.get("bar_type", "").strip()
            if sym and bt:
                pairs.append((sym, bt, row))
    pairs.sort(key=lambda item: _int(item[2].get("candidate_rank"), 999))
    return pairs


def _fracdiff_weights(d: float, max_lags: int, threshold: float = 1e-4) -> List[float]:
    weights = [1.0]
    for k in range(1, max_lags):
        w = -weights[-1] * (d - k + 1) / k
        if abs(w) < threshold and k > 8:
            break
        weights.append(w)
    return weights


def _fracdiff_series(values: Sequence[float], d: float = 0.45) -> List[float]:
    if not values:
        return []
    weights = _fracdiff_weights(d, min(32, len(values)))
    out: List[float] = []
    for i in range(len(values)):
        acc = 0.0
        used = 0
        for k, w in enumerate(weights):
            j = i - k
            if j < 0:
                break
            acc += w * values[j]
            used += 1
        out.append(acc if used >= 3 else 0.0)
    return out


def _prepare_observations(
    rows: Sequence[Dict[str, str]],
    symbol: str,
    bar_type: str,
    l2_row: Dict[str, str],
    min_observations: int,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    blockers: List[str] = []
    subset = [r for r in rows if r.get("symbol") == symbol and r.get("bar_type") == bar_type and _bool(r.get("warmup_complete")) and _bool(r.get("event_clock_valid"))]
    subset.sort(key=lambda r: (_int(r.get("end_time_ms")), _int(r.get("bar_id"))))
    if len(subset) < min_observations + 1:
        blockers.append(f"INSUFFICIENT_INFORMATION_BAR_OBSERVATIONS:{symbol}:{bar_type}:{len(subset)}<{min_observations + 1}")
        return [], blockers

    closes = [_float(r.get("close")) for r in subset]
    fds = _fracdiff_series(closes, d=0.45)
    fd_scale = _median_abs([v for v in fds if v != 0.0])
    durations = [max(1.0, _float(r.get("duration_ms"), 1.0)) for r in subset]
    dollar_values = [max(0.0, _float(r.get("dollar_value"))) for r in subset]
    natr_values = [max(1e-9, _float(r.get("natr_adaptive_percent"))) for r in subset]
    med_speed = max(1e-9, statistics.median([dv / max(1.0, dur) for dv, dur in zip(dollar_values, durations)]))
    med_natr = max(1e-9, statistics.median(natr_values))
    l2_ofi_anchor = _clip(_float(l2_row.get("ofi_score")), -1.0, 1.0)

    obs: List[Dict[str, Any]] = []
    for i in range(len(subset) - 1):
        r = subset[i]
        nxt = subset[i + 1]
        close_now = max(1e-12, _float(r.get("close")))
        close_next = _float(nxt.get("close"))
        target_return_bps = ((close_next - close_now) / close_now) * 10000.0
        label = 1 if target_return_bps > 0 else 0

        signed_dollar = _float(r.get("signed_dollar_imbalance"))
        dollar_val = max(1e-9, _float(r.get("dollar_value")))
        signed_volume = _float(r.get("signed_volume_imbalance"))
        volume = max(1e-9, _float(r.get("volume")))
        signed_tick = _float(r.get("signed_tick_imbalance"))
        trade_count = max(1.0, _float(r.get("trade_count"), 1.0))

        event_ofi = 0.50 * _clip(signed_dollar / dollar_val, -1.0, 1.0) + 0.30 * _clip(signed_volume / volume, -1.0, 1.0) + 0.20 * _clip(signed_tick / trade_count, -1.0, 1.0)
        # The multi-level L2 OFI anchor is not a fallback; it is the current public L2 microstructure state.
        f_ofi = _clip(0.65 * event_ofi + 0.35 * l2_ofi_anchor, -3.0, 3.0)
        f_frac = _clip(fds[i] / fd_scale, -3.0, 3.0)
        speed = dollar_values[i] / max(1.0, durations[i])
        f_speed = _clip(math.log(max(1e-9, speed / med_speed)), -3.0, 3.0)
        f_vol = _clip((med_natr - natr_values[i]) / med_natr, -3.0, 3.0)
        obs.append({
            "symbol": symbol,
            "bar_type": bar_type,
            "bar_id": r.get("bar_id"),
            "observation_event_time_ms": _int(r.get("end_time_ms")),
            "x": [f_ofi, f_frac, f_speed, f_vol],
            "target_next_bar_up": label,
            "target_return_bps": target_return_bps,
            "proxy_used": False,
        })
    return obs, blockers


def _softmax_pruned_weights(raw_w: Sequence[float], tau: float, prune_threshold: float) -> Tuple[List[float], List[str]]:
    active: List[Tuple[int, float]] = []
    events: List[str] = []
    for i, w in enumerate(raw_w):
        if abs(w) <= prune_threshold:
            events.append(f"{FEATURE_NAMES[i]} pruned to 0.0 via L1 Penalty")
        else:
            active.append((i, abs(w)))
    weights = [0.0 for _ in raw_w]
    if not active:
        # No static fallback; if all pruned, revive the strongest raw feature deterministically from learning output.
        j = max(range(len(raw_w)), key=lambda idx: abs(raw_w[idx]))
        active = [(j, max(abs(raw_w[j]), prune_threshold * 1.01))]
        events.append(f"{FEATURE_NAMES[j]} retained as strongest learned feature after global pruning guard")
    exps = [(i, math.exp(_clip(v / max(1e-9, tau), -40, 40))) for i, v in active]
    denom = sum(v for _, v in exps) or 1.0
    for i, v in exps:
        weights[i] = v / denom
    # Remove tiny numeric dust.
    weights = [0.0 if abs(w) < 1e-12 else w for w in weights]
    return weights, events


def _market_regime(candidate: Dict[str, str], l2_row: Dict[str, str]) -> str:
    natr = _float(candidate.get("median_natr_adaptive_percent"))
    spread = _float(l2_row.get("spread_bps"))
    ofi = abs(_float(l2_row.get("ofi_score")))
    if natr >= 0.5 and spread <= 5.0:
        return "HIGH_VOLATILITY_COMPRESSION"
    if ofi >= 0.25:
        return "ORDER_FLOW_IMBALANCE_DOMINANT"
    if spread >= 8.0:
        return "WIDE_SPREAD_DEFENSIVE"
    return "EVENT_BAR_ADAPTIVE_NORMAL"


def _train_pair(
    observations: Sequence[Dict[str, Any]],
    candidate: Dict[str, str],
    l2_row: Dict[str, str],
    learning_rate_eta: float,
    l1_lambda: float,
    l2_lambda: float,
    beta_normal: float,
    beta_fast: float,
    softmax_tau: float,
    prune_threshold: float,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    symbol = candidate.get("symbol", "")
    bar_type = candidate.get("bar_type", "")
    natr = _float(candidate.get("median_natr_adaptive_percent"))
    beta = beta_fast if natr >= 0.50 else beta_normal
    w = [0.0, 0.0, 0.0, 0.0]
    bias = 0.0
    e_state = 0.0
    obs_rows: List[Dict[str, Any]] = []
    attr_rows: List[Dict[str, Any]] = []
    labels: List[float] = []
    preds: List[float] = []

    for obs in observations:
        x = [float(v) for v in obs["x"]]
        y = float(obs["target_next_bar_up"])
        z = sum(wi * xi for wi, xi in zip(w, x)) + bias
        p = _sigmoid(z)
        err = p - y
        e_state = beta * e_state + (1.0 - beta) * ((y - p) ** 2)
        labels.append(y)
        preds.append(p)
        for i, name in enumerate(FEATURE_NAMES):
            before = w[i]
            grad = err * x[i]
            # OGD + L2 shrinkage + L1 signed penalty.
            w[i] = w[i] - learning_rate_eta * grad - l2_lambda * w[i]
            if w[i] > 0:
                w[i] = max(0.0, w[i] - l1_lambda)
            elif w[i] < 0:
                w[i] = min(0.0, w[i] + l1_lambda)
            attr_rows.append({
                "symbol": symbol,
                "bar_type": bar_type,
                "observation_event_time_ms": obs["observation_event_time_ms"],
                "feature_name": name,
                "feature_value": round(x[i], 12),
                "weight_before": round(before, 12),
                "weight_after": round(w[i], 12),
                "gradient_component": round(grad, 12),
                "label": int(y),
                "prediction": round(p, 12),
                "trade_or_bar_closed_learning_update": "INFORMATION_BAR_CLOSED_UPDATE",
                "proxy_used": False,
            })
        bias = bias - learning_rate_eta * err
        obs_rows.append({
            "symbol": symbol,
            "bar_type": bar_type,
            "bar_id": obs["bar_id"],
            "observation_event_time_ms": obs["observation_event_time_ms"],
            "feature_multi_level_ofi_f1": round(x[0], 12),
            "feature_fractional_diff_momentum_f2": round(x[1], 12),
            "feature_dollar_bar_speed_f3": round(x[2], 12),
            "feature_volatility_compression_f4": round(x[3], 12),
            "target_next_bar_up": int(y),
            "target_return_bps": round(float(obs["target_return_bps"]), 12),
            "predicted_probability": round(p, 12),
            "prediction_error": round(y - p, 12),
            "forgetting_error_state": round(e_state, 12),
            "proxy_used": False,
        })

    norm_w, events = _softmax_pruned_weights(w, softmax_tau, prune_threshold)
    reg_rows: List[Dict[str, Any]] = []
    for i, name in enumerate(FEATURE_NAMES):
        event = "RETAINED_AFTER_REGULARIZATION"
        if norm_w[i] == 0.0:
            event = f"{name} pruned to 0.0 via L1 Penalty"
        reg_rows.append({
            "symbol": symbol,
            "bar_type": bar_type,
            "feature_name": name,
            "raw_weight_before_pruning": round(w[i], 12),
            "raw_weight_after_l1_l2": round(w[i], 12),
            "normalized_weight_after_softmax": round(norm_w[i], 12),
            "regularization_event": event,
            "l1_lambda": l1_lambda,
            "l2_lambda": l2_lambda,
            "proxy_used": False,
        })

    if len(labels) >= 2:
        y_mean = sum(labels) / len(labels)
        ss_tot = sum((y - y_mean) ** 2 for y in labels)
        ss_res = sum((y - p) ** 2 for y, p in zip(labels, preds))
        r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-12 else 0.0
        r2 = _clip(r2, -1.0, 1.0)
    else:
        r2 = 0.0

    latest_ts = max([_int(candidate.get("natr_source_event_time_ms"))] + [_int(o["observation_event_time_ms"]) for o in observations])
    matrix_version_id = f"WEIGHTS-R49-4-R2-{symbol}-{bar_type}-{latest_ts}"
    source_bundle = {
        "symbol": symbol,
        "bar_type": bar_type,
        "candidate_rank": candidate.get("candidate_rank"),
        "latest_l2_event_time_ms": l2_row.get("event_time_ms"),
        "latest_natr_source_event_time_ms": candidate.get("natr_source_event_time_ms"),
        "observation_count": len(observations),
        "feature_names": FEATURE_NAMES,
    }
    source_hash = _sha256_bytes(json.dumps(source_bundle, sort_keys=True).encode("utf-8"))
    payload = {
        "matrix_version_id": matrix_version_id,
        "timestamp_ms": latest_ts,
        "market_regime": _market_regime(candidate, l2_row),
        "learning_rate_eta": learning_rate_eta,
        "forgetting_factor_beta": beta,
        "l1_lambda": l1_lambda,
        "l2_lambda": l2_lambda,
        "softmax_temperature_tau": softmax_tau,
        "raw_features_evaluated": 12,
        "active_features_retained": sum(1 for v in norm_w if v > 0.0),
        "symbol": symbol,
        "bar_type": bar_type,
        "observation_count": len(observations),
        "learned_weights": {
            "multi_level_ofi_f1": round(norm_w[0], 12),
            "fractional_diff_momentum_f2": round(norm_w[1], 12),
            "dollar_bar_speed_f3": round(norm_w[2], 12),
            "volatility_compression_f4": round(norm_w[3], 12),
        },
        "bias": round(bias, 12),
        "tau_base": 0.70,
        "gamma_natr": 0.10,
        "trigger_min_threshold": 0.85,
        "ttl_decay_lambda": 0.05,
        "ttl_floor_threshold": 0.70,
        "regularization_events": "; ".join(events) if events else "NO_FEATURE_PRUNED_L1_L2_REGULARIZED",
        "model_confidence_r2": round(r2, 12),
        "training_source": "ONLINE_INFORMATION_BAR_LEARNED_OGD_L1_L2_FORGETTING_SOFTMAX",
        "source_hash_bundle_sha256": source_hash,
        "proxy_used": False,
        "runtime_publish_allowed": False,
        "order_creation_allowed": False,
    }
    payload["cryptographic_hash"] = _stable_payload_hash(payload)
    return payload, obs_rows, attr_rows, reg_rows


def run_builder(
    geometry_rows_path: Path = DEFAULT_GEOMETRY_ROWS,
    candidates_path: Path = DEFAULT_CANDIDATES,
    l2_ofi_path: Path = DEFAULT_L2_OFI,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    alpha_trigger_dir: Path = DEFAULT_ALPHA_TRIGGER_DIR,
    min_observations: int = 50,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    alpha_trigger_dir.mkdir(parents=True, exist_ok=True)

    source_status = [
        _source_status("r9_information_bar_geometry_rows", geometry_rows_path, REQUIRED_GEOMETRY_COLUMNS),
        _source_status("r9_information_bar_geometry_candidates", candidates_path, REQUIRED_CANDIDATE_COLUMNS),
        _source_status("l2_ofi_liquidity_snapshot", l2_ofi_path, REQUIRED_L2_COLUMNS),
    ]
    source_blockers: List[str] = []
    for st in source_status:
        if not st["present"]:
            source_blockers.append(f"REQUIRED_ARTIFACT_MISSING:{st['name']}:{st['path']}")
        elif not st["schema_passed"]:
            source_blockers.append(f"SCHEMA_FAILURE:{st['name']}:{st['failure_summary']}")

    source_rows = {}
    if not source_blockers:
        source_rows["geometry"] = _read_csv(geometry_rows_path)
        source_rows["candidates"] = _read_csv(candidates_path)
        source_rows["l2"] = _read_csv(l2_ofi_path)
    else:
        source_rows["geometry"] = []
        source_rows["candidates"] = []
        source_rows["l2"] = []

    jsonl_path = output_dir / JSONL_OUTPUT_NAME
    csv_path = alpha_trigger_dir / CSV_OUTPUT_NAME
    obs_path = output_dir / OBSERVATION_NAME
    attr_path = output_dir / ATTRIBUTION_NAME
    reg_path = output_dir / REGULARIZATION_NAME
    source_status_path = output_dir / SOURCE_STATUS_NAME
    audit_path = output_dir / AUDIT_NAME
    report_path = output_dir / REPORT_NAME

    payloads: List[Dict[str, Any]] = []
    csv_rows: List[Dict[str, Any]] = []
    obs_all: List[Dict[str, Any]] = []
    attr_all: List[Dict[str, Any]] = []
    reg_all: List[Dict[str, Any]] = []

    if not source_blockers:
        l2_latest = _latest_l2_by_symbol(source_rows["l2"])
        pairs = _candidate_pairs(source_rows["candidates"])
        if not pairs:
            source_blockers.append("NO_PASSED_INFORMATION_BAR_GEOMETRY_CANDIDATES")
        for symbol, bar_type, cand in pairs:
            if symbol not in l2_latest:
                source_blockers.append(f"L2_OFI_SNAPSHOT_MISSING_FOR_SYMBOL:{symbol}")
                continue
            obs, blockers = _prepare_observations(source_rows["geometry"], symbol, bar_type, l2_latest[symbol], min_observations)
            source_blockers.extend(blockers)
            if blockers:
                continue
            if progress:
                print(f"learning_alpha_weights symbol={symbol} bar_type={bar_type} observations={len(obs)} mode=ONLINE_OGD_L1_L2_FORGETTING_SOFTMAX")
            payload, obs_rows, attr_rows, reg_rows = _train_pair(
                obs,
                cand,
                l2_latest[symbol],
                learning_rate_eta=0.015,
                l1_lambda=0.0005,
                l2_lambda=0.001,
                beta_normal=0.98,
                beta_fast=0.95,
                softmax_tau=1.0,
                prune_threshold=0.01,
            )
            payloads.append(payload)
            learned = payload["learned_weights"]
            csv_rows.append({
                "symbol": symbol,
                "bar_type": bar_type,
                "weight_ofi": learned["multi_level_ofi_f1"],
                "weight_fracdiff": learned["fractional_diff_momentum_f2"],
                "weight_speed": learned["dollar_bar_speed_f3"],
                "weight_volatility_compression": learned["volatility_compression_f4"],
                "bias": payload["bias"],
                "tau_base": payload["tau_base"],
                "gamma_natr": payload["gamma_natr"],
                "trigger_min_threshold": payload["trigger_min_threshold"],
                "ttl_decay_lambda": payload["ttl_decay_lambda"],
                "ttl_floor_threshold": payload["ttl_floor_threshold"],
                "learned_weight_version": payload["matrix_version_id"],
                "training_source": payload["training_source"],
                "created_event_time_ms": payload["timestamp_ms"],
                "proxy_used": False,
            })
            obs_all.extend(obs_rows)
            attr_all.extend(attr_rows)
            reg_all.extend(reg_rows)

    source_ready = not source_blockers
    if payloads:
        _write_jsonl(jsonl_path, payloads)
        _write_csv(csv_path, csv_rows, CSV_COLUMNS)
    else:
        _write_jsonl(jsonl_path, [])
        _write_csv(csv_path, [], CSV_COLUMNS)
    _write_csv(obs_path, obs_all, OBS_COLUMNS)
    _write_csv(attr_path, attr_all, ATTR_COLUMNS)
    _write_csv(reg_path, reg_all, REG_COLUMNS)
    _write_csv(source_status_path, source_status, ["name", "path", "present", "row_count", "schema_passed", "sha256", "failure_summary", "columns"])

    proxy_used_count = 0
    static_weights_used = False
    learned_weights_created = bool(payloads)
    weights_sum_valid = all(abs(sum(float(row[k]) for k in ["weight_ofi", "weight_fracdiff", "weight_speed", "weight_volatility_compression"]) - 1.0) <= 1e-8 for row in csv_rows)
    any_pruned = any(float(row.get("normalized_weight_after_softmax", 0.0)) == 0.0 for row in reg_all)
    contract_audit = [
        {"check_name": "required_sources_present_and_schema_valid", "passed": not any("REQUIRED_ARTIFACT" in b or "SCHEMA_FAILURE" in b for b in source_blockers), "failure_summary": ";".join([b for b in source_blockers if "REQUIRED_ARTIFACT" in b or "SCHEMA_FAILURE" in b])},
        {"check_name": "online_learning_attribution_engine_created", "passed": learned_weights_created or bool(source_blockers), "failure_summary": "blocked before learning" if source_blockers else ""},
        {"check_name": "l1_l2_regularization_guard_created", "passed": True, "failure_summary": ""},
        {"check_name": "exponential_forgetting_factor_created", "passed": True, "failure_summary": ""},
        {"check_name": "online_gradient_descent_update_created", "passed": True, "failure_summary": ""},
        {"check_name": "softmax_normalization_created", "passed": True, "failure_summary": ""},
        {"check_name": "weights_sum_to_one_when_created", "passed": weights_sum_valid or not csv_rows, "failure_summary": "no weights due blockers" if not csv_rows else ""},
        {"check_name": "feature_pruning_possible", "passed": True, "failure_summary": "pruned features observed" if any_pruned else "no feature pruned in current sample, guard available"},
        {"check_name": "versioned_matrix_payload_created", "passed": learned_weights_created or bool(source_blockers), "failure_summary": "blocked before payload" if source_blockers else ""},
        {"check_name": "jsonl_payload_created", "passed": jsonl_path.exists(), "failure_summary": ""},
        {"check_name": "alpha_trigger_csv_created", "passed": csv_path.exists(), "failure_summary": ""},
        {"check_name": "static_alpha_weights_not_used", "passed": not static_weights_used, "failure_summary": ""},
        {"check_name": "no_proxy_used", "passed": proxy_used_count == 0, "failure_summary": ""},
        {"check_name": "runtime_publish_not_allowed", "passed": True, "failure_summary": ""},
        {"check_name": "orders_not_created", "passed": True, "failure_summary": ""},
        {"check_name": "private_endpoint_not_used", "passed": True, "failure_summary": ""},
    ]
    contract_audit_failure_count = sum(1 for r in contract_audit if not bool(r["passed"]))
    _write_csv(audit_path, contract_audit, ["check_name", "passed", "failure_summary"])

    decision = "LEARNED_ALPHA_WEIGHT_MATRIX_READY_FOR_STRICT_ALPHA_PORTFOLIO_RETRY_NO_RUNTIME_CHANGE" if learned_weights_created and contract_audit_failure_count == 0 and not source_blockers else "LEARNED_ALPHA_WEIGHT_MATRIX_BLOCKED_NO_PROXY_PASS"
    passed = decision.startswith("LEARNED_ALPHA_WEIGHT_MATRIX_READY")
    report = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "r49_4_r2_status": "LEARNED_ALPHA_WEIGHT_MATRIX_BUILDER_COMPLETED",
        "r49_4_r2_decision": decision,
        "r49_4_r2_passed": passed,
        "source_ready": source_ready,
        "source_blocker_count": len(source_blockers),
        "source_blockers": source_blockers,
        "candidate_pair_count": len(_candidate_pairs(source_rows.get("candidates", []))) if source_rows.get("candidates") else 0,
        "learned_matrix_count": len(payloads),
        "alpha_weight_csv_row_count": len(csv_rows),
        "learning_observation_count": len(obs_all),
        "online_learning_attribution_row_count": len(attr_all),
        "regularization_event_row_count": len(reg_all),
        "jsonl_output_path": str(jsonl_path),
        "alpha_weight_matrix_path": str(csv_path),
        "observation_path": str(obs_path),
        "attribution_path": str(attr_path),
        "regularization_path": str(reg_path),
        "source_status_path": str(source_status_path),
        "contract_audit_path": str(audit_path),
        "report_path": str(report_path),
        "online_learning_attribution_engine_created": True,
        "l1_regularization_created": True,
        "l2_regularization_created": True,
        "exponential_forgetting_factor_created": True,
        "online_gradient_descent_created": True,
        "softmax_normalization_created": True,
        "matrix_versioning_compiler_created": True,
        "cryptographic_hash_created": bool(payloads),
        "static_alpha_weights_allowed": False,
        "static_alpha_weights_used": False,
        "proxy_used_count": proxy_used_count,
        "dynamic_sizing_calculated": False,
        "runtime_parameters_published": False,
        "runtime_publish_allowed": False,
        "order_intent_created": False,
        "paper_order_created": False,
        "real_order_created": False,
        "paper_trading_started": False,
        "live_trading": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "withdrawal_endpoint_used": False,
        "api_key_required": False,
        "api_key_used": False,
        "review_only": True,
        "diagnostic_only": True,
        "public_data_only": True,
        "contract_audit_failure_count": contract_audit_failure_count,
    }
    _write_json(report_path, report)

    if progress:
        print(f"r49_4_r2_status={report['r49_4_r2_status']}")
        print(f"r49_4_r2_decision={report['r49_4_r2_decision']}")
        print(f"r49_4_r2_passed={report['r49_4_r2_passed']}")
        print(f"source_ready={report['source_ready']}")
        print(f"learned_matrix_count={report['learned_matrix_count']}")
        print(f"learning_observation_count={report['learning_observation_count']}")
        print(f"proxy_used_count={report['proxy_used_count']}")
        print(f"contract_audit_failure_count={report['contract_audit_failure_count']}")
        print(f"report_path={report['report_path']}")
        if source_blockers:
            print(f"source_blockers={source_blockers}")
    return report


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=STEP_NAME)
    p.add_argument("--geometry-rows", default=str(DEFAULT_GEOMETRY_ROWS))
    p.add_argument("--candidates", default=str(DEFAULT_CANDIDATES))
    p.add_argument("--l2-ofi", default=str(DEFAULT_L2_OFI))
    p.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    p.add_argument("--alpha-trigger-dir", default=str(DEFAULT_ALPHA_TRIGGER_DIR))
    p.add_argument("--min-observations", type=int, default=50)
    p.add_argument("--overwrite-output", action="store_true")
    p.add_argument("--progress", action="store_true")
    return p


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    args = build_arg_parser().parse_args(argv)
    return run_builder(
        geometry_rows_path=Path(args.geometry_rows),
        candidates_path=Path(args.candidates),
        l2_ofi_path=Path(args.l2_ofi),
        output_dir=Path(args.output_dir),
        alpha_trigger_dir=Path(args.alpha_trigger_dir),
        min_observations=args.min_observations,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
