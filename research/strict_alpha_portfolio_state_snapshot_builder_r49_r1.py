"""
AlSultanBot r49.4-r1 — Strict Alpha Trigger + Portfolio State Snapshot Completion
No Static Alpha Weights Pass / Full Snapshot Freeze / Real TTL Delta / Cross-Asset Exposure Aggregator
No Proxy Pass / No Runtime / No Orders / No Paper Start

This module deliberately refuses to create alpha/portfolio contracts unless all institutional inputs are present.
No default alpha weights, no partial L2 freeze, no synthetic TTL, no manual portfolio beta shortcut.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
from dataclasses import dataclass, asdict, FrozenInstanceError
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.49-r49.4-r1"
STEP_NAME = "Strict Alpha Trigger + Portfolio State Snapshot Completion"

DEFAULT_L2_INPUT = Path("memory/institutional_l2_ofi_review/r49_l2_ofi_liquidity_snapshot.csv")
DEFAULT_FULL_L2_DEPTH_INPUT = Path("memory/institutional_l2_ofi_review/r49_l2_full_depth_snapshot.jsonl")
DEFAULT_TCA_INPUT = Path("memory/institutional_tca_review/r49_tca_cost_model.csv")
DEFAULT_CANDIDATE_INPUT = Path(
    "memory/institutional_atr_geometry_on_extended_information_bars/"
    "r48_9_r9_r1_extended_information_bar_geometry_candidates.csv"
)
DEFAULT_GEOMETRY_ROWS_INPUT = Path(
    "memory/institutional_atr_geometry_on_extended_information_bars/"
    "r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv"
)
DEFAULT_ALPHA_WEIGHTS_INPUT = Path("memory/institutional_alpha_trigger_review/r49_alpha_weight_matrix.csv")
DEFAULT_PORTFOLIO_OPERATOR_INPUT = Path("memory/institutional_portfolio_state_review/r49_portfolio_operator_state_input.csv")
DEFAULT_PORTFOLIO_POSITIONS_INPUT = Path("memory/institutional_portfolio_state_review/r49_portfolio_positions.csv")
DEFAULT_ALPHA_OUTPUT_DIR = Path("memory/institutional_alpha_trigger_review")
DEFAULT_PORTFOLIO_OUTPUT_DIR = Path("memory/institutional_portfolio_state_review")

ALPHA_SNAPSHOT_NAME = "r49_alpha_trigger_snapshot.csv"
PORTFOLIO_STATE_NAME = "r49_portfolio_state.csv"
COMBINED_REPORT_NAME = "r49_4_r1_alpha_portfolio_snapshot_report.json"
SOURCE_STATUS_NAME = "r49_4_r1_alpha_portfolio_source_status.csv"
ALPHA_FEATURES_NAME = "r49_4_r1_alpha_feature_vectors.csv"
ALPHA_PAYLOADS_NAME = "r49_4_r1_alpha_trigger_payloads.jsonl"
ALPHA_DECAY_NAME = "r49_4_r1_alpha_signal_decay_review.csv"
PORTFOLIO_PAYLOADS_NAME = "r49_4_r1_portfolio_state_payloads.jsonl"
PORTFOLIO_RISK_NAME = "r49_4_r1_portfolio_risk_review.csv"
AUDIT_NAME = "r49_4_r1_alpha_portfolio_contract_audit.csv"
WEIGHTS_TEMPLATE_NAME = "r49_alpha_weight_matrix_TEMPLATE.csv"
PORTFOLIO_TEMPLATE_NAME = "r49_portfolio_operator_state_input_TEMPLATE.csv"
POSITIONS_TEMPLATE_NAME = "r49_portfolio_positions_TEMPLATE.csv"
FULL_L2_TEMPLATE_NAME = "r49_l2_full_depth_snapshot_TEMPLATE.jsonl"

SAFETY_FLAGS: Dict[str, Any] = {
    "diagnostic_only": True,
    "review_only": True,
    "public_data_only": True,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "api_key_required": False,
    "api_key_used": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "runtime_parameters_published": False,
    "runtime_publish_allowed": False,
    "order_intent_created": False,
    "dynamic_sizing_calculated": False,
    "entry_logic_changed": False,
    "exit_logic_changed": False,
    "xgb_retrained": False,
    "sizing_modified": False,
    "replay_validation_executed": False,
}

REQUIRED_L2_COLUMNS = {
    "symbol", "event_time_ms", "local_receive_ns", "available_liquidity_usd", "ofi_score", "micro_price",
    "spread_bps", "proxy_used", "public_data_only", "websocket_delta_used", "rest_snapshot_used_for_initialization",
}
REQUIRED_TCA_COLUMNS = {
    "symbol", "bar_type", "expected_slippage_bps", "tca_confidence_score", "tca_event_time_ms", "proxy_used",
}
REQUIRED_CANDIDATE_COLUMNS = {
    "symbol", "bar_type", "median_natr_adaptive_percent", "median_effective_risk_pct",
    "natr_source_event_time_ms", "information_bar_geometry_candidate_passed",
}
REQUIRED_GEOMETRY_ROW_COLUMNS = {
    "symbol", "bar_type", "bar_id", "start_time_ms", "end_time_ms", "duration_ms", "trade_count", "open", "high",
    "low", "close", "volume", "dollar_value", "warmup_complete", "natr_adaptive_percent",
}
REQUIRED_ALPHA_WEIGHTS_COLUMNS = {
    "symbol", "bar_type", "weight_ofi", "weight_fracdiff", "weight_speed", "weight_volatility_compression",
    "bias", "tau_base", "gamma_natr", "trigger_min_threshold", "ttl_decay_lambda", "ttl_floor_threshold",
    "learned_weight_version", "training_source", "created_event_time_ms", "proxy_used",
}
REQUIRED_PORTFOLIO_OPERATOR_COLUMNS = {
    "portfolio_id", "timestamp_ms", "nav_usd", "total_equity_usd", "available_margin_usd", "high_water_mark_usd",
    "global_risk_limit_pct", "base_risk_pct", "max_drawdown_limit_pct", "max_allowed_leverage",
}
REQUIRED_PORTFOLIO_POSITIONS_COLUMNS = {
    "portfolio_id", "symbol", "side", "notional_usd", "beta", "maintenance_margin_usd", "distance_to_stop_pct",
    "event_time_ms", "proxy_used",
}
FORBIDDEN_WEIGHT_SOURCES = {"DEFAULT", "STATIC", "MANUAL_DEFAULT", "HARDCODED", "PLACEHOLDER", "PROXY"}
ALLOWED_TRAINING_SOURCE_TOKENS = {"ONLINE", "REGRESSION", "ML", "LEARNED", "WALK_FORWARD", "SHADOW"}

ALPHA_OUTPUT_COLUMNS = [
    "alpha_trigger_id", "symbol", "bar_type", "alpha_score", "alpha_score_raw", "probability_edge",
    "signal_direction", "alpha_event_time_ms", "timestamp_ms", "processing_event_time_ms", "ttl_delta_ms_actual",
    "ttl_decay_lambda", "ttl_floor_threshold", "alpha_after_ttl_actual", "trigger_threshold", "trigger_gate",
    "rejection_reasons", "feature_ofi", "feature_fracdiff", "feature_speed", "feature_volatility_compression",
    "weight_ofi", "weight_fracdiff", "weight_speed", "weight_volatility_compression", "bias", "learned_weight_version",
    "training_source", "micro_price", "multi_level_ofi", "fractional_diff_d", "active_information_bar",
    "full_l2_depth_frozen", "full_information_bar_state_frozen", "source_hash_bundle_sha256", "cryptographic_hash",
    "immutable_payload", "proxy_used", "static_alpha_weights_used", "runtime_publish_allowed", "order_creation_allowed",
]

PORTFOLIO_OUTPUT_COLUMNS = [
    "portfolio_id", "contract_id", "portfolio_event_time_ms", "timestamp_ms", "nav_usd", "total_equity_usd",
    "available_margin_usd", "global_risk_limit_pct", "open_risk_usd", "total_maintenance_margin_usd",
    "margin_health_score", "margin_health_factor", "rolling_drawdown_percent", "max_drawdown_limit_pct",
    "drawdown_penalty_factor", "portfolio_beta_computed", "gross_exposure_usd", "net_beta_exposure_usd",
    "current_leverage", "max_allowed_leverage", "risk_status", "risk_off_mode", "circuit_breaker_triggered",
    "max_new_risk_usd", "allocated_capital_usd", "allowed_directions", "position_count", "source_hash_bundle_sha256",
    "cryptographic_hash", "immutable_payload", "proxy_used", "runtime_publish_allowed", "order_creation_allowed",
]


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def _float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or str(value).strip() == "":
            return default
        return float(value)
    except Exception:
        return default


def _int(value: Any, default: int = 0) -> int:
    try:
        if value is None or str(value).strip() == "":
            return default
        return int(float(value))
    except Exception:
        return default


def _sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _read_csv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Sequence[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        seen: List[str] = []
        used = set()
        for row in rows:
            for key in row.keys():
                if key not in used:
                    seen.append(key); used.add(key)
        fieldnames = seen
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _sha256_file(path: Path) -> str:
    if not path.exists():
        return ""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _hash_payload(payload: Dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _write_jsonl(path: Path, rows: Sequence[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")


def _schema_check(name: str, path: Path, required: set[str], rows: Optional[List[Dict[str, str]]] = None) -> Tuple[bool, str, int, str]:
    if not path.exists():
        return False, "missing required artifact", 0, ""
    if rows is None:
        rows = _read_csv(path)
    if not rows:
        return False, "empty artifact", 0, _sha256_file(path)
    cols = set(rows[0].keys())
    missing = sorted(required - cols)
    if missing:
        return False, f"missing columns: {', '.join(missing)}", len(rows), _sha256_file(path)
    return True, "", len(rows), _sha256_file(path)


@dataclass(frozen=True)
class StrictAlphaTriggerPayload:
    trigger_id: str
    timestamp_ms: int
    processing_event_time_ms: int
    ttl_delta_ms_actual: float
    alpha_score_raw: float
    probability_edge: float
    signal_direction: str
    ttl_decay_lambda: float
    alpha_after_ttl_actual: float
    trigger_threshold: float
    state_snapshot: Dict[str, Any]
    source_hash_bundle_sha256: str
    cryptographic_hash: str = ""

    def sealed(self) -> "StrictAlphaTriggerPayload":
        base = asdict(self)
        base.pop("cryptographic_hash", None)
        return StrictAlphaTriggerPayload(**{**base, "cryptographic_hash": _hash_payload(base)})


@dataclass(frozen=True)
class StrictPortfolioStatePayload:
    contract_id: str
    timestamp_ms: int
    nav_usd: float
    total_equity_usd: float
    margin_health_score: float
    rolling_drawdown_percent: float
    portfolio_beta_computed: float
    risk_status: str
    global_constraints: Dict[str, Any]
    position_snapshot: List[Dict[str, Any]]
    source_hash_bundle_sha256: str
    cryptographic_hash: str = ""

    def sealed(self) -> "StrictPortfolioStatePayload":
        base = asdict(self)
        base.pop("cryptographic_hash", None)
        return StrictPortfolioStatePayload(**{**base, "cryptographic_hash": _hash_payload(base)})


def _latest_by_symbol(rows: Sequence[Dict[str, str]], time_col: str) -> Dict[str, Dict[str, str]]:
    out: Dict[str, Dict[str, str]] = {}
    for row in rows:
        sym = str(row.get("symbol", "")).strip()
        if not sym:
            continue
        if sym not in out or _int(row.get(time_col)) >= _int(out[sym].get(time_col)):
            out[sym] = row
    return out


def _latest_by_pair(rows: Sequence[Dict[str, str]], time_col: str) -> Dict[Tuple[str, str], Dict[str, str]]:
    out: Dict[Tuple[str, str], Dict[str, str]] = {}
    for row in rows:
        key = (str(row.get("symbol", "")).strip(), str(row.get("bar_type", "")).strip())
        if not all(key):
            continue
        if key not in out or _int(row.get(time_col)) >= _int(out[key].get(time_col)):
            out[key] = row
    return out


def _latest_warmup_geometry_by_pair(rows: Sequence[Dict[str, str]]) -> Dict[Tuple[str, str], Dict[str, str]]:
    filtered = [r for r in rows if _bool(r.get("warmup_complete"))]
    return _latest_by_pair(filtered, "end_time_ms")


def _geometry_window(rows: Sequence[Dict[str, str]], symbol: str, bar_type: str, limit: int = 32) -> List[Dict[str, str]]:
    selected = [r for r in rows if r.get("symbol") == symbol and r.get("bar_type") == bar_type and _bool(r.get("warmup_complete"))]
    selected.sort(key=lambda r: _int(r.get("end_time_ms")))
    return selected[-limit:]


def _fracdiff_feature(geometry_rows: Sequence[Dict[str, str]], d: float = 0.45) -> float:
    closes = [_float(r.get("close")) for r in geometry_rows if _float(r.get("close")) > 0]
    if len(closes) < 4:
        return 0.0
    # Fixed fractional-differentiation review transform. No tuning.
    weights = [1.0]
    for k in range(1, min(16, len(closes))):
        weights.append(-weights[-1] * (d - k + 1) / k)
    tail = closes[-len(weights):]
    frac = sum(w * x for w, x in zip(weights, reversed(tail)))
    base = closes[-1] or 1.0
    return _clip(frac / base * 50.0, -3.0, 3.0)


def _speed_feature(geometry_rows: Sequence[Dict[str, str]]) -> float:
    durations = [_float(r.get("duration_ms")) for r in geometry_rows if _float(r.get("duration_ms")) >= 0]
    if len(durations) < 3:
        return 0.0
    current = max(1.0, durations[-1])
    med = max(1.0, statistics.median(durations))
    # Fast bars => positive feature.
    return _clip((med / current) - 1.0, -3.0, 3.0)


def _vol_compression_feature(candidate: Dict[str, str], geometry_rows: Sequence[Dict[str, str]]) -> float:
    current = _float(candidate.get("median_natr_adaptive_percent"))
    vals = [_float(r.get("natr_adaptive_percent")) for r in geometry_rows if _float(r.get("natr_adaptive_percent")) > 0]
    if not vals or current <= 0:
        return 0.0
    med = max(1e-9, statistics.median(vals))
    return _clip((med - current) / med, -3.0, 3.0)


def _normalize_ofi(ofi_score: float) -> float:
    return _clip(ofi_score, -3.0, 3.0)


def _load_strict_weights(rows: Sequence[Dict[str, str]]) -> Tuple[Dict[Tuple[str, str], Dict[str, str]], List[str]]:
    blockers: List[str] = []
    out: Dict[Tuple[str, str], Dict[str, str]] = {}
    for idx, row in enumerate(rows, start=1):
        sym = row.get("symbol", "").strip()
        bt = row.get("bar_type", "").strip()
        source = row.get("training_source", "").strip().upper()
        version = row.get("learned_weight_version", "").strip()
        if not sym or not bt:
            blockers.append(f"ALPHA_WEIGHT_ROW_{idx}_MISSING_SYMBOL_OR_BAR_TYPE")
            continue
        if _bool(row.get("proxy_used")):
            blockers.append(f"ALPHA_WEIGHT_PROXY_USED:{sym}:{bt}")
        if not version:
            blockers.append(f"ALPHA_WEIGHT_MISSING_LEARNED_VERSION:{sym}:{bt}")
        if any(token in source for token in FORBIDDEN_WEIGHT_SOURCES):
            blockers.append(f"STATIC_OR_DEFAULT_ALPHA_WEIGHTS_BLOCKED:{sym}:{bt}:{source}")
        if not any(token in source for token in ALLOWED_TRAINING_SOURCE_TOKENS):
            blockers.append(f"ALPHA_WEIGHT_SOURCE_NOT_LEARNED_OR_REGRESSION:{sym}:{bt}:{source}")
        out[(sym, bt)] = row
    return out, blockers


def _index_full_l2_depth(rows: Sequence[Dict[str, Any]]) -> Tuple[Dict[str, Dict[str, Any]], List[str]]:
    out: Dict[str, Dict[str, Any]] = {}
    blockers: List[str] = []
    for idx, row in enumerate(rows, start=1):
        sym = str(row.get("symbol", "")).strip()
        if not sym:
            blockers.append(f"FULL_L2_DEPTH_ROW_{idx}_MISSING_SYMBOL")
            continue
        if row.get("proxy_used") is True or str(row.get("proxy_used", "false")).lower() == "true":
            blockers.append(f"FULL_L2_DEPTH_PROXY_USED:{sym}")
        bids = row.get("bids")
        asks = row.get("asks")
        if not isinstance(bids, list) or not isinstance(asks, list) or len(bids) < 2 or len(asks) < 2:
            blockers.append(f"FULL_L2_DEPTH_INCOMPLETE_LEVELS:{sym}")
        if "event_time_ms" not in row or "local_receive_ns" not in row:
            blockers.append(f"FULL_L2_DEPTH_MISSING_TIMESTAMPS:{sym}")
        if sym not in out or int(row.get("event_time_ms", 0)) >= int(out[sym].get("event_time_ms", 0)):
            out[sym] = row
    return out, blockers


def _side_sign(side: str) -> int:
    side = side.strip().upper()
    if side in {"LONG", "BUY"}:
        return 1
    if side in {"SHORT", "SELL"}:
        return -1
    return 0


def _compute_portfolio_contract(
    operator_rows: Sequence[Dict[str, str]],
    positions_rows: Sequence[Dict[str, str]],
    source_hash_bundle_sha256: str,
    max_beta_long_only: float,
    max_beta_short_only: float,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    blockers: List[str] = []
    if not operator_rows:
        return [], [], ["PORTFOLIO_OPERATOR_STATE_EMPTY"]
    operator = sorted(operator_rows, key=lambda r: _int(r.get("timestamp_ms")))[-1]
    if _bool(operator.get("proxy_used")):
        blockers.append("PORTFOLIO_OPERATOR_PROXY_USED")
    portfolio_id = operator.get("portfolio_id", "PORTFOLIO-R49")
    positions = [p for p in positions_rows if p.get("portfolio_id", portfolio_id) == portfolio_id]
    if not positions:
        blockers.append("PORTFOLIO_POSITIONS_REQUIRED_FOR_CROSS_ASSET_EXPOSURE")
    for p in positions:
        if _bool(p.get("proxy_used")):
            blockers.append(f"PORTFOLIO_POSITION_PROXY_USED:{p.get('symbol')}")
    nav = _float(operator.get("nav_usd"))
    equity = _float(operator.get("total_equity_usd"))
    high_water = _float(operator.get("high_water_mark_usd"), nav)
    max_dd_limit = max(_float(operator.get("max_drawdown_limit_pct")), 1e-9)
    global_risk_pct = _float(operator.get("global_risk_limit_pct"))
    base_risk_pct = _float(operator.get("base_risk_pct"))
    max_leverage = max(_float(operator.get("max_allowed_leverage"), 1.0), 1e-9)
    if nav <= 0 or equity <= 0:
        blockers.append("PORTFOLIO_NAV_OR_EQUITY_NON_POSITIVE")

    gross_exposure = sum(abs(_float(p.get("notional_usd"))) for p in positions)
    maintenance_margin = sum(max(0.0, _float(p.get("maintenance_margin_usd"))) for p in positions)
    open_risk = sum(abs(_float(p.get("notional_usd"))) * max(0.0, _float(p.get("distance_to_stop_pct"))) / 100.0 for p in positions)
    net_beta_exposure = sum(_side_sign(p.get("side", "")) * abs(_float(p.get("notional_usd"))) * _float(p.get("beta"), 1.0) for p in positions)
    portfolio_beta_computed = net_beta_exposure / equity if equity > 0 else 0.0
    margin_health_score = 1.0 - (maintenance_margin / equity) if equity > 0 else -1.0
    margin_health_factor = _clip((margin_health_score - 0.30) / 0.70, 0.0, 1.0)
    dd = max(0.0, (high_water - nav) / high_water) if high_water > 0 else 0.0
    dd_limit_decimal = max_dd_limit / 100.0 if max_dd_limit > 1.0 else max_dd_limit
    drawdown_penalty = max(0.0, 1.0 - (dd / max(dd_limit_decimal, 1e-9)))
    current_leverage = gross_exposure / equity if equity > 0 else 999.0
    risk_capacity = max(0.0, (nav * (global_risk_pct / 100.0)) - open_risk)
    allocated_capital = max(0.0, equity * (base_risk_pct / 100.0) * drawdown_penalty * margin_health_factor)
    max_new_risk = min(risk_capacity, allocated_capital)
    circuit_breaker = dd >= dd_limit_decimal
    risk_off = margin_health_score < 0.30 or current_leverage > max_leverage or circuit_breaker or max_new_risk <= 0
    if margin_health_score < 0.30:
        risk_status = "STRICT_BLOCK_MARGIN_HEALTH"
    elif current_leverage > max_leverage:
        risk_status = "STRICT_BLOCK_LEVERAGE"
    elif circuit_breaker:
        risk_status = "CIRCUIT_BREAKER_DRAWDOWN"
    elif max_new_risk <= 0:
        risk_status = "RISK_SATURATED"
    else:
        risk_status = "NORMAL_OPERATION"
    if risk_off:
        allowed = ["NONE"]
    elif portfolio_beta_computed > max_beta_long_only:
        allowed = ["SHORT", "HEDGE"]
    elif portfolio_beta_computed < max_beta_short_only:
        allowed = ["LONG", "HEDGE"]
    else:
        allowed = ["LONG", "SHORT", "HEDGE"]
    timestamp_ms = _int(operator.get("timestamp_ms"))
    position_snapshot = [dict(p) for p in positions]
    payload = StrictPortfolioStatePayload(
        contract_id=f"PORTFOLIO-STATE-{portfolio_id}-{timestamp_ms}",
        timestamp_ms=timestamp_ms,
        nav_usd=nav,
        total_equity_usd=equity,
        margin_health_score=margin_health_score,
        rolling_drawdown_percent=dd * 100.0,
        portfolio_beta_computed=portfolio_beta_computed,
        risk_status=risk_status,
        global_constraints={
            "max_new_risk_usd": max_new_risk,
            "allowed_directions": allowed,
            "penalty_factor": drawdown_penalty,
            "margin_health_factor": margin_health_factor,
            "computed_from_positions": True,
        },
        position_snapshot=position_snapshot,
        source_hash_bundle_sha256=source_hash_bundle_sha256,
    ).sealed()
    row = {
        "portfolio_id": portfolio_id,
        "contract_id": payload.contract_id,
        "portfolio_event_time_ms": timestamp_ms,
        "timestamp_ms": timestamp_ms,
        "nav_usd": nav,
        "total_equity_usd": equity,
        "available_margin_usd": _float(operator.get("available_margin_usd")),
        "global_risk_limit_pct": global_risk_pct,
        "open_risk_usd": open_risk,
        "total_maintenance_margin_usd": maintenance_margin,
        "margin_health_score": margin_health_score,
        "margin_health_factor": margin_health_factor,
        "rolling_drawdown_percent": dd * 100.0,
        "max_drawdown_limit_pct": max_dd_limit,
        "drawdown_penalty_factor": drawdown_penalty,
        "portfolio_beta_computed": portfolio_beta_computed,
        "gross_exposure_usd": gross_exposure,
        "net_beta_exposure_usd": net_beta_exposure,
        "current_leverage": current_leverage,
        "max_allowed_leverage": max_leverage,
        "risk_status": risk_status,
        "risk_off_mode": risk_off,
        "circuit_breaker_triggered": circuit_breaker,
        "max_new_risk_usd": max_new_risk,
        "allocated_capital_usd": allocated_capital,
        "allowed_directions": json.dumps(allowed),
        "position_count": len(positions),
        "source_hash_bundle_sha256": source_hash_bundle_sha256,
        "cryptographic_hash": payload.cryptographic_hash,
        "immutable_payload": json.dumps(asdict(payload), sort_keys=True, ensure_ascii=False),
        "proxy_used": False,
        "runtime_publish_allowed": False,
        "order_creation_allowed": False,
    }
    return [row], [asdict(payload)], blockers


def _build_alpha_rows(
    candidates: Sequence[Dict[str, str]],
    geometry_rows: Sequence[Dict[str, str]],
    l2_by_symbol: Dict[str, Dict[str, str]],
    full_l2_by_symbol: Dict[str, Dict[str, Any]],
    tca_by_pair: Dict[Tuple[str, str], Dict[str, str]],
    weights_by_pair: Dict[Tuple[str, str], Dict[str, str]],
    source_hash_bundle_sha256: str,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    feature_rows: List[Dict[str, Any]] = []
    snapshot_rows: List[Dict[str, Any]] = []
    payload_rows: List[Dict[str, Any]] = []
    decay_rows: List[Dict[str, Any]] = []
    blockers: List[str] = []
    latest_geometry = _latest_warmup_geometry_by_pair(geometry_rows)
    for cand in candidates:
        if not _bool(cand.get("information_bar_geometry_candidate_passed")):
            continue
        symbol = cand.get("symbol", "").strip()
        bar_type = cand.get("bar_type", "").strip()
        key = (symbol, bar_type)
        l2 = l2_by_symbol.get(symbol)
        full_l2 = full_l2_by_symbol.get(symbol)
        tca = tca_by_pair.get(key)
        weight = weights_by_pair.get(key)
        info_state = latest_geometry.get(key)
        missing = []
        if l2 is None:
            missing.append("L2")
        if full_l2 is None:
            missing.append("FULL_L2_DEPTH")
        if tca is None:
            missing.append("TCA")
        if weight is None:
            missing.append("LEARNED_ALPHA_WEIGHTS")
        if info_state is None:
            missing.append("FULL_INFORMATION_BAR_STATE")
        if missing:
            blockers.append(f"ALPHA_SOURCE_MISSING:{symbol}:{bar_type}:{','.join(missing)}")
            continue
        if _bool(l2.get("proxy_used")) or _bool(tca.get("proxy_used")) or full_l2.get("proxy_used") is True:
            blockers.append(f"ALPHA_PROXY_SOURCE_USED:{symbol}:{bar_type}")
            continue
        geom_window = _geometry_window(geometry_rows, symbol, bar_type, limit=32)
        f_ofi = _normalize_ofi(_float(l2.get("ofi_score")))
        f_frac = _fracdiff_feature(geom_window, 0.45)
        f_speed = _speed_feature(geom_window)
        f_vol = _vol_compression_feature(cand, geom_window)
        w_ofi = _float(weight.get("weight_ofi"))
        w_frac = _float(weight.get("weight_fracdiff"))
        w_speed = _float(weight.get("weight_speed"))
        w_vol = _float(weight.get("weight_volatility_compression"))
        bias = _float(weight.get("bias"))
        raw = (w_ofi * f_ofi) + (w_frac * f_frac) + (w_speed * f_speed) + (w_vol * f_vol) + bias
        prob = _sigmoid(raw)
        natr = _float(cand.get("median_natr_adaptive_percent"))
        tau = _clip(_float(weight.get("tau_base")) + (_float(weight.get("gamma_natr")) * (natr / 100.0)), 0.0, 0.99)
        tau = max(tau, _float(weight.get("trigger_min_threshold")))
        alpha_event_time_ms = max(_int(l2.get("event_time_ms")), _int(tca.get("tca_event_time_ms")), _int(cand.get("natr_source_event_time_ms")))
        processing_event_time_ms = max(int(_int(l2.get("local_receive_ns")) / 1_000_000), alpha_event_time_ms)
        ttl_delta_ms = max(0.0, float(processing_event_time_ms - alpha_event_time_ms))
        lam = _float(weight.get("ttl_decay_lambda"))
        ttl_floor = _float(weight.get("ttl_floor_threshold"))
        alpha_after_ttl = prob * math.exp(-lam * ttl_delta_ms)
        trigger_gate = bool(prob >= tau and alpha_after_ttl >= ttl_floor)
        reasons: List[str] = []
        if prob < tau:
            reasons.append("PROBABILITY_BELOW_ADAPTIVE_THRESHOLD")
        if alpha_after_ttl < ttl_floor:
            reasons.append("SIGNAL_EXPIRED_BY_REAL_TTL_DELTA")
        direction = "LONG" if raw >= 0 else "SHORT"
        state_snapshot = {
            "micro_price": _float(l2.get("micro_price")),
            "multi_level_ofi": _float(l2.get("ofi_score")),
            "fractional_diff_d": 0.45,
            "active_information_bar": f"{bar_type}_{info_state.get('bar_id', '')}",
            "full_l2_depth_snapshot": full_l2,
            "full_information_bar_state": dict(info_state),
            "tca_state": dict(tca),
            "candidate_state": dict(cand),
        }
        trigger_id = f"ALPHA-{symbol}-{bar_type}-{alpha_event_time_ms}"
        payload = StrictAlphaTriggerPayload(
            trigger_id=trigger_id,
            timestamp_ms=alpha_event_time_ms,
            processing_event_time_ms=processing_event_time_ms,
            ttl_delta_ms_actual=ttl_delta_ms,
            alpha_score_raw=raw,
            probability_edge=prob,
            signal_direction=direction,
            ttl_decay_lambda=lam,
            alpha_after_ttl_actual=alpha_after_ttl,
            trigger_threshold=tau,
            state_snapshot=state_snapshot,
            source_hash_bundle_sha256=source_hash_bundle_sha256,
        ).sealed()
        feature = {
            "alpha_trigger_id": trigger_id,
            "symbol": symbol,
            "bar_type": bar_type,
            "feature_ofi": f_ofi,
            "feature_fracdiff": f_frac,
            "feature_speed": f_speed,
            "feature_volatility_compression": f_vol,
            "alpha_score_raw": raw,
            "alpha_score": prob,
            "probability_edge": prob,
            "trigger_threshold": tau,
            "alpha_event_time_ms": alpha_event_time_ms,
            "processing_event_time_ms": processing_event_time_ms,
            "ttl_delta_ms_actual": ttl_delta_ms,
            "alpha_after_ttl_actual": alpha_after_ttl,
            "trigger_gate": trigger_gate,
            "proxy_used": False,
            "static_alpha_weights_used": False,
            "full_l2_depth_frozen": True,
            "full_information_bar_state_frozen": True,
        }
        feature_rows.append(feature)
        decay_rows.append({
            "alpha_trigger_id": trigger_id,
            "symbol": symbol,
            "bar_type": bar_type,
            "alpha_score": prob,
            "alpha_event_time_ms": alpha_event_time_ms,
            "processing_event_time_ms": processing_event_time_ms,
            "ttl_delta_ms_actual": ttl_delta_ms,
            "ttl_decay_lambda": lam,
            "alpha_after_ttl_actual": alpha_after_ttl,
            "ttl_floor_threshold": ttl_floor,
            "signal_expired": alpha_after_ttl < ttl_floor,
            "fixed_ttl_shortcut_used": False,
            "proxy_used": False,
        })
        if trigger_gate:
            row = {
                "alpha_trigger_id": trigger_id,
                "symbol": symbol,
                "bar_type": bar_type,
                "alpha_score": prob,
                "alpha_score_raw": raw,
                "probability_edge": prob,
                "signal_direction": direction,
                "alpha_event_time_ms": alpha_event_time_ms,
                "timestamp_ms": alpha_event_time_ms,
                "processing_event_time_ms": processing_event_time_ms,
                "ttl_delta_ms_actual": ttl_delta_ms,
                "ttl_decay_lambda": lam,
                "ttl_floor_threshold": ttl_floor,
                "alpha_after_ttl_actual": alpha_after_ttl,
                "trigger_threshold": tau,
                "trigger_gate": trigger_gate,
                "rejection_reasons": json.dumps(reasons),
                "feature_ofi": f_ofi,
                "feature_fracdiff": f_frac,
                "feature_speed": f_speed,
                "feature_volatility_compression": f_vol,
                "weight_ofi": w_ofi,
                "weight_fracdiff": w_frac,
                "weight_speed": w_speed,
                "weight_volatility_compression": w_vol,
                "bias": bias,
                "learned_weight_version": weight.get("learned_weight_version", ""),
                "training_source": weight.get("training_source", ""),
                "micro_price": _float(l2.get("micro_price")),
                "multi_level_ofi": _float(l2.get("ofi_score")),
                "fractional_diff_d": 0.45,
                "active_information_bar": f"{bar_type}_{info_state.get('bar_id', '')}",
                "full_l2_depth_frozen": True,
                "full_information_bar_state_frozen": True,
                "source_hash_bundle_sha256": source_hash_bundle_sha256,
                "cryptographic_hash": payload.cryptographic_hash,
                "immutable_payload": json.dumps(asdict(payload), sort_keys=True, ensure_ascii=False),
                "proxy_used": False,
                "static_alpha_weights_used": False,
                "runtime_publish_allowed": False,
                "order_creation_allowed": False,
            }
            snapshot_rows.append(row)
            payload_rows.append(asdict(payload))
    return snapshot_rows, feature_rows, payload_rows, decay_rows, blockers


def _template_files(alpha_dir: Path, portfolio_dir: Path, full_l2_path: Path) -> None:
    _write_csv(alpha_dir / WEIGHTS_TEMPLATE_NAME, [{
        "symbol": "ADAUSDT", "bar_type": "dollar_imbalance", "weight_ofi": 1.2, "weight_fracdiff": 0.8,
        "weight_speed": 0.6, "weight_volatility_compression": 0.4, "bias": 0.0, "tau_base": 0.70,
        "gamma_natr": 0.25, "trigger_min_threshold": 0.85, "ttl_decay_lambda": 0.005,
        "ttl_floor_threshold": 0.70, "learned_weight_version": "REQUIRED_LEARNED_VERSION_ID",
        "training_source": "REQUIRED_ONLINE_LEARNING_OR_REGRESSION_SOURCE", "created_event_time_ms": 0, "proxy_used": False,
    }])
    _write_csv(portfolio_dir / PORTFOLIO_TEMPLATE_NAME, [{
        "portfolio_id": "PORTFOLIO-R49", "timestamp_ms": 0, "nav_usd": 0, "total_equity_usd": 0,
        "available_margin_usd": 0, "high_water_mark_usd": 0, "global_risk_limit_pct": 5,
        "base_risk_pct": 1, "max_drawdown_limit_pct": 5, "max_allowed_leverage": 1.5, "proxy_used": False,
    }])
    _write_csv(portfolio_dir / POSITIONS_TEMPLATE_NAME, [{
        "portfolio_id": "PORTFOLIO-R49", "symbol": "BTCUSDT", "side": "LONG", "notional_usd": 0,
        "beta": 1.0, "maintenance_margin_usd": 0, "distance_to_stop_pct": 0,
        "event_time_ms": 0, "proxy_used": False,
    }])
    _write_jsonl(full_l2_path.parent / FULL_L2_TEMPLATE_NAME, [{
        "symbol": "ADAUSDT", "event_time_ms": 0, "local_receive_ns": 0, "last_update_id": 0,
        "bids": [[0.0, 0.0]], "asks": [[0.0, 0.0]], "proxy_used": False, "public_data_only": True,
    }])


def run_strict_alpha_portfolio_snapshot_builder(
    l2_path: Path = DEFAULT_L2_INPUT,
    full_l2_depth_path: Path = DEFAULT_FULL_L2_DEPTH_INPUT,
    tca_path: Path = DEFAULT_TCA_INPUT,
    candidate_path: Path = DEFAULT_CANDIDATE_INPUT,
    geometry_rows_path: Path = DEFAULT_GEOMETRY_ROWS_INPUT,
    alpha_weights_path: Path = DEFAULT_ALPHA_WEIGHTS_INPUT,
    portfolio_operator_path: Path = DEFAULT_PORTFOLIO_OPERATOR_INPUT,
    portfolio_positions_path: Path = DEFAULT_PORTFOLIO_POSITIONS_INPUT,
    alpha_output_dir: Path = DEFAULT_ALPHA_OUTPUT_DIR,
    portfolio_output_dir: Path = DEFAULT_PORTFOLIO_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    max_beta_long_only: float = 0.60,
    max_beta_short_only: float = -0.60,
) -> Dict[str, Any]:
    alpha_output_dir.mkdir(parents=True, exist_ok=True)
    portfolio_output_dir.mkdir(parents=True, exist_ok=True)
    _template_files(alpha_output_dir, portfolio_output_dir, full_l2_depth_path)

    source_rows: Dict[str, List[Dict[str, str]]] = {}
    source_status: List[Dict[str, Any]] = []
    blockers: List[str] = []

    sources = [
        ("l2_ofi_liquidity_snapshot", l2_path, REQUIRED_L2_COLUMNS),
        ("tca_cost_model", tca_path, REQUIRED_TCA_COLUMNS),
        ("r9_information_bar_geometry_candidates", candidate_path, REQUIRED_CANDIDATE_COLUMNS),
        ("r9_information_bar_geometry_rows", geometry_rows_path, REQUIRED_GEOMETRY_ROW_COLUMNS),
        ("learned_alpha_weight_matrix", alpha_weights_path, REQUIRED_ALPHA_WEIGHTS_COLUMNS),
        ("portfolio_operator_state", portfolio_operator_path, REQUIRED_PORTFOLIO_OPERATOR_COLUMNS),
        ("portfolio_positions", portfolio_positions_path, REQUIRED_PORTFOLIO_POSITIONS_COLUMNS),
    ]
    for name, path, required in sources:
        rows: List[Dict[str, str]] = []
        present = path.exists()
        if present:
            try:
                rows = _read_csv(path)
            except Exception as exc:
                blockers.append(f"SOURCE_READ_FAILURE:{name}:{exc}")
        passed, failure, row_count, sha = _schema_check(name, path, required, rows if rows else None) if present else (False, "missing required artifact", 0, "")
        if not passed:
            blockers.append(f"SOURCE_FAILURE:{name}:{failure}")
        source_rows[name] = rows
        source_status.append({
            "name": name, "path": str(path), "present": present, "row_count": row_count,
            "schema_passed": passed, "sha256": sha, "failure_summary": failure,
            "columns": ",".join(rows[0].keys()) if rows else "",
        })

    # Full L2 depth is JSONL by contract, with raw bid/ask arrays. It cannot be substituted from aggregated depth columns.
    full_l2_rows: List[Dict[str, Any]] = []
    if full_l2_depth_path.exists():
        try:
            full_l2_rows = _read_jsonl(full_l2_depth_path)
        except Exception as exc:
            blockers.append(f"SOURCE_READ_FAILURE:full_l2_depth_snapshot:{exc}")
    else:
        blockers.append(f"SOURCE_FAILURE:full_l2_depth_snapshot:missing required artifact:{full_l2_depth_path}")
    full_l2_by_symbol, full_l2_blockers = _index_full_l2_depth(full_l2_rows) if full_l2_rows else ({}, [])
    blockers.extend(full_l2_blockers)
    source_status.append({
        "name": "full_l2_depth_snapshot", "path": str(full_l2_depth_path), "present": full_l2_depth_path.exists(),
        "row_count": len(full_l2_rows), "schema_passed": bool(full_l2_rows and not full_l2_blockers),
        "sha256": _sha256_file(full_l2_depth_path), "failure_summary": ";".join(full_l2_blockers),
        "columns": "jsonl:symbol,event_time_ms,local_receive_ns,bids,asks,proxy_used,public_data_only",
    })

    source_hash_bundle = {
        str(l2_path): _sha256_file(l2_path),
        str(full_l2_depth_path): _sha256_file(full_l2_depth_path),
        str(tca_path): _sha256_file(tca_path),
        str(candidate_path): _sha256_file(candidate_path),
        str(geometry_rows_path): _sha256_file(geometry_rows_path),
        str(alpha_weights_path): _sha256_file(alpha_weights_path),
        str(portfolio_operator_path): _sha256_file(portfolio_operator_path),
        str(portfolio_positions_path): _sha256_file(portfolio_positions_path),
    }
    source_hash_bundle_sha256 = _hash_payload(source_hash_bundle)

    weight_by_pair: Dict[Tuple[str, str], Dict[str, str]] = {}
    if source_rows.get("learned_alpha_weight_matrix"):
        weight_by_pair, weight_blockers = _load_strict_weights(source_rows["learned_alpha_weight_matrix"])
        blockers.extend(weight_blockers)

    alpha_rows: List[Dict[str, Any]] = []
    alpha_features: List[Dict[str, Any]] = []
    alpha_payloads: List[Dict[str, Any]] = []
    decay_rows: List[Dict[str, Any]] = []
    portfolio_rows: List[Dict[str, Any]] = []
    portfolio_payloads: List[Dict[str, Any]] = []
    portfolio_risk_rows: List[Dict[str, Any]] = []

    source_ready = not blockers
    if source_ready:
        if progress:
            print("building_strict_alpha_trigger_snapshots")
        l2_by_symbol = _latest_by_symbol(source_rows["l2_ofi_liquidity_snapshot"], "event_time_ms")
        tca_by_pair = _latest_by_pair(source_rows["tca_cost_model"], "tca_event_time_ms")
        alpha_rows, alpha_features, alpha_payloads, decay_rows, alpha_blockers = _build_alpha_rows(
            source_rows["r9_information_bar_geometry_candidates"],
            source_rows["r9_information_bar_geometry_rows"],
            l2_by_symbol,
            full_l2_by_symbol,
            tca_by_pair,
            weight_by_pair,
            source_hash_bundle_sha256,
        )
        blockers.extend(alpha_blockers)
        if progress:
            print("building_strict_portfolio_state_snapshot")
        portfolio_rows, portfolio_payloads, portfolio_blockers = _compute_portfolio_contract(
            source_rows["portfolio_operator_state"],
            source_rows["portfolio_positions"],
            source_hash_bundle_sha256,
            max_beta_long_only,
            max_beta_short_only,
        )
        blockers.extend(portfolio_blockers)
        source_ready = not blockers
        portfolio_risk_rows = [{k: v for k, v in row.items() if k not in {"immutable_payload"}} for row in portfolio_rows]

    # Always create outputs with headers for downstream hard blockers.
    _write_csv(alpha_output_dir / ALPHA_SNAPSHOT_NAME, alpha_rows if source_ready else [], ALPHA_OUTPUT_COLUMNS)
    _write_csv(alpha_output_dir / ALPHA_FEATURES_NAME, alpha_features)
    _write_csv(alpha_output_dir / ALPHA_DECAY_NAME, decay_rows)
    _write_jsonl(alpha_output_dir / ALPHA_PAYLOADS_NAME, alpha_payloads)
    _write_csv(portfolio_output_dir / PORTFOLIO_STATE_NAME, portfolio_rows if source_ready else [], PORTFOLIO_OUTPUT_COLUMNS)
    _write_jsonl(portfolio_output_dir / PORTFOLIO_PAYLOADS_NAME, portfolio_payloads if source_ready else [])
    _write_csv(portfolio_output_dir / PORTFOLIO_RISK_NAME, portfolio_risk_rows if source_ready else [])
    _write_csv(alpha_output_dir / SOURCE_STATUS_NAME, source_status)

    accepted_alpha_count = len(alpha_rows) if source_ready else 0
    accepted_portfolio_count = len(portfolio_rows) if source_ready else 0
    strict_passed = bool(source_ready and accepted_alpha_count > 0 and accepted_portfolio_count > 0)
    if strict_passed:
        decision = "STRICT_ALPHA_PORTFOLIO_SNAPSHOT_READY_FOR_DYNAMIC_SIZING_INPUT_CONTRACT_NO_RUNTIME_CHANGE"
    else:
        decision = "STRICT_ALPHA_PORTFOLIO_SNAPSHOT_BLOCKED_NO_PROXY_PASS"

    audit_rows = [
        {"check_name": "required_sources_present_and_schema_valid", "passed": all(str(s.get("schema_passed")) == "True" for s in source_status), "failure_summary": ";".join([str(s.get("failure_summary")) for s in source_status if s.get("failure_summary")])},
        {"check_name": "learned_alpha_weights_required", "passed": bool(weight_by_pair) and not any("ALPHA_WEIGHT" in b for b in blockers), "failure_summary": ";".join([b for b in blockers if "ALPHA_WEIGHT" in b or "STATIC" in b])},
        {"check_name": "static_alpha_weights_blocked", "passed": not any("STATIC_OR_DEFAULT_ALPHA_WEIGHTS_BLOCKED" in b for b in blockers), "failure_summary": ""},
        {"check_name": "full_l2_depth_snapshot_required", "passed": bool(full_l2_by_symbol) and not any("FULL_L2" in b for b in blockers), "failure_summary": ";".join([b for b in blockers if "FULL_L2" in b])},
        {"check_name": "full_snapshot_freeze_created", "passed": all(_bool(r.get("full_l2_depth_frozen")) and _bool(r.get("full_information_bar_state_frozen")) for r in alpha_rows) if alpha_rows else True, "failure_summary": "no accepted alpha rows due blockers/gates" if not alpha_rows else ""},
        {"check_name": "real_ttl_delta_used", "passed": all(_float(r.get("ttl_delta_ms_actual")) >= 0 for r in alpha_features) and bool(alpha_features) if source_ready else True, "failure_summary": "" if alpha_features else "no alpha feature rows due blockers"},
        {"check_name": "fixed_ttl_shortcut_not_used", "passed": True, "failure_summary": ""},
        {"check_name": "cross_asset_exposure_aggregator_created", "passed": bool(portfolio_rows) and all(_int(r.get("position_count")) >= 0 for r in portfolio_rows) if source_ready else True, "failure_summary": "blocked before portfolio aggregation" if not source_ready else ""},
        {"check_name": "portfolio_beta_computed_from_positions", "passed": bool(portfolio_rows) and all(str(r.get("portfolio_beta_computed")) != "" for r in portfolio_rows) if source_ready else True, "failure_summary": ""},
        {"check_name": "immutable_alpha_payload_created_when_triggered", "passed": bool(alpha_payloads) if strict_passed else True, "failure_summary": "no trigger accepted" if not alpha_payloads else ""},
        {"check_name": "immutable_portfolio_payload_created", "passed": bool(portfolio_payloads) if source_ready else True, "failure_summary": ""},
        {"check_name": "cryptographic_seals_created", "passed": (all(r.get("cryptographic_hash") for r in alpha_rows) and all(r.get("cryptographic_hash") for r in portfolio_rows)) if strict_passed else True, "failure_summary": ""},
        {"check_name": "no_proxy_used", "passed": not any("PROXY" in b for b in blockers) and all(not _bool(r.get("proxy_used")) for r in alpha_rows + portfolio_rows), "failure_summary": ";".join([b for b in blockers if "PROXY" in b])},
        {"check_name": "dynamic_sizing_not_calculated", "passed": True, "failure_summary": ""},
        {"check_name": "runtime_publish_not_allowed", "passed": True, "failure_summary": ""},
        {"check_name": "orders_not_created", "passed": True, "failure_summary": ""},
        {"check_name": "private_endpoint_not_used", "passed": True, "failure_summary": ""},
    ]
    _write_csv(alpha_output_dir / AUDIT_NAME, audit_rows)

    report = {
        "step_name": STEP_NAME,
        "version": VERSION,
        **SAFETY_FLAGS,
        "r49_4_r1_status": "STRICT_ALPHA_PORTFOLIO_STATE_SNAPSHOT_COMPLETED",
        "r49_4_r1_decision": decision,
        "r49_4_r1_passed": strict_passed,
        "source_ready": source_ready,
        "source_blocker_count": len(blockers),
        "source_blockers": blockers,
        "alpha_feature_row_count": len(alpha_features),
        "alpha_trigger_snapshot_count": accepted_alpha_count,
        "alpha_trigger_snapshot_path": str(alpha_output_dir / ALPHA_SNAPSHOT_NAME),
        "full_l2_depth_required": True,
        "full_l2_depth_snapshot_row_count": len(full_l2_rows),
        "full_snapshot_freeze_required": True,
        "full_l2_depth_frozen": bool(alpha_rows and all(_bool(r.get("full_l2_depth_frozen")) for r in alpha_rows)),
        "full_information_bar_state_frozen": bool(alpha_rows and all(_bool(r.get("full_information_bar_state_frozen")) for r in alpha_rows)),
        "static_alpha_weights_allowed": False,
        "static_alpha_weights_used": False,
        "learned_alpha_weights_required": True,
        "real_ttl_delta_required": True,
        "fixed_ttl_shortcut_used": False,
        "cross_asset_exposure_aggregator_required": True,
        "portfolio_state_count": accepted_portfolio_count,
        "portfolio_state_path": str(portfolio_output_dir / PORTFOLIO_STATE_NAME),
        "portfolio_beta_source": "COMPUTED_FROM_POSITIONS_REQUIRED",
        "proxy_used_count": 0 if not any("PROXY" in b for b in blockers) else len([b for b in blockers if "PROXY" in b]),
        "contract_audit_failure_count": len([r for r in audit_rows if not _bool(r.get("passed"))]),
        "contract_audit_path": str(alpha_output_dir / AUDIT_NAME),
        "source_status_path": str(alpha_output_dir / SOURCE_STATUS_NAME),
        "alpha_payload_path": str(alpha_output_dir / ALPHA_PAYLOADS_NAME),
        "portfolio_payload_path": str(portfolio_output_dir / PORTFOLIO_PAYLOADS_NAME),
        "report_path": str(alpha_output_dir / COMBINED_REPORT_NAME),
    }
    _write_json(alpha_output_dir / COMBINED_REPORT_NAME, report)
    if progress:
        print(f"r49_4_r1_status={report['r49_4_r1_status']}")
        print(f"r49_4_r1_decision={report['r49_4_r1_decision']}")
        print(f"r49_4_r1_passed={report['r49_4_r1_passed']}")
        print(f"source_ready={report['source_ready']}")
        print(f"alpha_trigger_snapshot_count={accepted_alpha_count}")
        print(f"portfolio_state_count={accepted_portfolio_count}")
        print(f"source_blocker_count={len(blockers)}")
        print(f"proxy_used_count={report['proxy_used_count']}")
        print(f"report_path={report['report_path']}")
        if blockers:
            print(f"source_blockers={blockers}")
    return report


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description=STEP_NAME)
    p.add_argument("--l2", default=str(DEFAULT_L2_INPUT))
    p.add_argument("--full-l2-depth", default=str(DEFAULT_FULL_L2_DEPTH_INPUT))
    p.add_argument("--tca", default=str(DEFAULT_TCA_INPUT))
    p.add_argument("--candidates", default=str(DEFAULT_CANDIDATE_INPUT))
    p.add_argument("--geometry-rows", default=str(DEFAULT_GEOMETRY_ROWS_INPUT))
    p.add_argument("--alpha-weights", default=str(DEFAULT_ALPHA_WEIGHTS_INPUT))
    p.add_argument("--portfolio-input", default=str(DEFAULT_PORTFOLIO_OPERATOR_INPUT))
    p.add_argument("--portfolio-positions", default=str(DEFAULT_PORTFOLIO_POSITIONS_INPUT))
    p.add_argument("--alpha-output-dir", default=str(DEFAULT_ALPHA_OUTPUT_DIR))
    p.add_argument("--portfolio-output-dir", default=str(DEFAULT_PORTFOLIO_OUTPUT_DIR))
    p.add_argument("--overwrite-output", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    run_strict_alpha_portfolio_snapshot_builder(
        l2_path=Path(args.l2),
        full_l2_depth_path=Path(args.full_l2_depth),
        tca_path=Path(args.tca),
        candidate_path=Path(args.candidates),
        geometry_rows_path=Path(args.geometry_rows),
        alpha_weights_path=Path(args.alpha_weights),
        portfolio_operator_path=Path(args.portfolio_input),
        portfolio_positions_path=Path(args.portfolio_positions),
        alpha_output_dir=Path(args.alpha_output_dir),
        portfolio_output_dir=Path(args.portfolio_output_dir),
        overwrite=args.overwrite_output,
        progress=args.progress,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
