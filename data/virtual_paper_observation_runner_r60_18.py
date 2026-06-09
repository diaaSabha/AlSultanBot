from __future__ import annotations

import argparse
import csv
import importlib
import json
import math
import shutil
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VERSION = "0.45.7.60-r60.18-hf7"
STEP_NAME = "Clean Strict 24H Virtual Paper Runner / Fixed Allocation / Public Only / No Orders"

DEFAULT_VIRTUAL_CAPITAL_USD = 10000.0
DEFAULT_ALLOCATION_USD = 29.4
RISK_HEAT_RATIO = 0.322161 / 44.625
DEFAULT_RUN_HOURS = 24.0

PIPELINE_CHECK_INTERVAL_SECONDS = 30
POSITION_MONITOR_INTERVAL_SECONDS = 10
POST_TRADE_COOLDOWN_SECONDS = 120
DAILY_LOSS_LIMIT_USD = 15.0
MAX_CONSECUTIVE_LOSSES = 5
MAX_POSITION_AGE_SECONDS = 7200

TAKE_PROFIT_R_MULTIPLE = 1.25
STOP_LOSS_R_MULTIPLE = 1.0
PROFIT_LOCK_ARM_R_MULTIPLE = 0.55
PROFIT_LOCK_GIVEBACK_R_MULTIPLE = 0.35
DEFAULT_ATR_FALLBACK_PCT = 0.0072

ENTRY_MODE_STRICT = "STRICT_APPROVED"
STRICT_ONLY_MODE = True
OBSERVATION_MODE_ALLOWED = False

LIVE_TRADING = False
PAPER_ONLY = True
PUBLIC_DATA_ONLY = True
REAL_ORDER_SUBMITTED = False

R60_ROOT = Path("memory/institutional_runner_v2")
STATE_PATH = R60_ROOT / "r60_18_runner_state.json"
LATEST_STATUS_PATH = R60_ROOT / "r60_18_latest_runtime_status.json"
DASHBOARD_STATUS_PATH = R60_ROOT / "r60_18_dashboard_latest" / "latest_runtime_status.json"
SESSION_LEDGER_PATH = R60_ROOT / "r60_18_session_ledger.csv"
TRADE_LEDGER_PATH = R60_ROOT / "r60_18_trade_ledger.csv"
ATTRIBUTION_LEDGER_PATH = R60_ROOT / "r60_18_strict_vs_observation_attribution.csv"
DAILY_REPORT_PATH = R60_ROOT / "r60_18_daily_report.json"
RESET_REPORT_PATH = R60_ROOT / "r60_18_hf7_clean_reset_report.json"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_18_source_of_truth.json"

BINANCE_PUBLIC_BASE = "https://api.binance.com"
ALLOWED_PUBLIC_PATHS = {"/api/v3/ticker/price", "/api/v3/klines"}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def utc_today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def parse_utc(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        value = float(value)
        if math.isnan(value) or math.isinf(value):
            return default
        return value
    except Exception:
        return default


def as_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except Exception:
        return default


def round8(value: Any) -> float:
    return round(as_float(value), 8)


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def append_csv(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists()
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(row.keys()))
        if not exists:
            writer.writeheader()
        writer.writerow(row)


def public_get_json(path: str, params: dict[str, Any], timeout: int = 10) -> Any:
    if path not in ALLOWED_PUBLIC_PATHS:
        raise RuntimeError(f"PUBLIC_ROUTE_BLOCKED:{path}")
    query = urllib.parse.urlencode(params)
    url = f"{BINANCE_PUBLIC_BASE}{path}?{query}"
    request = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r60.18-hf7-strict-clean"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_public_price(symbol: str, allow_public_network: bool) -> float:
    if not allow_public_network:
        raise RuntimeError("PUBLIC_NETWORK_NOT_ALLOWED")
    data = public_get_json("/api/v3/ticker/price", {"symbol": symbol})
    price = as_float(data.get("price"))
    if price <= 0:
        raise RuntimeError(f"INVALID_PUBLIC_PRICE:{symbol}")
    return price


def fetch_klines(symbol: str, allow_public_network: bool, interval: str = "15m", limit: int = 40) -> list[list[Any]]:
    if not allow_public_network:
        raise RuntimeError("PUBLIC_NETWORK_NOT_ALLOWED")
    data = public_get_json("/api/v3/klines", {"symbol": symbol, "interval": interval, "limit": limit})
    if not isinstance(data, list):
        raise RuntimeError(f"INVALID_KLINES:{symbol}")
    return data


def compute_atr_usd(klines: list[list[Any]], fallback_price: float) -> float:
    ranges: list[float] = []
    for row in klines:
        try:
            high = float(row[2]); low = float(row[3])
            if high >= low > 0:
                ranges.append(high - low)
        except Exception:
            continue
    if len(ranges) < 5:
        return max(fallback_price * DEFAULT_ATR_FALLBACK_PCT, 1e-8)
    lookback = ranges[-14:]
    return max(sum(lookback) / len(lookback), fallback_price * 0.001, 1e-8)


def pnl_usd(direction: str, entry_price: float, current_price: float, allocation_usd: float) -> float:
    if entry_price <= 0 or current_price <= 0 or allocation_usd <= 0:
        return 0.0
    if direction == "SHORT":
        return allocation_usd * ((entry_price - current_price) / entry_price)
    return allocation_usd * ((current_price - entry_price) / entry_price)


def move_atr(direction: str, entry_price: float, current_price: float, atr_usd: float) -> float:
    if entry_price <= 0 or current_price <= 0 or atr_usd <= 0:
        return 0.0
    if direction == "SHORT":
        return (entry_price - current_price) / atr_usd
    return (current_price - entry_price) / atr_usd


def risk_heat_from_allocation(allocation_usd: float) -> float:
    return round8(allocation_usd * RISK_HEAT_RATIO)


@dataclass
class RunnerState:
    session_date: str
    session_start_utc: str
    runner_status: str = "ACTIVE"
    virtual_capital_usd: float = DEFAULT_VIRTUAL_CAPITAL_USD
    allocation_usd: float = DEFAULT_ALLOCATION_USD
    risk_heat_usd: float = risk_heat_from_allocation(DEFAULT_ALLOCATION_USD)
    run_started_utc: str | None = None
    run_deadline_utc: str | None = None

    session_pnl_usd: float = 0.0
    session_trade_count: int = 0
    session_win_count: int = 0
    session_loss_count: int = 0
    consecutive_losses: int = 0

    strict_pipeline_check_count: int = 0
    strict_pipeline_approval_count: int = 0
    strict_entry_count: int = 0
    observation_entry_count: int = 0
    blocked_strict_observation_entry_count: int = 0

    position_open: bool = False
    position_trade_id: str | None = None
    position_symbol: str | None = None
    position_edge_type: str | None = None
    position_direction: str | None = None
    position_entry_mode: str | None = None
    position_strict_approved_at_entry: bool = False
    position_entry_price: float | None = None
    position_entry_utc: str | None = None
    position_allocation_usd: float | None = None
    position_risk_heat_usd: float | None = None
    position_atr_usd: float | None = None
    position_hwm_pnl_usd: float = 0.0
    position_lwm_pnl_usd: float = 0.0
    position_hwm_move_atr: float = 0.0
    position_strict_rejection_reasons: str = ""
    regime_at_entry: str | None = None

    last_pipeline_check_utc: str | None = None
    last_regime: str | None = None
    last_rejection_reasons: str = ""
    last_observation_candidate: str | None = None
    halt_reason: str | None = None
    halt_utc: str | None = None


@dataclass
class TradeRecord:
    trade_id: str
    symbol: str
    edge_type: str
    direction: str
    entry_mode: str
    strict_approved_at_entry: bool
    entry_price: float
    close_price: float
    entry_utc: str
    close_utc: str
    age_seconds: int
    allocation_usd: float
    realized_pnl_usd: float
    hwm_pnl_usd: float
    lwm_pnl_usd: float
    close_reason: str
    regime_at_entry: str
    paper_only: bool = True
    real_order_submitted: bool = False
    live_trading: bool = False


def archive_and_clean_state() -> dict[str, Any]:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    quarantine = R60_ROOT / "quarantine_r60_18_invalid_observation_hf7" / stamp
    quarantine.mkdir(parents=True, exist_ok=True)
    targets = [
        STATE_PATH, LATEST_STATUS_PATH, DASHBOARD_STATUS_PATH, SESSION_LEDGER_PATH,
        TRADE_LEDGER_PATH, ATTRIBUTION_LEDGER_PATH, DAILY_REPORT_PATH, SOURCE_OF_TRUTH_PATH
    ]
    moved = []
    for path in targets:
        if path.exists():
            dest = quarantine / path.name
            shutil.move(str(path), str(dest))
            moved.append({"from": str(path), "to": str(dest)})
    report = {
        "reset_status": "R60_18_HF7_CLEAN_RESET_COMPLETED",
        "timestamp_utc": utc_now(),
        "quarantine_dir": str(quarantine),
        "moved": moved,
        "strict_only_mode": True,
        "observation_mode_allowed": False,
        "allocation_usd": DEFAULT_ALLOCATION_USD,
        "risk_heat_usd": risk_heat_from_allocation(DEFAULT_ALLOCATION_USD),
    }
    write_json(RESET_REPORT_PATH, report)
    return report


class PipelineRunner:
    def run(self, progress: bool = False) -> dict[str, Any]:
        start = time.time()
        try:
            module = importlib.import_module("data.live_public_paper_observation_pipeline_bound_r60_15")
            result = module.run(cycles=1, sleep_seconds=0, dry_run_no_delegate=False, progress=progress)
            decision = result.get("pre_entry_decision") or {}
            approved = bool(result.get("pipeline_approved"))
            candidate = {
                "symbol": decision.get("candidate_symbol"),
                "edge_type": decision.get("candidate_edge_type"),
                "direction": decision.get("candidate_direction"),
            } if approved else {}
            return {
                "pipeline_ran": True,
                "strict_approved": approved,
                "strict_candidate": candidate,
                "observation_candidate": {},
                "observation_candidate_count": 0,
                "observation_mode_allowed": False,
                "regime": decision.get("resolved_regime"),
                "rejection_reasons": decision.get("rejection_reasons", []),
                "elapsed_seconds": round(time.time() - start, 3),
            }
        except Exception as exc:
            return {
                "pipeline_ran": False,
                "strict_approved": False,
                "strict_candidate": {},
                "observation_candidate": {},
                "observation_candidate_count": 0,
                "observation_mode_allowed": False,
                "regime": None,
                "rejection_reasons": [f"PIPELINE_ERROR:{repr(exc)}"],
                "elapsed_seconds": round(time.time() - start, 3),
            }


class StrictRunner:
    def __init__(self, allocation_usd: float, progress: bool, allow_public_network: bool, no_sleep: bool, run_hours: float):
        self.allocation_usd = round8(allocation_usd)
        self.risk_heat_usd = risk_heat_from_allocation(self.allocation_usd)
        self.progress = progress
        self.allow_public_network = allow_public_network
        self.no_sleep = no_sleep
        self.run_hours = run_hours
        self.pipeline = PipelineRunner()
        self.state = self._load_state()
        if not self.state.run_started_utc:
            self.state.run_started_utc = utc_now()
        if not self.state.run_deadline_utc:
            self.state.run_deadline_utc = datetime.fromtimestamp(time.time() + run_hours * 3600, tz=timezone.utc).replace(microsecond=0).isoformat()
        self.state.allocation_usd = self.allocation_usd
        self.state.risk_heat_usd = self.risk_heat_usd
        self._write_source()
        self._save()

    def run_forever(self) -> None:
        try:
            while True:
                if self._deadline_reached():
                    self.state.runner_status = "COMPLETED_24H_WINDOW"
                    self._save()
                    return
                self.run_one_cycle()
        except KeyboardInterrupt:
            self.state.runner_status = "STOPPED_BY_OPERATOR"
            self._save()

    def run_for_cycles(self, cycles: int) -> dict[str, Any]:
        for _ in range(max(0, cycles)):
            self.run_one_cycle()
            if self.state.runner_status.startswith("HALTED"):
                break
        return self._status()

    def run_one_cycle(self) -> None:
        if self._invalid_stale_position():
            self.state.runner_status = "HALTED_INVALID_STALE_POSITION_REQUIRES_RESET"
            self.state.halt_reason = "INVALID_OBSERVATION_OR_OVERSIZED_POSITION_PRESENT"
            self.state.halt_utc = utc_now()
            self._save()
            return

        if self.state.session_pnl_usd <= -DAILY_LOSS_LIMIT_USD:
            self.state.runner_status = "HALTED"
            self.state.halt_reason = "DAILY_LOSS_LIMIT_REACHED"
            self.state.halt_utc = utc_now()
            self._save()
            return

        if self.state.consecutive_losses >= MAX_CONSECUTIVE_LOSSES:
            self.state.runner_status = "HALTED"
            self.state.halt_reason = "MAX_CONSECUTIVE_LOSSES_REACHED"
            self.state.halt_utc = utc_now()
            self._save()
            return

        if self.state.position_open:
            self._monitor_position()
            self._sleep(POSITION_MONITOR_INTERVAL_SECONDS)
            return

        self.state.strict_pipeline_check_count += 1
        self.state.last_pipeline_check_utc = utc_now()
        result = self.pipeline.run(progress=self.progress)
        self.state.last_regime = result.get("regime")
        self.state.last_rejection_reasons = "|".join(str(x) for x in result.get("rejection_reasons", []))
        self.state.last_observation_candidate = None

        if not result.get("strict_approved"):
            self._log("STRICT_REJECTED_NO_ENTRY")
            self._append_session("STRICT_REJECTED_NO_ENTRY", 0.0, 0.0, "NO_ENTRY")
            self._save()
            self._sleep(PIPELINE_CHECK_INTERVAL_SECONDS)
            return

        self.state.strict_pipeline_approval_count += 1
        self.state.strict_entry_count += 1
        self._open_position(result.get("strict_candidate") or {}, str(result.get("regime") or ""))
        self._save()

    def _open_position(self, candidate: dict[str, Any], regime: str) -> None:
        symbol = str(candidate.get("symbol") or "")
        edge = str(candidate.get("edge_type") or "")
        direction = str(candidate.get("direction") or "")
        if not symbol or not edge or direction not in {"LONG", "SHORT"}:
            self._append_session("STRICT_APPROVED_BUT_CANDIDATE_INVALID", 0.0, 0.0, "NO_ENTRY")
            return
        price = fetch_public_price(symbol, self.allow_public_network)
        atr = compute_atr_usd(fetch_klines(symbol, self.allow_public_network), price)
        now = utc_now()
        self.state.position_open = True
        self.state.position_trade_id = f"r60_18_hf7_{symbol}_{int(time.time())}"
        self.state.position_symbol = symbol
        self.state.position_edge_type = edge
        self.state.position_direction = direction
        self.state.position_entry_mode = ENTRY_MODE_STRICT
        self.state.position_strict_approved_at_entry = True
        self.state.position_entry_price = price
        self.state.position_entry_utc = now
        self.state.position_allocation_usd = self.allocation_usd
        self.state.position_risk_heat_usd = self.risk_heat_usd
        self.state.position_atr_usd = atr
        self.state.position_hwm_pnl_usd = 0.0
        self.state.position_lwm_pnl_usd = 0.0
        self.state.regime_at_entry = regime
        self._append_session("STRICT_POSITION_OPENED", price, 0.0, "OPEN")
        self._log(f"STRICT_POSITION_OPENED {symbol} allocation={self.allocation_usd} risk={self.risk_heat_usd}")

    def _monitor_position(self) -> None:
        symbol = self.state.position_symbol or ""
        price = fetch_public_price(symbol, self.allow_public_network)
        pnl = pnl_usd(self.state.position_direction or "LONG", as_float(self.state.position_entry_price), price, as_float(self.state.position_allocation_usd))
        move = move_atr(self.state.position_direction or "LONG", as_float(self.state.position_entry_price), price, as_float(self.state.position_atr_usd))
        self.state.position_hwm_pnl_usd = max(self.state.position_hwm_pnl_usd, pnl)
        self.state.position_lwm_pnl_usd = min(self.state.position_lwm_pnl_usd, pnl)
        self.state.position_hwm_move_atr = max(self.state.position_hwm_move_atr, move)

        action = self._exit_action(pnl)
        self._append_session("POSITION_MONITOR", price, pnl, action)
        if action != "HOLD":
            record = self._close_position(action, price, pnl)
            append_csv(TRADE_LEDGER_PATH, asdict(record))
            self._update_session(record)
            self._sleep(POST_TRADE_COOLDOWN_SECONDS)
        self._save()

    def _exit_action(self, pnl: float) -> str:
        risk = max(as_float(self.state.position_risk_heat_usd), 0.01)
        hwm = as_float(self.state.position_hwm_pnl_usd)
        age = 0
        if self.state.position_entry_utc:
            age = (datetime.now(timezone.utc) - parse_utc(self.state.position_entry_utc)).total_seconds()
        if age > MAX_POSITION_AGE_SECONDS:
            return "MAX_AGE_FORCE_CLOSE"
        if pnl <= -STOP_LOSS_R_MULTIPLE * risk:
            return "CLOSE_STOP_LOSS_RISK_HEAT"
        if pnl >= TAKE_PROFIT_R_MULTIPLE * risk:
            return "CLOSE_TAKE_PROFIT_RISK_HEAT"
        if hwm >= PROFIT_LOCK_ARM_R_MULTIPLE * risk and (hwm - pnl) >= PROFIT_LOCK_GIVEBACK_R_MULTIPLE * risk:
            return "CLOSE_HWM_GIVEBACK_PROFIT_LOCK"
        return "HOLD"

    def _close_position(self, reason: str, price: float, pnl: float) -> TradeRecord:
        entry_utc = self.state.position_entry_utc or utc_now()
        age = int((datetime.now(timezone.utc) - parse_utc(entry_utc)).total_seconds())
        record = TradeRecord(
            trade_id=self.state.position_trade_id or f"r60_18_hf7_{int(time.time())}",
            symbol=self.state.position_symbol or "",
            edge_type=self.state.position_edge_type or "",
            direction=self.state.position_direction or "",
            entry_mode=self.state.position_entry_mode or ENTRY_MODE_STRICT,
            strict_approved_at_entry=True,
            entry_price=round8(self.state.position_entry_price),
            close_price=round8(price),
            entry_utc=entry_utc,
            close_utc=utc_now(),
            age_seconds=age,
            allocation_usd=round8(self.state.position_allocation_usd),
            realized_pnl_usd=round8(pnl),
            hwm_pnl_usd=round8(self.state.position_hwm_pnl_usd),
            lwm_pnl_usd=round8(self.state.position_lwm_pnl_usd),
            close_reason=reason,
            regime_at_entry=self.state.regime_at_entry or "",
        )
        self.state.position_open = False
        self.state.position_trade_id = None
        self.state.position_symbol = None
        self.state.position_edge_type = None
        self.state.position_direction = None
        self.state.position_entry_mode = None
        self.state.position_strict_approved_at_entry = False
        self.state.position_entry_price = None
        self.state.position_entry_utc = None
        self.state.position_allocation_usd = None
        self.state.position_risk_heat_usd = None
        self.state.position_atr_usd = None
        self.state.position_hwm_pnl_usd = 0.0
        self.state.position_lwm_pnl_usd = 0.0
        return record

    def _update_session(self, record: TradeRecord) -> None:
        self.state.session_trade_count += 1
        self.state.session_pnl_usd = round8(self.state.session_pnl_usd + record.realized_pnl_usd)
        if record.realized_pnl_usd > 0:
            self.state.session_win_count += 1
            self.state.consecutive_losses = 0
        else:
            self.state.session_loss_count += 1
            self.state.consecutive_losses += 1

    def _append_session(self, action: str, price: float, pnl: float, exit_action: str) -> None:
        append_csv(SESSION_LEDGER_PATH, {
            "timestamp_utc": utc_now(),
            "action": action,
            "strict_approved": action.startswith("STRICT_POSITION"),
            "observation_mode_allowed": False,
            "symbol": self.state.position_symbol or "",
            "price": round8(price),
            "unrealized_pnl_usd": round8(pnl),
            "exit_action": exit_action,
            "rejection_reasons": self.state.last_rejection_reasons,
            "allocation_usd": self.state.position_allocation_usd or self.allocation_usd,
            "risk_heat_usd": self.state.position_risk_heat_usd or self.risk_heat_usd,
            "paper_only": True,
            "real_order_submitted": False,
            "live_trading": False,
        })

    def _invalid_stale_position(self) -> bool:
        if not self.state.position_open:
            return False
        if self.state.position_entry_mode != ENTRY_MODE_STRICT:
            return True
        if round8(self.state.position_allocation_usd) != round8(self.allocation_usd):
            return True
        return False

    def _load_state(self) -> RunnerState:
        raw = read_json(STATE_PATH)
        if raw:
            try:
                state = RunnerState(**raw)
                if state.session_date == utc_today():
                    return state
            except Exception:
                pass
        return RunnerState(session_date=utc_today(), session_start_utc=utc_now(), allocation_usd=self.allocation_usd, risk_heat_usd=self.risk_heat_usd)

    def _status(self) -> dict[str, Any]:
        trades = self.state.session_trade_count
        return {
            "version": VERSION,
            "step_name": STEP_NAME,
            "runner_status": self.state.runner_status,
            "run_started_utc": self.state.run_started_utc,
            "run_deadline_utc": self.state.run_deadline_utc,
            "session_date": self.state.session_date,
            "virtual_capital_usd": self.state.virtual_capital_usd,
            "session_pnl_usd": round8(self.state.session_pnl_usd),
            "session_return_percent": round8((self.state.session_pnl_usd / self.state.virtual_capital_usd) * 100.0),
            "session_trade_count": trades,
            "session_win_count": self.state.session_win_count,
            "session_loss_count": self.state.session_loss_count,
            "win_rate": (self.state.session_win_count / trades) if trades else 0.0,
            "consecutive_losses": self.state.consecutive_losses,
            "daily_loss_limit_usd": DAILY_LOSS_LIMIT_USD,
            "strict_only_mode": True,
            "observation_mode_allowed": False,
            "strict_pipeline_check_count": self.state.strict_pipeline_check_count,
            "strict_pipeline_approval_count": self.state.strict_pipeline_approval_count,
            "strict_entry_count": self.state.strict_entry_count,
            "observation_entry_count": 0,
            "blocked_strict_observation_entry_count": 0,
            "position_open": self.state.position_open,
            "position_symbol": self.state.position_symbol,
            "position_edge_type": self.state.position_edge_type,
            "position_direction": self.state.position_direction,
            "position_entry_mode": self.state.position_entry_mode,
            "position_strict_approved_at_entry": self.state.position_strict_approved_at_entry,
            "position_entry_price": self.state.position_entry_price,
            "position_entry_utc": self.state.position_entry_utc,
            "position_allocation_usd": self.state.position_allocation_usd,
            "position_risk_heat_usd": self.state.position_risk_heat_usd,
            "position_atr_usd": self.state.position_atr_usd,
            "position_hwm_pnl_usd": round8(self.state.position_hwm_pnl_usd),
            "position_lwm_pnl_usd": round8(self.state.position_lwm_pnl_usd),
            "position_hwm_move_atr": round8(self.state.position_hwm_move_atr),
            "last_pipeline_check_utc": self.state.last_pipeline_check_utc,
            "last_regime": self.state.last_regime,
            "last_rejection_reasons": self.state.last_rejection_reasons,
            "last_observation_candidate": None,
            "halt_reason": self.state.halt_reason,
            "paper_only": True,
            "public_data_only": True,
            "api_key_required": False,
            "api_key_used": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
        }

    def _save(self) -> None:
        write_json(STATE_PATH, asdict(self.state))
        status = self._status()
        write_json(LATEST_STATUS_PATH, status)
        write_json(DASHBOARD_STATUS_PATH, status)
        write_json(DAILY_REPORT_PATH, status)

    def _write_source(self) -> None:
        write_json(SOURCE_OF_TRUTH_PATH, {
            "version": VERSION,
            "strict_only_mode": True,
            "observation_mode_allowed": False,
            "allocation_usd": self.allocation_usd,
            "risk_heat_usd": self.risk_heat_usd,
            "paper_only": True,
            "real_order_submitted": False,
            "live_trading": False,
        })

    def _deadline_reached(self) -> bool:
        if not self.state.run_deadline_utc:
            return False
        return datetime.now(timezone.utc) >= parse_utc(self.state.run_deadline_utc)

    def _sleep(self, seconds: float) -> None:
        if not self.no_sleep and seconds > 0:
            time.sleep(seconds)

    def _log(self, message: str) -> None:
        if self.progress:
            print(f"[{utc_now()}] {message}", flush=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--allow-public-network", action="store_true")
    parser.add_argument("--strict-only", action="store_true", default=True)
    parser.add_argument("--allocation-usd", type=float, default=DEFAULT_ALLOCATION_USD)
    parser.add_argument("--run-hours", type=float, default=DEFAULT_RUN_HOURS)
    parser.add_argument("--reset-state", action="store_true")
    parser.add_argument("--max-cycles", type=int, default=None)
    parser.add_argument("--no-sleep", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.reset_state:
        report = archive_and_clean_state()
        print(json.dumps(report, indent=2, sort_keys=True))
        return

    runner = StrictRunner(
        allocation_usd=args.allocation_usd,
        progress=args.progress,
        allow_public_network=args.allow_public_network,
        no_sleep=args.no_sleep,
        run_hours=args.run_hours,
    )
    if args.max_cycles is not None:
        report = runner.run_for_cycles(args.max_cycles)
        if args.progress:
            print(json.dumps(report, indent=2, sort_keys=True))
    else:
        runner.run_forever()


if __name__ == "__main__":
    main()
