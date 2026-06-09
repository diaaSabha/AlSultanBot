from __future__ import annotations

import argparse
import csv
import importlib
import json
import math
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VERSION = "0.45.7.60-r60.17"
STEP_NAME = "Institutional Continuous Runner 24/7 / Virtual 10000 / Public Paper Only"

# ─── Virtual Capital ───
VIRTUAL_CAPITAL_USD = 10000.0
REFERENCE_CAPITAL_USD = 500.0
MAX_SINGLE_POSITION_FRACTION = 0.125
MAX_SINGLE_POSITION_USD = VIRTUAL_CAPITAL_USD * MAX_SINGLE_POSITION_FRACTION

# ─── Timing ───
PIPELINE_CHECK_INTERVAL_SECONDS = 30
POSITION_MONITOR_INTERVAL_SECONDS = 10
POST_TRADE_COOLDOWN_SECONDS = 120
MAX_PIPELINE_RUN_SECONDS = 60

# ─── Risk Limits ───
DAILY_LOSS_LIMIT_USD = 15.0
MAX_CONSECUTIVE_LOSSES = 5
MAX_POSITION_AGE_SECONDS = 7200
MAX_OPEN_POSITIONS = 1

# ─── Entry / Exit ───
ALLOWED_ENTRY_REGIMES = {"BULL", "EXTREME_BULL"}
DEFAULT_RISK_HEAT_USD_ON_500 = 0.322161
MIN_RISK_HEAT_USD = 2.0
MAX_RISK_HEAT_USD = 15.0
TAKE_PROFIT_R_MULTIPLE = 1.25
STOP_LOSS_R_MULTIPLE = 1.0
PROFIT_LOCK_ARM_R_MULTIPLE = 0.55
PROFIT_LOCK_GIVEBACK_R_MULTIPLE = 0.35
DEFAULT_ATR_FALLBACK_PCT = 0.0072

# ─── Runtime Locks ───
LIVE_TRADING = False
PAPER_ONLY = True
PUBLIC_DATA_ONLY = True
REAL_ORDER_SUBMITTED = False

# ─── Paths ───
R60_ROOT = Path("memory/institutional_runner_v2")
RUNNER_STATE_PATH = R60_ROOT / "r60_17_runner_state.json"
SESSION_LEDGER_PATH = R60_ROOT / "r60_17_session_ledger.csv"
TRADE_LEDGER_PATH = R60_ROOT / "r60_17_trade_ledger.csv"
DAILY_REPORT_PATH = R60_ROOT / "r60_17_daily_report.json"
LATEST_STATUS_PATH = R60_ROOT / "r60_17_latest_runtime_status.json"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_17_source_of_truth.json"
DASHBOARD_DIR = R60_ROOT / "r60_17_dashboard_latest"
DASHBOARD_LATEST_PATH = DASHBOARD_DIR / "latest_runtime_status.json"

BOUND_CONTRACT_PATH = R60_ROOT / "r60_15_bound_candidate_contract_latest.json"
PIPELINE_STATUS_PATH = R60_ROOT / "r60_15_latest_runtime_status.json"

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
        if value is None:
            return default
        value = float(value)
        if math.isnan(value) or math.isinf(value):
            return default
        return value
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


def append_csv(path: Path, row: dict[str, Any], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = list(row.keys())
    exists = path.exists()
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        if not exists:
            writer.writeheader()
        writer.writerow({k: row.get(k) for k in fieldnames})


def validate_public_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.netloc != "api.binance.com" or parsed.path not in ALLOWED_PUBLIC_PATHS:
        raise RuntimeError(f"PUBLIC_ROUTE_BLOCKED:{parsed.path}")
    return url


def public_get_json(path: str, params: dict[str, Any], timeout: int = 10) -> Any:
    query = urllib.parse.urlencode(params)
    url = validate_public_url(f"{BINANCE_PUBLIC_BASE}{path}?{query}")
    request = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r60.17-public-paper-runner"})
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
            high = float(row[2])
            low = float(row[3])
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
    if direction == "LONG":
        return allocation_usd * ((current_price - entry_price) / entry_price)
    return allocation_usd * ((entry_price - current_price) / entry_price)


def move_atr(direction: str, entry_price: float, current_price: float, atr_usd: float) -> float:
    if entry_price <= 0 or current_price <= 0 or atr_usd <= 0:
        return 0.0
    if direction == "LONG":
        return (current_price - entry_price) / atr_usd
    return (entry_price - current_price) / atr_usd


def scale_allocation_to_virtual(candidate_allocation_usd: float) -> float:
    base = as_float(candidate_allocation_usd)
    if base <= 0:
        base = 44.625
    scaled = base * (VIRTUAL_CAPITAL_USD / REFERENCE_CAPITAL_USD)
    return min(round8(scaled), MAX_SINGLE_POSITION_USD)


def scale_risk_heat_to_virtual(candidate_risk_heat_usd: float) -> float:
    base = as_float(candidate_risk_heat_usd, DEFAULT_RISK_HEAT_USD_ON_500)
    scaled = base * (VIRTUAL_CAPITAL_USD / REFERENCE_CAPITAL_USD)
    return min(max(round8(scaled), MIN_RISK_HEAT_USD), MAX_RISK_HEAT_USD)


@dataclass
class RunnerState:
    session_date: str
    session_start_utc: str
    runner_status: str
    virtual_capital_usd: float = VIRTUAL_CAPITAL_USD

    session_pnl_usd: float = 0.0
    session_trade_count: int = 0
    session_win_count: int = 0
    session_loss_count: int = 0
    consecutive_losses: int = 0

    position_open: bool = False
    position_trade_id: str | None = None
    position_symbol: str | None = None
    position_edge_type: str | None = None
    position_direction: str | None = None
    position_entry_price: float | None = None
    position_entry_utc: str | None = None
    position_allocation_usd: float | None = None
    position_risk_heat_usd: float | None = None
    position_atr_usd: float | None = None
    position_hwm_pnl_usd: float = 0.0
    position_lwm_pnl_usd: float = 0.0
    position_hwm_move_atr: float = 0.0
    regime_at_entry: str | None = None

    pipeline_check_count: int = 0
    pipeline_approval_count: int = 0
    last_pipeline_check_utc: str | None = None
    last_regime: str | None = None
    last_rejection_reasons: str = ""

    halt_reason: str | None = None
    halt_utc: str | None = None


@dataclass
class CycleLog:
    cycle_index: int
    timestamp_utc: str
    runner_status: str
    action: str
    pipeline_check_ran: bool
    pipeline_approved: bool
    rejection_reasons: str
    position_open: bool
    symbol: str
    current_price: float
    unrealized_pnl_usd: float
    hwm_pnl_usd: float
    lwm_pnl_usd: float
    exit_action: str
    session_pnl_usd: float
    consecutive_losses: int
    virtual_capital_usd: float = VIRTUAL_CAPITAL_USD
    paper_only: bool = True
    real_order_submitted: bool = False
    live_trading: bool = False


@dataclass
class TradeRecord:
    trade_id: str
    symbol: str
    edge_type: str
    direction: str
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
    virtual_capital_usd: float = VIRTUAL_CAPITAL_USD
    paper_only: bool = True
    real_order_submitted: bool = False
    live_trading: bool = False


class SafetyGuard:
    def __init__(self, state: RunnerState):
        self.state = state

    def check(self) -> tuple[bool, str]:
        if self.state.session_pnl_usd <= -DAILY_LOSS_LIMIT_USD:
            return False, "DAILY_LOSS_LIMIT_REACHED"
        if self.state.consecutive_losses >= MAX_CONSECUTIVE_LOSSES:
            return False, "MAX_CONSECUTIVE_LOSSES_REACHED"
        if self.state.position_open:
            return False, "POSITION_ALREADY_OPEN"
        if self.state.session_date != utc_today():
            return False, "NEW_SESSION_REQUIRED"
        return True, "SAFE"

    def check_position_age(self, entry_utc: str | None) -> tuple[bool, str]:
        if not entry_utc:
            return False, "AGE_UNKNOWN"
        age = (datetime.now(timezone.utc) - parse_utc(entry_utc)).total_seconds()
        if age > MAX_POSITION_AGE_SECONDS:
            return True, "MAX_AGE_FORCE_CLOSE"
        return False, "AGE_OK"


class PipelineRunner:
    def run(self, progress: bool = False) -> dict[str, Any]:
        start = time.time()
        try:
            module = importlib.import_module("data.live_public_paper_observation_pipeline_bound_r60_15")
            result = module.run(
                cycles=1,
                sleep_seconds=0,
                dry_run_no_delegate=False,
                progress=progress,
            )
            elapsed = round(time.time() - start, 3)
            decision = result.get("pre_entry_decision") or {}
            return {
                "approved": bool(result.get("pipeline_approved")),
                "contract_created": bool(result.get("bound_candidate_contract_created")),
                "symbol": decision.get("candidate_symbol"),
                "edge_type": decision.get("candidate_edge_type"),
                "direction": decision.get("candidate_direction"),
                "allocation_usd_on_500": decision.get("candidate_allocation_usd"),
                "risk_heat_usd_on_500": decision.get("candidate_risk_heat_usd"),
                "regime": decision.get("resolved_regime"),
                "rejection_reasons": decision.get("rejection_reasons", []),
                "elapsed_seconds": elapsed,
                "pipeline_ran": True,
                "raw_decision": result.get("r60_15_decision"),
            }
        except Exception as exc:
            return {
                "approved": False,
                "contract_created": False,
                "pipeline_ran": False,
                "error": repr(exc),
                "rejection_reasons": [f"PIPELINE_ERROR:{repr(exc)}"],
                "elapsed_seconds": round(time.time() - start, 3),
            }


class PositionManager:
    def __init__(self, state: RunnerState, allow_public_network: bool):
        self.state = state
        self.allow_public_network = allow_public_network

    def open(self, pipeline_result: dict[str, Any]) -> bool:
        symbol = str(pipeline_result.get("symbol") or "")
        edge_type = str(pipeline_result.get("edge_type") or "")
        direction = str(pipeline_result.get("direction") or "")
        regime = str(pipeline_result.get("regime") or "")
        if regime not in ALLOWED_ENTRY_REGIMES:
            return False
        if not symbol or not edge_type or direction not in {"LONG", "SHORT"}:
            return False

        price = fetch_public_price(symbol, allow_public_network=self.allow_public_network)
        klines = fetch_klines(symbol, allow_public_network=self.allow_public_network)
        atr_usd = compute_atr_usd(klines, fallback_price=price)
        allocation_usd = scale_allocation_to_virtual(pipeline_result.get("allocation_usd_on_500"))
        risk_heat_usd = scale_risk_heat_to_virtual(pipeline_result.get("risk_heat_usd_on_500"))

        now = utc_now()
        self.state.position_open = True
        self.state.position_trade_id = f"r60_17_{symbol}_{int(time.time())}"
        self.state.position_symbol = symbol
        self.state.position_edge_type = edge_type
        self.state.position_direction = direction
        self.state.position_entry_price = price
        self.state.position_entry_utc = now
        self.state.position_allocation_usd = allocation_usd
        self.state.position_risk_heat_usd = risk_heat_usd
        self.state.position_atr_usd = atr_usd
        self.state.position_hwm_pnl_usd = 0.0
        self.state.position_lwm_pnl_usd = 0.0
        self.state.position_hwm_move_atr = 0.0
        self.state.regime_at_entry = regime
        return True

    def monitor_cycle(self) -> tuple[str, float, float]:
        symbol = self.state.position_symbol or ""
        direction = self.state.position_direction or "LONG"
        entry = as_float(self.state.position_entry_price)
        allocation = as_float(self.state.position_allocation_usd)
        atr_usd = as_float(self.state.position_atr_usd, entry * DEFAULT_ATR_FALLBACK_PCT)
        price = fetch_public_price(symbol, allow_public_network=self.allow_public_network)
        pnl = pnl_usd(direction, entry, price, allocation)
        current_move_atr = move_atr(direction, entry, price, atr_usd)

        self.state.position_hwm_pnl_usd = max(self.state.position_hwm_pnl_usd, pnl)
        self.state.position_lwm_pnl_usd = min(self.state.position_lwm_pnl_usd, pnl)
        self.state.position_hwm_move_atr = max(self.state.position_hwm_move_atr, current_move_atr)

        age_exceeded, age_reason = SafetyGuard(self.state).check_position_age(self.state.position_entry_utc)
        if age_exceeded:
            return age_reason, pnl, price

        action = self.exit_action(pnl)
        return action, pnl, price

    def exit_action(self, pnl: float) -> str:
        risk = max(as_float(self.state.position_risk_heat_usd), MIN_RISK_HEAT_USD)
        hwm = as_float(self.state.position_hwm_pnl_usd)
        if pnl <= -STOP_LOSS_R_MULTIPLE * risk:
            return "CLOSE_STOP_LOSS_RISK_HEAT"
        if pnl >= TAKE_PROFIT_R_MULTIPLE * risk:
            return "CLOSE_TAKE_PROFIT_RISK_HEAT"
        if hwm >= PROFIT_LOCK_ARM_R_MULTIPLE * risk and (hwm - pnl) >= PROFIT_LOCK_GIVEBACK_R_MULTIPLE * risk:
            return "CLOSE_HWM_GIVEBACK_PROFIT_LOCK"
        return "HOLD"

    def close(self, exit_action: str, close_price: float, close_pnl: float) -> TradeRecord:
        entry_utc = self.state.position_entry_utc or utc_now()
        age = int((datetime.now(timezone.utc) - parse_utc(entry_utc)).total_seconds())
        record = TradeRecord(
            trade_id=self.state.position_trade_id or f"r60_17_{self.state.position_symbol}_{int(time.time())}",
            symbol=self.state.position_symbol or "",
            edge_type=self.state.position_edge_type or "",
            direction=self.state.position_direction or "",
            entry_price=round8(self.state.position_entry_price),
            close_price=round8(close_price),
            entry_utc=entry_utc,
            close_utc=utc_now(),
            age_seconds=age,
            allocation_usd=round8(self.state.position_allocation_usd),
            realized_pnl_usd=round8(close_pnl),
            hwm_pnl_usd=round8(self.state.position_hwm_pnl_usd),
            lwm_pnl_usd=round8(self.state.position_lwm_pnl_usd),
            close_reason=exit_action,
            regime_at_entry=self.state.regime_at_entry or "",
        )
        self.state.position_open = False
        self.state.position_trade_id = None
        self.state.position_symbol = None
        self.state.position_edge_type = None
        self.state.position_direction = None
        self.state.position_entry_price = None
        self.state.position_entry_utc = None
        self.state.position_allocation_usd = None
        self.state.position_risk_heat_usd = None
        self.state.position_atr_usd = None
        self.state.position_hwm_pnl_usd = 0.0
        self.state.position_lwm_pnl_usd = 0.0
        self.state.position_hwm_move_atr = 0.0
        self.state.regime_at_entry = None
        return record


class InstitutionalContinuousRunner:
    def __init__(self, progress: bool = False, allow_public_network: bool = False, no_sleep: bool = False):
        self.progress = progress
        self.allow_public_network = allow_public_network
        self.no_sleep = no_sleep
        self.state = self._load_or_create_state()
        self.safety = SafetyGuard(self.state)
        self.pipeline = PipelineRunner()
        self.position_mgr = PositionManager(self.state, allow_public_network=allow_public_network)
        self.cycle_index = 0
        self._write_source_of_truth()

    def run_forever(self) -> None:
        self._log(f"r60.17 runner starting status={self.state.runner_status} capital={VIRTUAL_CAPITAL_USD}")
        try:
            while True:
                self.cycle_index += 1
                self.run_one_cycle()
        except KeyboardInterrupt:
            self._log("r60.17 stopped by operator")
            self.state.runner_status = "STOPPED_BY_OPERATOR"
            self._save_state()

    def run_for_cycles(self, max_cycles: int) -> dict[str, Any]:
        for _ in range(max_cycles):
            self.cycle_index += 1
            self.run_one_cycle()
            if self.state.runner_status == "HALTED":
                break
        self._write_dashboard()
        return read_json(LATEST_STATUS_PATH)

    def run_one_cycle(self) -> None:
        safe, reason = self.safety.check()
        if not safe and reason != "POSITION_ALREADY_OPEN":
            self._handle_halt(reason)
            return
        if self.state.position_open:
            self._monitor_open_position_once()
            self._save_state()
            self._sleep(POSITION_MONITOR_INTERVAL_SECONDS)
            return

        self.state.pipeline_check_count += 1
        self.state.last_pipeline_check_utc = utc_now()
        result = self.pipeline.run(progress=self.progress)
        self.state.last_regime = result.get("regime")
        self.state.last_rejection_reasons = "|".join(result.get("rejection_reasons", []))
        self._log_cycle(result=result, action="PIPELINE_CHECK")

        if not result.get("approved"):
            self._log(f"r60.17 REJECTED reasons={self.state.last_rejection_reasons}")
            self._save_state()
            self._sleep(PIPELINE_CHECK_INTERVAL_SECONDS)
            return

        self.state.pipeline_approval_count += 1
        opened = self.position_mgr.open(result)
        if not opened:
            self._log("r60.17 OPEN_FAILED bound candidate could not be opened")
            self._save_state()
            self._sleep(PIPELINE_CHECK_INTERVAL_SECONDS)
            return

        self._log(
            f"r60.17 OPENED symbol={self.state.position_symbol} alloc={self.state.position_allocation_usd} "
            f"risk={self.state.position_risk_heat_usd} entry={self.state.position_entry_price}"
        )
        self._log_cycle(result=result, action="POSITION_OPENED")
        self._save_state()

    def _monitor_open_position_once(self) -> None:
        exit_action, pnl, price = self.position_mgr.monitor_cycle()
        self._log(
            f"r60.17 MONITOR symbol={self.state.position_symbol} price={price:.8f} "
            f"pnl={pnl:.8f} hwm={self.state.position_hwm_pnl_usd:.8f} action={exit_action}"
        )
        self._log_cycle(result={}, action="POSITION_MONITOR", price=price, pnl=pnl, exit_action=exit_action)
        if exit_action != "HOLD" and not exit_action.startswith("ARM"):
            record = self.position_mgr.close(exit_action=exit_action, close_price=price, close_pnl=pnl)
            self._record_closed_trade(record)
            self._update_session_stats(record)
            self._log(f"r60.17 CLOSED reason={exit_action} pnl={record.realized_pnl_usd} session={self.state.session_pnl_usd}")
            self._sleep(POST_TRADE_COOLDOWN_SECONDS)

    def _update_session_stats(self, record: TradeRecord) -> None:
        self.state.session_trade_count += 1
        self.state.session_pnl_usd = round8(self.state.session_pnl_usd + record.realized_pnl_usd)
        if record.realized_pnl_usd > 0:
            self.state.session_win_count += 1
            self.state.consecutive_losses = 0
        else:
            self.state.session_loss_count += 1
            self.state.consecutive_losses += 1

    def _handle_halt(self, reason: str) -> None:
        self._log(f"r60.17 HALT reason={reason}")
        self.state.runner_status = "HALTED"
        self.state.halt_reason = reason
        self.state.halt_utc = utc_now()
        self._save_state()

    def _record_closed_trade(self, record: TradeRecord) -> None:
        append_csv(TRADE_LEDGER_PATH, asdict(record))
        self._write_daily_report()

    def _log_cycle(self, result: dict[str, Any], action: str, price: float = 0.0, pnl: float = 0.0, exit_action: str = "N/A") -> None:
        row = asdict(CycleLog(
            cycle_index=self.cycle_index,
            timestamp_utc=utc_now(),
            runner_status=self.state.runner_status,
            action=action,
            pipeline_check_ran=action == "PIPELINE_CHECK",
            pipeline_approved=bool(result.get("approved")),
            rejection_reasons="|".join(result.get("rejection_reasons", [])),
            position_open=self.state.position_open,
            symbol=self.state.position_symbol or str(result.get("symbol") or ""),
            current_price=round8(price),
            unrealized_pnl_usd=round8(pnl),
            hwm_pnl_usd=round8(self.state.position_hwm_pnl_usd),
            lwm_pnl_usd=round8(self.state.position_lwm_pnl_usd),
            exit_action=exit_action,
            session_pnl_usd=round8(self.state.session_pnl_usd),
            consecutive_losses=self.state.consecutive_losses,
        ))
        append_csv(SESSION_LEDGER_PATH, row)

    def _write_dashboard(self) -> None:
        win_rate = self.state.session_win_count / self.state.session_trade_count if self.state.session_trade_count else 0.0
        payload = {
            "version": VERSION,
            "step_name": STEP_NAME,
            "timestamp_utc": utc_now(),
            "runner_status": self.state.runner_status,
            "virtual_capital_usd": VIRTUAL_CAPITAL_USD,
            "session_date": self.state.session_date,
            "session_pnl_usd": round8(self.state.session_pnl_usd),
            "session_return_percent": round8((self.state.session_pnl_usd / VIRTUAL_CAPITAL_USD) * 100.0),
            "session_trade_count": self.state.session_trade_count,
            "session_win_count": self.state.session_win_count,
            "session_loss_count": self.state.session_loss_count,
            "win_rate": round8(win_rate),
            "consecutive_losses": self.state.consecutive_losses,
            "daily_loss_limit_usd": DAILY_LOSS_LIMIT_USD,
            "position_open": self.state.position_open,
            "position_symbol": self.state.position_symbol,
            "position_edge_type": self.state.position_edge_type,
            "position_direction": self.state.position_direction,
            "position_entry_price": self.state.position_entry_price,
            "position_allocation_usd": self.state.position_allocation_usd,
            "position_risk_heat_usd": self.state.position_risk_heat_usd,
            "position_hwm_pnl_usd": round8(self.state.position_hwm_pnl_usd),
            "position_lwm_pnl_usd": round8(self.state.position_lwm_pnl_usd),
            "pipeline_check_count": self.state.pipeline_check_count,
            "pipeline_approval_count": self.state.pipeline_approval_count,
            "last_pipeline_check_utc": self.state.last_pipeline_check_utc,
            "last_regime": self.state.last_regime,
            "last_rejection_reasons": self.state.last_rejection_reasons,
            "halt_reason": self.state.halt_reason,
            "paper_only": PAPER_ONLY,
            "public_data_only": PUBLIC_DATA_ONLY,
            "api_key_required": False,
            "api_key_used": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": REAL_ORDER_SUBMITTED,
            "live_trading": LIVE_TRADING,
            "dashboard_status": "LIVE_DASHBOARD_READY",
        }
        write_json(LATEST_STATUS_PATH, payload)
        write_json(DASHBOARD_LATEST_PATH, payload)

    def _write_daily_report(self) -> None:
        report = {
            "version": VERSION,
            "timestamp_utc": utc_now(),
            "session_date": self.state.session_date,
            "virtual_capital_usd": VIRTUAL_CAPITAL_USD,
            "session_pnl_usd": round8(self.state.session_pnl_usd),
            "session_trade_count": self.state.session_trade_count,
            "session_win_count": self.state.session_win_count,
            "session_loss_count": self.state.session_loss_count,
            "consecutive_losses": self.state.consecutive_losses,
            "paper_only": PAPER_ONLY,
            "real_order_submitted": REAL_ORDER_SUBMITTED,
            "live_trading": LIVE_TRADING,
        }
        write_json(DAILY_REPORT_PATH, report)

    def _write_source_of_truth(self) -> None:
        write_json(SOURCE_OF_TRUTH_PATH, {
            "version": VERSION,
            "step_name": STEP_NAME,
            "runtime_type": "CONTINUOUS_PUBLIC_PAPER_RUNNER_24_7",
            "virtual_capital_usd": VIRTUAL_CAPITAL_USD,
            "pipeline_source": "r60.15 HF3 fresh pre-entry pipeline",
            "observation_source": "r60.17 internal bound paper position manager",
            "dashboard_latest_path": str(DASHBOARD_LATEST_PATH),
            "session_ledger_path": str(SESSION_LEDGER_PATH),
            "trade_ledger_path": str(TRADE_LEDGER_PATH),
            "paper_only": PAPER_ONLY,
            "public_data_only": PUBLIC_DATA_ONLY,
            "no_r60_14_direct_run": True,
            "api_key_required": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "real_order_submitted": REAL_ORDER_SUBMITTED,
            "live_trading": LIVE_TRADING,
        })

    def _load_or_create_state(self) -> RunnerState:
        today = utc_today()
        if RUNNER_STATE_PATH.exists():
            try:
                raw = read_json(RUNNER_STATE_PATH)
                state = RunnerState(**raw)
                if state.session_date != today:
                    return self._new_session(today)
                return state
            except Exception:
                return self._new_session(today)
        return self._new_session(today)

    def _new_session(self, date: str) -> RunnerState:
        return RunnerState(session_date=date, session_start_utc=utc_now(), runner_status="ACTIVE")

    def _save_state(self) -> None:
        write_json(RUNNER_STATE_PATH, asdict(self.state))
        self._write_dashboard()
        self._write_daily_report()

    def _sleep(self, seconds: float) -> None:
        if self.no_sleep:
            return
        if seconds > 0:
            time.sleep(seconds)

    def _log(self, message: str) -> None:
        if self.progress:
            print(f"[{utc_now()}] {message}", flush=True)


def reset_state() -> None:
    for path in [
        RUNNER_STATE_PATH,
        LATEST_STATUS_PATH,
        DASHBOARD_LATEST_PATH,
        DAILY_REPORT_PATH,
    ]:
        try:
            path.unlink()
        except FileNotFoundError:
            pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--reset-state", action="store_true")
    parser.add_argument("--allow-public-network", action="store_true")
    parser.add_argument("--max-cycles", type=int, default=None)
    parser.add_argument("--no-sleep", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.reset_state:
        reset_state()
        print("r60.17 state reset")
        return

    runner = InstitutionalContinuousRunner(
        progress=args.progress,
        allow_public_network=args.allow_public_network,
        no_sleep=args.no_sleep,
    )
    if args.max_cycles is not None:
        report = runner.run_for_cycles(max_cycles=max(0, args.max_cycles))
        if args.progress:
            print(json.dumps(report, indent=2, sort_keys=True), flush=True)
        return
    runner.run_forever()


if __name__ == "__main__":
    main()
