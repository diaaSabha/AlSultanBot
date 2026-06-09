
"""
AlSultanBot r55.7 - r55.4 Signal Controlled Public Paper Observation Runner / No Real Orders.

Purpose:
    Run the operator-approved r55.4 rare-edge signal in controlled public paper observation mode.
    The runner fetches Bybit public market/derivatives snapshots, evaluates the approved signal only,
    and appends local virtual observation rows to a ledger. It never creates broker orders, never uses
    credentials, never touches private/signed/account/order endpoints, and never publishes runtime parameters.

Approved signal from r55.6:
    VOLATILE_TRANSITION + FUNDING_EXTREME -> SHORT

Inputs:
    - memory/bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6/
      r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation_report.json
    - memory/bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6/r55_6_signal_policy.json
    - memory/bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6/
      r55_6_controlled_paper_observation_contract.json

Outputs:
    - r55_7_controlled_public_paper_observation_runner_report.json
    - r55_7_public_signal_snapshot.csv
    - r55_7_signal_decisions.csv
    - r55_7_controlled_paper_observation_ledger.csv
    - r55_7_fetch_manifest.csv

Boundaries:
    - Public Bybit endpoints only.
    - No API key, no private endpoint, no signed request, no account endpoint, no order endpoint.
    - Virtual paper observation only; no paper broker endpoint, no real order, no live trading.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import time
import urllib.parse
import urllib.request

VERSION = "0.45.7.55-r55.7"
STEP_NAME = "r55.4 Signal Controlled Public Paper Observation Runner / No Real Orders"
BYBIT_BASE_URL = "https://api.bybit.com"
KLINE_ENDPOINT = "/v5/market/kline"
OPEN_INTEREST_ENDPOINT = "/v5/market/open-interest"
ACCOUNT_RATIO_ENDPOINT = "/v5/market/account-ratio"
FUNDING_ENDPOINT = "/v5/market/funding/history"
REQUEST_SLEEP_SECONDS = 0.05

DEFAULT_SOURCE_R55_6_DIR = Path("memory/bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6")
DEFAULT_OUTPUT_DIR = Path("memory/bybit_derivatives_controlled_public_paper_observation_runner_r55_7")
R55_6_REPORT = "r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation_report.json"
R55_6_POLICY = "r55_6_signal_policy.json"
R55_6_CONTRACT = "r55_6_controlled_paper_observation_contract.json"

DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "TRXUSDT", "LINKUSDT"]
APPROVED_SIGNAL_FAMILY = "VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT"
APPROVED_DIRECTION = "SHORT"
DEFAULT_KLINE_LIMIT = 220
DEFAULT_DERIVATIVE_LIMIT = 200
DEFAULT_OBSERVATION_HORIZON_HOURS = 24
FIRST_REVIEW_SIGNAL_COUNT = 50
TARGET_OBSERVATION_SIGNAL_COUNT = 500

# Live proxy thresholds are intentionally fixed in code for observation; they are not runtime-published parameters.
FUNDING_ZSCORE_EXTREME_GATE = 1.0
FUNDING_RATE_POSITIVE_EXTREME_GATE = 0.0005
VOLATILITY_TRANSITION_SPIKE_MULTIPLIER = 1.20
VOLATILITY_TRANSITION_RET_MULTIPLIER = 1.10

HttpGetter = Callable[[str, Dict[str, Any]], Dict[str, Any]]

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "uses_r55_4_signal_only": True,
    "rare_edge_observation_mode": True,
    "signal_rule_modified": False,
    "new_signal_search_started": False,
    "candidate_selection_on_live_data": False,
    "parameter_tuning_on_live_data": False,
    "runtime_parameters_published": False,
    "api_key_required": False,
    "api_key_used": False,
    "api_key_loaded": False,
    "api_key_persisted": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "paper_broker_endpoint_used": False,
    "paper_order_created": False,
    "paper_order_submitted": False,
    "real_order_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading": False,
    "real_credentials_loaded": False,
    "sizing_modified": False,
    "xgb_retrained": False,
}


@dataclass(frozen=True)
class FetchRecord:
    symbol: str
    source: str
    endpoint: str
    response_rows: int
    status: str
    error: str


@dataclass(frozen=True)
class SignalSnapshot:
    symbol: str
    snapshot_time_ms: int
    snapshot_time_utc: str
    close: float
    atr_pct_14: float
    abs_return_1h: float
    avg_abs_return_20: float
    volatility_20: float
    volatility_60: float
    regime_proxy: str
    bybit_oi: float
    bybit_oi_change_pct_1h: float
    bybit_long_short_account_ratio: float
    bybit_funding_rate_8h: float
    bybit_funding_zscore_30: float
    bybit_funding_extreme_positive_flag: bool
    bybit_all_derivatives_available: bool


@dataclass(frozen=True)
class SignalDecision:
    observation_id: str
    symbol: str
    signal_time_ms: int
    signal_time_utc: str
    approved_signal_family: str
    direction: str
    regime_proxy: str
    funding_state: str
    entry_reference_price: float
    signal_qualified: bool
    rejection_reasons: str
    duplicate_observation: bool


@dataclass(frozen=True)
class ObservationLedgerRow:
    observation_id: str
    created_at_utc: str
    signal_time_ms: int
    signal_time_utc: str
    symbol: str
    direction: str
    signal_family: str
    observation_status: str
    entry_reference_price: float
    entry_source: str
    observation_horizon_hours: int
    virtual_paper_capital_usd: float
    max_paper_positions: int
    regime_proxy: str
    funding_rate_8h: float
    funding_zscore_30: float
    long_short_account_ratio: float
    oi_change_pct_1h: float
    paper_order_created: bool
    real_order_created: bool
    notes: str


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _round(value: float, digits: int = 8) -> float:
    try:
        return round(float(value), digits)
    except Exception:
        return 0.0


def _utc_now_ms() -> int:
    return int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000)


def _iso_from_ms(ms: int) -> str:
    try:
        return dt.datetime.fromtimestamp(ms / 1000, tz=dt.timezone.utc).isoformat()
    except Exception:
        return ""


def _json_http_get(url: str, params: Dict[str, Any]) -> Dict[str, Any]:
    query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    full_url = f"{url}?{query}" if query else url
    req = urllib.request.Request(
        full_url,
        headers={"User-Agent": "AlSultanBot-r55.7-public-paper-observation/1.0", "Accept": "application/json"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = resp.read().decode("utf-8")
    return json.loads(payload)


def _call_bybit_public(endpoint: str, params: Dict[str, Any], *, http_getter: Optional[HttpGetter] = None) -> Tuple[List[Any], str]:
    getter = http_getter or _json_http_get
    data = getter(BYBIT_BASE_URL + endpoint, params)
    if _safe_int(data.get("retCode"), -1) != 0:
        return [], f"retCode={data.get('retCode')} retMsg={data.get('retMsg')}"
    result = data.get("result") or {}
    rows = result.get("list") or []
    if not isinstance(rows, list):
        return [], "result.list_not_array"
    return rows, ""


def _read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _write_csv(path: Path, rows: Sequence[Dict[str, Any]], fields: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(fields))
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def _read_csv_dicts(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _append_csv(path: Path, rows: Sequence[Dict[str, Any]], fields: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists() and path.stat().st_size > 0
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(fields))
        if not exists:
            writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def _mean(vals: Sequence[float]) -> float:
    vals = [v for v in vals if math.isfinite(v)]
    return sum(vals) / len(vals) if vals else 0.0


def _std(vals: Sequence[float]) -> float:
    vals = [v for v in vals if math.isfinite(v)]
    if len(vals) < 2:
        return 0.0
    m = _mean(vals)
    return math.sqrt(sum((v - m) ** 2 for v in vals) / (len(vals) - 1))


def _latest_by_timestamp(rows: Iterable[Dict[str, Any]], key: str = "timestamp_ms") -> Dict[str, Any]:
    rows = list(rows)
    if not rows:
        return {}
    return max(rows, key=lambda r: _safe_int(r.get(key)))


def _dedupe_sort(rows: Iterable[Dict[str, Any]], key: str = "timestamp_ms") -> List[Dict[str, Any]]:
    by_ts: Dict[int, Dict[str, Any]] = {}
    for row in rows:
        ts = _safe_int(row.get(key), -1)
        if ts >= 0:
            by_ts[ts] = row
    return [by_ts[k] for k in sorted(by_ts)]


def fetch_klines(symbol: str, *, limit: int = DEFAULT_KLINE_LIMIT, http_getter: Optional[HttpGetter] = None) -> Tuple[List[Dict[str, Any]], FetchRecord]:
    params = {"category": "linear", "symbol": symbol, "interval": "60", "limit": limit}
    try:
        rows, err = _call_bybit_public(KLINE_ENDPOINT, params, http_getter=http_getter)
        status = "OK" if not err else "ERROR"
    except Exception as exc:  # pragma: no cover
        rows, err, status = [], str(exc), "ERROR"
    out: List[Dict[str, Any]] = []
    for row in rows:
        # Bybit kline rows are arrays: [startTime, open, high, low, close, volume, turnover]
        if isinstance(row, (list, tuple)) and len(row) >= 5:
            out.append({
                "symbol": symbol,
                "timestamp_ms": _safe_int(row[0]),
                "open": _safe_float(row[1]),
                "high": _safe_float(row[2]),
                "low": _safe_float(row[3]),
                "close": _safe_float(row[4]),
                "volume": _safe_float(row[5]) if len(row) > 5 else 0.0,
                "turnover": _safe_float(row[6]) if len(row) > 6 else 0.0,
            })
        elif isinstance(row, dict):
            out.append({
                "symbol": symbol,
                "timestamp_ms": _safe_int(row.get("startTime") or row.get("timestamp")),
                "open": _safe_float(row.get("open")),
                "high": _safe_float(row.get("high")),
                "low": _safe_float(row.get("low")),
                "close": _safe_float(row.get("close")),
                "volume": _safe_float(row.get("volume")),
                "turnover": _safe_float(row.get("turnover")),
            })
    return _dedupe_sort(out), FetchRecord(symbol, "kline_1h", KLINE_ENDPOINT, len(rows), status, err)


def fetch_open_interest_recent(symbol: str, *, limit: int = DEFAULT_DERIVATIVE_LIMIT, http_getter: Optional[HttpGetter] = None) -> Tuple[List[Dict[str, Any]], FetchRecord]:
    params = {"category": "linear", "symbol": symbol, "intervalTime": "1h", "limit": limit}
    try:
        rows, err = _call_bybit_public(OPEN_INTEREST_ENDPOINT, params, http_getter=http_getter)
        status = "OK" if not err else "ERROR"
    except Exception as exc:  # pragma: no cover
        rows, err, status = [], str(exc), "ERROR"
    out = [{"symbol": symbol, "timestamp_ms": _safe_int(r.get("timestamp")), "open_interest": _safe_float(r.get("openInterest"))} for r in rows if isinstance(r, dict)]
    return _dedupe_sort(out), FetchRecord(symbol, "open_interest", OPEN_INTEREST_ENDPOINT, len(rows), status, err)


def fetch_account_ratio_recent(symbol: str, *, limit: int = DEFAULT_DERIVATIVE_LIMIT, http_getter: Optional[HttpGetter] = None) -> Tuple[List[Dict[str, Any]], FetchRecord]:
    params = {"category": "linear", "symbol": symbol, "period": "1h", "limit": limit}
    try:
        rows, err = _call_bybit_public(ACCOUNT_RATIO_ENDPOINT, params, http_getter=http_getter)
        status = "OK" if not err else "ERROR"
    except Exception as exc:  # pragma: no cover
        rows, err, status = [], str(exc), "ERROR"
    out: List[Dict[str, Any]] = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        buy = _safe_float(r.get("buyRatio"))
        sell = _safe_float(r.get("sellRatio"))
        out.append({
            "symbol": symbol,
            "timestamp_ms": _safe_int(r.get("timestamp")),
            "long_account_ratio": buy,
            "short_account_ratio": sell,
            "long_short_account_ratio": buy / sell if sell else 0.0,
        })
    return _dedupe_sort(out), FetchRecord(symbol, "account_ratio", ACCOUNT_RATIO_ENDPOINT, len(rows), status, err)


def fetch_funding_recent(symbol: str, *, limit: int = DEFAULT_DERIVATIVE_LIMIT, http_getter: Optional[HttpGetter] = None) -> Tuple[List[Dict[str, Any]], FetchRecord]:
    params = {"category": "linear", "symbol": symbol, "limit": limit}
    try:
        rows, err = _call_bybit_public(FUNDING_ENDPOINT, params, http_getter=http_getter)
        status = "OK" if not err else "ERROR"
    except Exception as exc:  # pragma: no cover
        rows, err, status = [], str(exc), "ERROR"
    out = [{"symbol": symbol, "timestamp_ms": _safe_int(r.get("fundingRateTimestamp")), "funding_rate": _safe_float(r.get("fundingRate"))} for r in rows if isinstance(r, dict)]
    return _dedupe_sort(out), FetchRecord(symbol, "funding_rate", FUNDING_ENDPOINT, len(rows), status, err)


def _compute_atr_pct(klines: Sequence[Dict[str, Any]], period: int = 14) -> float:
    if len(klines) < period + 1:
        return 0.0
    trs: List[float] = []
    subset = list(klines)[-(period + 1):]
    for prev, cur in zip(subset[:-1], subset[1:]):
        high = _safe_float(cur.get("high"))
        low = _safe_float(cur.get("low"))
        prev_close = _safe_float(prev.get("close"))
        tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
        trs.append(tr)
    close = _safe_float(subset[-1].get("close"))
    return _mean(trs) / close if close else 0.0


def _returns(closes: Sequence[float]) -> List[float]:
    out = []
    for a, b in zip(closes[:-1], closes[1:]):
        out.append((b / a - 1.0) if a else 0.0)
    return out


def _regime_proxy_from_klines(klines: Sequence[Dict[str, Any]]) -> Tuple[str, float, float, float, float]:
    if len(klines) < 70:
        return "UNKNOWN", 0.0, 0.0, 0.0, 0.0
    closes = [_safe_float(k.get("close")) for k in klines if _safe_float(k.get("close")) > 0]
    if len(closes) < 70:
        return "UNKNOWN", 0.0, 0.0, 0.0, 0.0
    rets = _returns(closes)
    abs_ret_1h = abs(rets[-1]) if rets else 0.0
    avg_abs_20 = _mean([abs(x) for x in rets[-20:]])
    vol20 = _std(rets[-20:])
    vol60 = _std(rets[-60:])
    price_20_change = (closes[-1] / closes[-21] - 1.0) if len(closes) > 21 and closes[-21] else 0.0
    # VOLATILE_TRANSITION proxy: volatility/absolute-return expansion without persistent one-way trend dominance.
    volatility_spike = (vol20 > 0 and vol60 > 0 and vol20 >= vol60 * VOLATILITY_TRANSITION_SPIKE_MULTIPLIER) or (avg_abs_20 > 0 and abs_ret_1h >= avg_abs_20 * VOLATILITY_TRANSITION_RET_MULTIPLIER)
    trend_not_dominant = abs(price_20_change) <= max(0.025, vol20 * 8.0)
    if volatility_spike and trend_not_dominant:
        return "VOLATILE_TRANSITION", abs_ret_1h, avg_abs_20, vol20, vol60
    if abs(price_20_change) > max(0.04, vol20 * 10.0):
        return "TRENDING", abs_ret_1h, avg_abs_20, vol20, vol60
    return "RANGE_OR_NORMAL", abs_ret_1h, avg_abs_20, vol20, vol60


def _funding_zscore(funding_rows: Sequence[Dict[str, Any]]) -> Tuple[float, float, bool]:
    if not funding_rows:
        return 0.0, 0.0, False
    vals = [_safe_float(r.get("funding_rate")) for r in funding_rows if r.get("funding_rate") not in (None, "")]
    if not vals:
        return 0.0, 0.0, False
    latest = vals[-1]
    hist = vals[-31:-1] if len(vals) >= 31 else vals[:-1]
    m = _mean(hist) if hist else latest
    sd = _std(hist) if len(hist) >= 2 else 0.0
    z = (latest - m) / sd if sd else 0.0
    flag = latest >= FUNDING_RATE_POSITIVE_EXTREME_GATE or z >= FUNDING_ZSCORE_EXTREME_GATE
    return latest, z, flag


def _oi_change_pct(oi_rows: Sequence[Dict[str, Any]]) -> float:
    if len(oi_rows) < 2:
        return 0.0
    prev = _safe_float(oi_rows[-2].get("open_interest"))
    cur = _safe_float(oi_rows[-1].get("open_interest"))
    return (cur / prev - 1.0) if prev else 0.0


def build_snapshot(symbol: str, *, http_getter: Optional[HttpGetter] = None) -> Tuple[Optional[SignalSnapshot], List[FetchRecord]]:
    klines, m1 = fetch_klines(symbol, http_getter=http_getter)
    oi, m2 = fetch_open_interest_recent(symbol, http_getter=http_getter)
    account, m3 = fetch_account_ratio_recent(symbol, http_getter=http_getter)
    funding, m4 = fetch_funding_recent(symbol, http_getter=http_getter)
    manifest = [m1, m2, m3, m4]
    if not klines:
        return None, manifest
    last = klines[-1]
    regime, abs_r1h, avg_abs20, vol20, vol60 = _regime_proxy_from_klines(klines)
    funding_rate, funding_z, funding_flag = _funding_zscore(funding)
    latest_oi = _latest_by_timestamp(oi)
    latest_account = _latest_by_timestamp(account)
    all_deriv = bool(oi and account and funding)
    snap = SignalSnapshot(
        symbol=symbol,
        snapshot_time_ms=_safe_int(last.get("timestamp_ms")),
        snapshot_time_utc=_iso_from_ms(_safe_int(last.get("timestamp_ms"))),
        close=_round(_safe_float(last.get("close"))),
        atr_pct_14=_round(_compute_atr_pct(klines)),
        abs_return_1h=_round(abs_r1h),
        avg_abs_return_20=_round(avg_abs20),
        volatility_20=_round(vol20),
        volatility_60=_round(vol60),
        regime_proxy=regime,
        bybit_oi=_round(_safe_float(latest_oi.get("open_interest"))),
        bybit_oi_change_pct_1h=_round(_oi_change_pct(oi)),
        bybit_long_short_account_ratio=_round(_safe_float(latest_account.get("long_short_account_ratio"))),
        bybit_funding_rate_8h=_round(funding_rate),
        bybit_funding_zscore_30=_round(funding_z),
        bybit_funding_extreme_positive_flag=bool(funding_flag),
        bybit_all_derivatives_available=all_deriv,
    )
    return snap, manifest


def _observation_id(symbol: str, signal_time_ms: int, signal_family: str, direction: str) -> str:
    raw = f"{symbol}|{signal_time_ms}|{signal_family}|{direction}".encode("utf-8")
    return "R55_7_OBS_" + hashlib.sha256(raw).hexdigest()[:24].upper()


def evaluate_signal(snapshot: SignalSnapshot, existing_ids: Sequence[str]) -> SignalDecision:
    reasons: List[str] = []
    funding_state = "FUNDING_POSITIVE_EXTREME" if snapshot.bybit_funding_extreme_positive_flag else "FUNDING_NOT_EXTREME"
    if snapshot.regime_proxy != "VOLATILE_TRANSITION":
        reasons.append("REGIME_PROXY_NOT_VOLATILE_TRANSITION")
    if not snapshot.bybit_funding_extreme_positive_flag:
        reasons.append("FUNDING_NOT_POSITIVE_EXTREME")
    if not snapshot.bybit_all_derivatives_available:
        reasons.append("BYBIT_DERIVATIVES_INCOMPLETE")
    oid = _observation_id(snapshot.symbol, snapshot.snapshot_time_ms, APPROVED_SIGNAL_FAMILY, APPROVED_DIRECTION)
    duplicate = oid in set(existing_ids)
    qualified = not reasons and not duplicate
    return SignalDecision(
        observation_id=oid,
        symbol=snapshot.symbol,
        signal_time_ms=snapshot.snapshot_time_ms,
        signal_time_utc=snapshot.snapshot_time_utc,
        approved_signal_family=APPROVED_SIGNAL_FAMILY,
        direction=APPROVED_DIRECTION,
        regime_proxy=snapshot.regime_proxy,
        funding_state=funding_state,
        entry_reference_price=snapshot.close,
        signal_qualified=qualified,
        rejection_reasons="|".join(reasons),
        duplicate_observation=duplicate,
    )


def _ledger_fields() -> List[str]:
    return list(asdict(ObservationLedgerRow("", "", 0, "", "", "", "", "", 0.0, "", 0, 0.0, 0, "", 0.0, 0.0, 0.0, 0.0, False, False, "")).keys())


def _decision_fields() -> List[str]:
    return list(asdict(SignalDecision("", "", 0, "", "", "", "", "", 0.0, False, "", False)).keys())


def _snapshot_fields() -> List[str]:
    return list(asdict(SignalSnapshot("", 0, "", 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, "", 0.0, 0.0, 0.0, 0.0, 0.0, False, False)).keys())


def _load_sources(source_r55_6_dir: Path) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    report_path = source_r55_6_dir / R55_6_REPORT
    policy_path = source_r55_6_dir / R55_6_POLICY
    contract_path = source_r55_6_dir / R55_6_CONTRACT
    report = _read_json(report_path) if report_path.exists() else {}
    policy = _read_json(policy_path) if policy_path.exists() else {}
    contract = _read_json(contract_path) if contract_path.exists() else {}
    return report, policy, contract


def _existing_observation_ids(ledger_path: Path) -> List[str]:
    return [str(r.get("observation_id", "")) for r in _read_csv_dicts(ledger_path) if r.get("observation_id")]


def run_bybit_derivatives_controlled_public_paper_observation_runner(
    *,
    source_r55_6_dir: Path = DEFAULT_SOURCE_R55_6_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    symbols: Optional[Sequence[str]] = None,
    overwrite_output: bool = False,
    progress: bool = False,
    smoke: bool = False,
    http_getter: Optional[HttpGetter] = None,
) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "r55_7_controlled_public_paper_observation_runner_report.json"
    if report_path.exists() and not overwrite_output:
        return _read_json(report_path)

    r55_6, policy, contract = _load_sources(source_r55_6_dir)
    source_loaded = bool(r55_6)
    operator_signed_off = bool(r55_6.get("operator_signed_off"))
    allowed_by_r55_6 = bool(r55_6.get("controlled_paper_observation_allowed_now")) and bool(r55_6.get("virtual_paper_observation_started"))
    policy_family = str(policy.get("approved_signal_family") or r55_6.get("approved_source_signal_family") or APPROVED_SIGNAL_FAMILY)
    contract_created = bool(r55_6.get("controlled_paper_observation_contract_created")) or bool(contract)
    max_capital = _safe_float(contract.get("max_paper_capital_usd"), _safe_float(r55_6.get("max_paper_capital_usd"), 10000.0))
    max_positions = max(1, _safe_int(contract.get("max_paper_positions"), _safe_int(r55_6.get("max_paper_positions"), 1)))

    blockers: List[str] = []
    warnings: List[str] = []
    if not source_loaded:
        blockers.append("SOURCE_R55_6_REPORT_NOT_LOADED")
    if not operator_signed_off:
        blockers.append("OPERATOR_SIGNOFF_NOT_APPROVED")
    if not allowed_by_r55_6:
        blockers.append("CONTROLLED_PAPER_OBSERVATION_NOT_ALLOWED_BY_R55_6")
    if policy_family != APPROVED_SIGNAL_FAMILY:
        blockers.append("APPROVED_SIGNAL_FAMILY_MISMATCH")
    if not contract_created:
        blockers.append("CONTROLLED_OBSERVATION_CONTRACT_NOT_FOUND")

    symbols = list(symbols or DEFAULT_SYMBOLS)
    if smoke:
        symbols = symbols[:3]

    ledger_path = output_dir / "r55_7_controlled_paper_observation_ledger.csv"
    existing_ids = _existing_observation_ids(ledger_path)
    snapshots: List[SignalSnapshot] = []
    decisions: List[SignalDecision] = []
    new_ledger_rows: List[ObservationLedgerRow] = []
    manifest: List[FetchRecord] = []

    if not blockers:
        for symbol in symbols:
            snap, rows_manifest = build_snapshot(symbol, http_getter=http_getter)
            manifest.extend(rows_manifest)
            if snap is None:
                warnings.append(f"NO_PUBLIC_SNAPSHOT_FOR_{symbol}")
                if progress:
                    print(f"r55_7_progress=snapshot:{symbol}:MISSING")
                continue
            snapshots.append(snap)
            decision = evaluate_signal(snap, existing_ids + [r.observation_id for r in new_ledger_rows])
            decisions.append(decision)
            if progress:
                print(f"r55_7_progress=evaluated:{symbol}:qualified={decision.signal_qualified}:regime={snap.regime_proxy}:funding_z={snap.bybit_funding_zscore_30}")
            if decision.signal_qualified:
                new_ledger_rows.append(ObservationLedgerRow(
                    observation_id=decision.observation_id,
                    created_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                    signal_time_ms=decision.signal_time_ms,
                    signal_time_utc=decision.signal_time_utc,
                    symbol=decision.symbol,
                    direction=decision.direction,
                    signal_family=decision.approved_signal_family,
                    observation_status="OPEN_VIRTUAL_OBSERVATION",
                    entry_reference_price=decision.entry_reference_price,
                    entry_source="BYBIT_PUBLIC_LAST_CLOSED_1H_REFERENCE_PRICE",
                    observation_horizon_hours=DEFAULT_OBSERVATION_HORIZON_HOURS,
                    virtual_paper_capital_usd=max_capital,
                    max_paper_positions=max_positions,
                    regime_proxy=decision.regime_proxy,
                    funding_rate_8h=next((s.bybit_funding_rate_8h for s in snapshots if s.symbol == decision.symbol), 0.0),
                    funding_zscore_30=next((s.bybit_funding_zscore_30 for s in snapshots if s.symbol == decision.symbol), 0.0),
                    long_short_account_ratio=next((s.bybit_long_short_account_ratio for s in snapshots if s.symbol == decision.symbol), 0.0),
                    oi_change_pct_1h=next((s.bybit_oi_change_pct_1h for s in snapshots if s.symbol == decision.symbol), 0.0),
                    paper_order_created=False,
                    real_order_created=False,
                    notes="LOCAL_VIRTUAL_OBSERVATION_ONLY_NO_ORDER_SUBMISSION",
                ))
            if http_getter is None:
                time.sleep(REQUEST_SLEEP_SECONDS)

    _write_csv(output_dir / "r55_7_public_signal_snapshot.csv", [asdict(x) for x in snapshots], _snapshot_fields())
    _write_csv(output_dir / "r55_7_signal_decisions.csv", [asdict(x) for x in decisions], _decision_fields())
    _write_csv(output_dir / "r55_7_fetch_manifest.csv", [asdict(x) for x in manifest], list(asdict(FetchRecord("", "", "", 0, "", "")).keys()))
    if new_ledger_rows:
        _append_csv(ledger_path, [asdict(x) for x in new_ledger_rows], _ledger_fields())
    elif not ledger_path.exists():
        _write_csv(ledger_path, [], _ledger_fields())

    existing_after = _read_csv_dicts(ledger_path)
    total_observations = len(existing_after)
    qualified_signal_count = sum(1 for d in decisions if d.signal_qualified)
    duplicate_count = sum(1 for d in decisions if d.duplicate_observation)
    request_count = len(manifest)
    successful = sum(1 for m in manifest if m.status == "OK")
    failures = request_count - successful
    if failures:
        blockers.append("BYBIT_PUBLIC_FETCH_FAILURES")
    if not snapshots and not blockers:
        blockers.append("NO_PUBLIC_SNAPSHOTS_CREATED")

    if blockers:
        decision = "R55_4_SIGNAL_CONTROLLED_PUBLIC_PAPER_OBSERVATION_RUNNER_HELD_NO_REAL_ORDERS"
        next_step = "R55_7A_PUBLIC_OBSERVATION_RUNNER_REMEDIATION_NO_REAL_ORDERS"
        runner_passed = False
    elif total_observations >= FIRST_REVIEW_SIGNAL_COUNT:
        decision = "R55_4_SIGNAL_CONTROLLED_PUBLIC_PAPER_OBSERVATION_FIRST_REVIEW_READY_NO_REAL_ORDERS"
        next_step = "R55_8_R55_4_SIGNAL_FIRST_50_OBSERVATION_REVIEW_NO_REAL_ORDERS"
        runner_passed = True
    else:
        decision = "R55_4_SIGNAL_CONTROLLED_PUBLIC_PAPER_OBSERVATION_RUNNING_NO_REAL_ORDERS"
        next_step = "R55_7_CONTINUE_R55_4_SIGNAL_CONTROLLED_PUBLIC_PAPER_OBSERVATION_NO_REAL_ORDERS"
        runner_passed = True

    report = {
        "r55_7_status": "R55_4_SIGNAL_CONTROLLED_PUBLIC_PAPER_OBSERVATION_RUNNER_COMPLETED",
        "r55_7_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "source_r55_6_report_loaded": source_loaded,
        "source_r55_6_operator_signed_off": operator_signed_off,
        "source_r55_6_controlled_paper_observation_allowed": allowed_by_r55_6,
        "source_signal_policy_loaded": bool(policy),
        "source_controlled_observation_contract_loaded": bool(contract),
        "approved_signal_family": APPROVED_SIGNAL_FAMILY,
        "approved_signal_direction": APPROVED_DIRECTION,
        "approved_signal_rule": "VOLATILE_TRANSITION + FUNDING_POSITIVE_EXTREME -> SHORT",
        "live_regime_proxy_used": True,
        "regime_proxy_formula_frozen": True,
        "funding_extreme_gate_frozen": True,
        "symbols_evaluated": len(symbols),
        "snapshot_count": len(snapshots),
        "signal_decision_count": len(decisions),
        "qualified_signal_count": qualified_signal_count,
        "new_observation_count": len(new_ledger_rows),
        "duplicate_observation_count": duplicate_count,
        "total_observation_ledger_count": total_observations,
        "first_review_signal_count": FIRST_REVIEW_SIGNAL_COUNT,
        "target_observation_signal_count": TARGET_OBSERVATION_SIGNAL_COUNT,
        "observation_horizon_hours": DEFAULT_OBSERVATION_HORIZON_HOURS,
        "max_paper_capital_usd": max_capital,
        "max_paper_positions": max_positions,
        "public_network_requests_executed": http_getter is None and not bool(blockers[:4]),
        "network_used": http_getter is None and not bool(blockers[:4]),
        "bybit_public_base_url": BYBIT_BASE_URL,
        "public_network_request_count": request_count,
        "successful_public_response_count": successful,
        "fetch_failure_count": failures,
        "controlled_public_paper_observation_runner_passed": runner_passed,
        "observation_ledger_updated": bool(new_ledger_rows),
        "next_step_allowed": next_step,
        "blocker_summary": blockers,
        "warning_summary": warnings,
        **FORBIDDEN_BOUNDARIES,
    }
    # public_network fields intentionally override static forbidden-boundary defaults for public market data only.
    report["public_network_requests_executed"] = http_getter is None and request_count > 0
    report["network_used"] = http_getter is None and request_count > 0
    _write_json(report_path, report)
    if progress:
        print(f"r55_7_status={report['r55_7_status']}")
        print(f"r55_7_decision={report['r55_7_decision']}")
        for key in ["version", "source_r55_6_report_loaded", "source_r55_6_operator_signed_off", "source_r55_6_controlled_paper_observation_allowed", "symbols_evaluated", "snapshot_count", "qualified_signal_count", "new_observation_count", "total_observation_ledger_count", "public_network_request_count", "successful_public_response_count", "fetch_failure_count", "controlled_public_paper_observation_runner_passed", "next_step_allowed", "paper_order_created", "real_order_created", "runtime_parameters_published", "blocker_summary"]:
            print(f"{key}={report.get(key)}")
    return report


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-r55-6-dir", default=str(DEFAULT_SOURCE_R55_6_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--symbols", default="")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args(argv)
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()] or None
    return run_bybit_derivatives_controlled_public_paper_observation_runner(
        source_r55_6_dir=Path(args.source_r55_6_dir),
        output_dir=Path(args.output_dir),
        symbols=symbols,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
        smoke=args.smoke,
    )


if __name__ == "__main__":
    main()
