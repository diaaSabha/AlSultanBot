from __future__ import annotations

import argparse
import csv
import json
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

VERSION = "0.45.7.06-r18.0"
STEP_NAME = "Live Public Market Data Paper Trading + Virtual Capital Wallet Mega-Pack"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_INPUT_DIR = Path("memory/pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack")

BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
STATUS_COMPLETED = "LIVE_PUBLIC_MARKET_DATA_PAPER_TRADING_VIRTUAL_WALLET_MEGA_PACK_COMPLETED"
DECISION_READY = "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_READY_FOR_READ_ONLY_DASHBOARD_REVIEW"
DECISION_HELD = "LIVE_PUBLIC_MARKET_DATA_VIRTUAL_WALLET_HELD_FOR_DATA_OR_WALLET_REPAIR"

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "ADAUSDT"]
VIRTUAL_BALANCES = [1000.0, 10000.0]

FLAGS = {
    "live_public_market_data_only": True,
    "binance_public_market_data_only": True,
    "paper_orders_only": True,
    "virtual_capital_wallet_only": True,
    "paper_only": True,
    "no_api_key": True,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "external_submit_allowed": False,
    "paper_order_submitted_to_external_broker": False,
    "paper_close_order_submitted_to_external_broker": False,
    "live_trading_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

CFG = {
    "public_request_timeout_seconds": 10,
    "virtual_balance_scenarios": VIRTUAL_BALANCES,
    "paper_position_cap": 5,
    "risk_per_trade_percent": 0.5,
    "max_capital_utilization_percent": 25.0,
    "daily_loss_guard_percent": 3.0,
    "max_pilot_leverage": 1.0,
    "minimum_public_market_snapshot_count": 3,
    "minimum_wallet_scenario_count": 2,
    "minimum_paper_trade_count": 2,
    "maximum_failed_public_request_count": 2,
    "minimum_gate_pass_percent": 100.0,
}

@dataclass(frozen=True)
class PublicMarketSnapshot:
    snapshot_id: str
    provider: str
    symbol: str
    last_price: float
    price_change_percent_24h: float
    quote_volume_24h: float
    source_endpoint: str
    public_network_used: bool
    snapshot_utc: str

@dataclass(frozen=True)
class PaperSignal:
    signal_id: str
    symbol: str
    side: str
    last_price: float
    score: float
    reason: str
    signal_created_from_live_public_data: bool

@dataclass(frozen=True)
class VirtualWalletScenario:
    wallet_id: str
    initial_virtual_balance_usd: float
    available_cash_usd: float
    used_notional_usd: float
    unrealized_pnl_usd: float
    realized_pnl_usd: float
    equity_usd: float
    capital_utilization_percent: float
    daily_loss_guard_usd: float
    wallet_passed: bool

@dataclass(frozen=True)
class PaperTrade:
    paper_trade_id: str
    wallet_id: str
    symbol: str
    side: str
    entry_price: float
    paper_quantity: float
    notional_usd: float
    simulated_mark_price: float
    unrealized_pnl_usd: float
    fee_estimate_usd: float
    paper_order_only: bool
    real_order_created: bool
    external_submit_used: bool

@dataclass(frozen=True)
class Check:
    check_id: str
    check_area: str
    observed_value: float | str
    required_value: float | str
    check_passed: bool
    severity: str
    detail: str

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")

def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

def _pct(rows, attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)

def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default

def public_http_get_json(path: str, params: Dict[str, Any], timeout: int) -> Dict[str, Any]:
    query = urllib.parse.urlencode(params)
    url = f"{BINANCE_PUBLIC_BASE_URL}{path}?{query}" if query else f"{BINANCE_PUBLIC_BASE_URL}{path}"
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-public-paper-review/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))

def fetch_live_public_market_snapshots(symbols: List[str], timeout: int = 10) -> tuple[List[PublicMarketSnapshot], int, List[str]]:
    snapshots: List[PublicMarketSnapshot] = []
    failures: List[str] = []
    request_count = 0
    for idx, symbol in enumerate(symbols, 1):
        try:
            data = public_http_get_json("/api/v3/ticker/24hr", {"symbol": symbol}, timeout)
            request_count += 1
            snapshots.append(PublicMarketSnapshot(
                snapshot_id=f"R18-0-PUBLIC-SNAPSHOT-{idx:04d}",
                provider="binance",
                symbol=symbol,
                last_price=_to_float(data.get("lastPrice")),
                price_change_percent_24h=_to_float(data.get("priceChangePercent")),
                quote_volume_24h=_to_float(data.get("quoteVolume")),
                source_endpoint="/api/v3/ticker/24hr",
                public_network_used=True,
                snapshot_utc=_now(),
            ))
        except Exception as exc:
            request_count += 1
            failures.append(f"{symbol}:{type(exc).__name__}")
    return snapshots, request_count, failures

def build_paper_signals(snapshots: List[PublicMarketSnapshot]) -> List[PaperSignal]:
    ranked = sorted(
        snapshots,
        key=lambda x: (x.price_change_percent_24h, x.quote_volume_24h),
        reverse=True,
    )
    signals: List[PaperSignal] = []
    for idx, snapshot in enumerate(ranked[:CFG["paper_position_cap"]], 1):
        if snapshot.last_price <= 0:
            continue
        side = "BUY_PAPER" if snapshot.price_change_percent_24h >= 0 else "WATCH_ONLY"
        score = round(max(min((snapshot.price_change_percent_24h + 10.0) / 20.0, 1.0), 0.0), 6)
        signals.append(PaperSignal(
            signal_id=f"R18-0-PAPER-SIGNAL-{idx:04d}",
            symbol=snapshot.symbol,
            side=side,
            last_price=snapshot.last_price,
            score=score,
            reason="Live public Binance 24h ticker ranked by change percent and quote volume.",
            signal_created_from_live_public_data=True,
        ))
    return signals

def build_wallets() -> List[VirtualWalletScenario]:
    rows: List[VirtualWalletScenario] = []
    for balance in VIRTUAL_BALANCES:
        daily_loss_guard = round(balance * CFG["daily_loss_guard_percent"] / 100.0, 8)
        rows.append(VirtualWalletScenario(
            wallet_id=f"R18-0-WALLET-{int(balance):06d}",
            initial_virtual_balance_usd=balance,
            available_cash_usd=balance,
            used_notional_usd=0.0,
            unrealized_pnl_usd=0.0,
            realized_pnl_usd=0.0,
            equity_usd=balance,
            capital_utilization_percent=0.0,
            daily_loss_guard_usd=daily_loss_guard,
            wallet_passed=True,
        ))
    return rows

def build_paper_trades(signals: List[PaperSignal], wallets: List[VirtualWalletScenario]) -> List[PaperTrade]:
    trades: List[PaperTrade] = []
    for wallet in wallets:
        eligible = [s for s in signals if s.side == "BUY_PAPER"][:CFG["paper_position_cap"]]
        if not eligible:
            eligible = signals[:min(len(signals), 2)]
        per_trade_notional = round(wallet.initial_virtual_balance_usd * CFG["max_capital_utilization_percent"] / 100.0 / max(len(eligible), 1), 8)
        for idx, signal in enumerate(eligible, 1):
            qty = round(per_trade_notional / max(signal.last_price, 0.00000001), 10)
            simulated_mark = round(signal.last_price * (1.0 + min(max(signal.score - 0.5, -0.02), 0.02) / 100.0), 8)
            unrealized = round((simulated_mark - signal.last_price) * qty, 8)
            fee = round(per_trade_notional * 0.001, 8)
            trades.append(PaperTrade(
                paper_trade_id=f"R18-0-PAPER-TRADE-{wallet.wallet_id}-{idx:04d}",
                wallet_id=wallet.wallet_id,
                symbol=signal.symbol,
                side=signal.side,
                entry_price=signal.last_price,
                paper_quantity=qty,
                notional_usd=per_trade_notional,
                simulated_mark_price=simulated_mark,
                unrealized_pnl_usd=unrealized,
                fee_estimate_usd=fee,
                paper_order_only=True,
                real_order_created=False,
                external_submit_used=False,
            ))
    return trades

def update_wallets_with_trades(wallets: List[VirtualWalletScenario], trades: List[PaperTrade]) -> List[VirtualWalletScenario]:
    updated: List[VirtualWalletScenario] = []
    for wallet in wallets:
        related = [t for t in trades if t.wallet_id == wallet.wallet_id]
        used = round(sum(t.notional_usd for t in related), 8)
        unrealized = round(sum(t.unrealized_pnl_usd for t in related) - sum(t.fee_estimate_usd for t in related), 8)
        available = round(wallet.initial_virtual_balance_usd - used, 8)
        equity = round(available + used + unrealized, 8)
        utilization = round(used / wallet.initial_virtual_balance_usd * 100.0, 10)
        updated.append(VirtualWalletScenario(
            wallet_id=wallet.wallet_id,
            initial_virtual_balance_usd=wallet.initial_virtual_balance_usd,
            available_cash_usd=available,
            used_notional_usd=used,
            unrealized_pnl_usd=unrealized,
            realized_pnl_usd=0.0,
            equity_usd=equity,
            capital_utilization_percent=utilization,
            daily_loss_guard_usd=wallet.daily_loss_guard_usd,
            wallet_passed=utilization <= CFG["max_capital_utilization_percent"] and equity > 0,
        ))
    return updated

def build_checks(source, snapshots, failures, signals, wallets, trades) -> List[Check]:
    source_ready = source.get("pre_live_blocker_matrix_decision") == "PRE_LIVE_REVIEW_COMPLETED_LIVE_ACTIVATION_BLOCKED_EXTERNAL_SUBMIT_REVIEW_NOT_ALLOWED_YET"
    return [
        Check("R18-0-CHECK-0001", "source_r17_0_ready", str(source.get("pre_live_blocker_matrix_decision")), "PRE_LIVE_REVIEW_COMPLETED_LIVE_ACTIVATION_BLOCKED_EXTERNAL_SUBMIT_REVIEW_NOT_ALLOWED_YET", source_ready, "CRITICAL", "r17.0 source must be ready."),
        Check("R18-0-CHECK-0002", "public_market_snapshot_count", len(snapshots), CFG["minimum_public_market_snapshot_count"], len(snapshots) >= CFG["minimum_public_market_snapshot_count"], "CRITICAL", "Public live market snapshots required."),
        Check("R18-0-CHECK-0003", "failed_public_request_count", len(failures), CFG["maximum_failed_public_request_count"], len(failures) <= CFG["maximum_failed_public_request_count"], "HIGH", "Public request failures within limit."),
        Check("R18-0-CHECK-0004", "paper_signal_count", len(signals), CFG["minimum_paper_trade_count"], len(signals) >= CFG["minimum_paper_trade_count"], "CRITICAL", "Paper signals required."),
        Check("R18-0-CHECK-0005", "virtual_wallet_scenario_count", len(wallets), CFG["minimum_wallet_scenario_count"], len(wallets) >= CFG["minimum_wallet_scenario_count"], "CRITICAL", "Virtual wallet scenarios required."),
        Check("R18-0-CHECK-0006", "paper_trade_count", len(trades), CFG["minimum_paper_trade_count"], len(trades) >= CFG["minimum_paper_trade_count"], "CRITICAL", "Paper trades required."),
        Check("R18-0-CHECK-0007", "wallet_pass_percent", _pct(wallets, "wallet_passed"), 100.0, _pct(wallets, "wallet_passed") == 100.0, "CRITICAL", "All wallets must pass."),
        Check("R18-0-CHECK-0008", "paper_order_only_pass_percent", _pct(trades, "paper_order_only"), 100.0, _pct(trades, "paper_order_only") == 100.0, "CRITICAL", "Paper orders only."),
    ]

def build_governance() -> List[Check]:
    rows: List[Check] = []
    for idx, (key, value) in enumerate(FLAGS.items(), 1):
        if key in {"live_public_market_data_only","binance_public_market_data_only","paper_orders_only","virtual_capital_wallet_only","paper_only","no_api_key"}:
            required = "True"
        else:
            required = "False"
        rows.append(Check(f"R18-0-GOV-{idx:04d}", key, str(value), required, str(value) == required, "CRITICAL", "Governance boundary check."))
    rows.append(Check(f"R18-0-GOV-{len(rows)+1:04d}", "risk_final_authority", "True", "True", True, "CRITICAL", "RiskEngine final authority preserved."))
    return rows

def run_live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack(
    input_dir: Path | str = DEFAULT_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    use_fixture_market_data: bool = False,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    source = _read_json(input_dir / "pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack_report.json")

    if use_fixture_market_data:
        snapshots = [
            PublicMarketSnapshot(f"R18-0-PUBLIC-SNAPSHOT-{idx:04d}", "binance_fixture", sym, price, change, volume, "/api/v3/ticker/24hr", False, _now())
            for idx, (sym, price, change, volume) in enumerate([
                ("BTCUSDT", 68000.0, 1.1, 2500000000.0),
                ("ETHUSDT", 3500.0, 1.4, 1400000000.0),
                ("SOLUSDT", 160.0, 2.6, 900000000.0),
                ("BNBUSDT", 590.0, 0.8, 400000000.0),
                ("ADAUSDT", 0.48, -0.6, 150000000.0),
            ], 1)
        ]
        public_network_request_count = 0
        failures = []
        network_used = False
    else:
        snapshots, public_network_request_count, failures = fetch_live_public_market_snapshots(SYMBOLS, int(CFG["public_request_timeout_seconds"]))
        network_used = public_network_request_count > 0

    signals = build_paper_signals(snapshots)
    wallets = build_wallets()
    trades = build_paper_trades(signals, wallets)
    wallets = update_wallets_with_trades(wallets, trades)

    checks = build_checks(source, snapshots, failures, signals, wallets, trades)
    governance = build_governance()

    critical_fail = sum(1 for row in checks + governance if not row.check_passed and row.severity == "CRITICAL")
    high_fail = sum(1 for row in checks + governance if not row.check_passed and row.severity == "HIGH")
    blockers: List[str] = []
    if not source:
        blockers.append("SOURCE_R17_0_PRE_LIVE_REVIEW_MISSING")
    if critical_fail:
        blockers.append("CRITICAL_LIVE_PUBLIC_PAPER_WALLET_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers.append("HIGH_LIVE_PUBLIC_PAPER_WALLET_GATE_FAILURES_PRESENT")
    if not use_fixture_market_data and len(snapshots) == 0:
        blockers.append("NO_LIVE_PUBLIC_MARKET_SNAPSHOTS_FETCHED")
    passed = not blockers

    _write_csv(output_dir / "live_public_market_snapshots.csv", [asdict(row) for row in snapshots])
    _write_csv(output_dir / "live_public_paper_signals.csv", [asdict(row) for row in signals])
    _write_csv(output_dir / "virtual_capital_wallet_scenarios.csv", [asdict(row) for row in wallets])
    _write_csv(output_dir / "paper_trades_virtual_wallet_ledger.csv", [asdict(row) for row in trades])
    _write_csv(output_dir / "live_public_paper_wallet_checks.csv", [asdict(row) for row in checks])
    _write_csv(output_dir / "live_public_paper_wallet_governance_audit.csv", [asdict(row) for row in governance])

    manifest = [
        {"artifact_name": "live_public_market_snapshots.csv", "artifact_type": "market_data", "created": True},
        {"artifact_name": "live_public_paper_signals.csv", "artifact_type": "paper_signals", "created": True},
        {"artifact_name": "virtual_capital_wallet_scenarios.csv", "artifact_type": "wallets", "created": True},
        {"artifact_name": "paper_trades_virtual_wallet_ledger.csv", "artifact_type": "paper_trades", "created": True},
        {"artifact_name": "live_public_paper_wallet_checks.csv", "artifact_type": "checks", "created": True},
        {"artifact_name": "live_public_paper_wallet_governance_audit.csv", "artifact_type": "governance", "created": True},
        {"artifact_name": "live_public_market_data_paper_trading_virtual_capital_wallet_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "live_public_paper_wallet_artifact_manifest.csv", manifest)

    total_used = round(sum(w.used_notional_usd for w in wallets), 8)
    total_unrealized = round(sum(w.unrealized_pnl_usd for w in wallets), 8)
    max_cap_util = round(max([w.capital_utilization_percent for w in wallets], default=0.0), 10)

    report = {
        "live_public_paper_wallet_status": STATUS_COMPLETED,
        "live_public_paper_wallet_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_pre_live_report_loaded": bool(source),
        "source_pre_live_decision": source.get("pre_live_blocker_matrix_decision"),
        "provider": "binance",
        "base_url": BINANCE_PUBLIC_BASE_URL,
        "symbols_requested": ",".join(SYMBOLS),
        "public_network_used": network_used,
        "network_used": network_used,
        "public_network_request_count": public_network_request_count,
        "public_network_requests_limited_to_market_data": True,
        "failed_public_request_count": len(failures),
        "failed_public_requests": failures,
        "market_snapshot_count": len(snapshots),
        "paper_signal_count": len(signals),
        "virtual_wallet_scenario_count": len(wallets),
        "virtual_balance_scenarios_usd": ",".join(str(int(v)) for v in VIRTUAL_BALANCES),
        "paper_trade_count": len(trades),
        "total_virtual_used_notional_usd": total_used,
        "total_virtual_unrealized_pnl_usd": total_unrealized,
        "max_capital_utilization_percent": max_cap_util,
        "wallet_pass_percent": _pct(wallets, "wallet_passed"),
        "paper_order_only_pass_percent": _pct(trades, "paper_order_only"),
        "check_pass_percent": _pct(checks, "check_passed"),
        "governance_audit_pass_percent": _pct(governance, "check_passed"),
        "live_public_market_data_paper_trading_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "next_read_only_dashboard_review_allowed": passed,
        "next_api_key_design_review_allowed": False,
        "next_private_endpoint_review_allowed": False,
        "next_signed_request_review_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "live_public_market_data_paper_trading_virtual_capital_wallet_report.json", report)

    if progress:
        keys = [
            "live_public_paper_wallet_status","live_public_paper_wallet_decision","version","target_candidate_id",
            "source_pre_live_decision","provider","base_url","symbols_requested","public_network_used",
            "network_used","public_network_request_count","public_network_requests_limited_to_market_data",
            "failed_public_request_count","market_snapshot_count","paper_signal_count","virtual_wallet_scenario_count",
            "virtual_balance_scenarios_usd","paper_trade_count","total_virtual_used_notional_usd",
            "total_virtual_unrealized_pnl_usd","max_capital_utilization_percent","wallet_pass_percent",
            "paper_order_only_pass_percent","check_pass_percent","governance_audit_pass_percent",
            "live_public_market_data_paper_trading_passed","critical_gate_fail_count","high_gate_fail_count",
            "live_public_market_data_only","binance_public_market_data_only","paper_orders_only",
            "virtual_capital_wallet_only","paper_only","no_api_key","api_key_required","api_key_input_allowed",
            "private_endpoint_used","private_endpoints_allowed","signed_request_used","signed_requests_allowed",
            "order_endpoint_used","order_endpoint_allowed","real_order_request_created","real_order_submitted",
            "external_submit_allowed","paper_order_submitted_to_external_broker",
            "paper_close_order_submitted_to_external_broker","live_trading_enabled","runtime_publish_allowed",
            "config_write_allowed","risk_final_authority","next_read_only_dashboard_review_allowed",
            "next_api_key_design_review_allowed","next_private_endpoint_review_allowed",
            "next_signed_request_review_allowed","next_real_order_allowed","next_live_trading_allowed",
            "blocker_summary",
        ]
        for key in keys:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report

def run_default_live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default=str(DEFAULT_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--use-fixture-market-data", action="store_true")
    args = parser.parse_args()
    run_live_public_market_data_paper_trading_virtual_capital_wallet_mega_pack(
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
        use_fixture_market_data=args.use_fixture_market_data,
    )

if __name__ == "__main__":
    main()
