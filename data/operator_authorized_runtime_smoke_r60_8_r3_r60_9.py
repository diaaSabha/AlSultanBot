
from __future__ import annotations

"""
r60.8-r3 + r60.9 — Operator Review + Manual Runtime Smoke Authorization Artifact
+ Controlled Runtime Smoke Start / 5 Live Public Cycles

Paper Observation Only / No Real Orders

Purpose:
- Consume r60.8-r2 controlled smoke review.
- Issue an explicit operator authorization artifact only when requested by CLI.
- Start a bounded 5-cycle public-data paper observation smoke only when manual-start flag is provided.
- Fetch Binance public ticker price only if --allow-public-network is provided.
- Create paper observation rows only, not order requests.
- No auto-start.
- No private endpoints.
- No signed requests.
- No account endpoints.
- No order endpoints.
- No API keys.
- No real orders.
- No live trading.
"""

import argparse
import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List
from urllib.parse import urlencode
from urllib.request import urlopen

VERSION = "0.45.7.60-r60.8-r3-r60.9"
STEP_NAME = "Operator Authorization + Controlled Runtime Smoke 5 Public Cycles"

R60_ROOT = Path("memory/institutional_runner_v2")
SMOKE_R2_PATH = R60_ROOT / "r60_8_r2_controlled_5_cycle_smoke_review_latest.json"
PORTFOLIO_RISK_R1_PATH = R60_ROOT / "r60_5_r1_portfolio_risk_latest.json"
ATR_TIMING_R1_PATH = R60_ROOT / "r60_6_r1_atr_timing_contract_latest.json"

AUTH_JSON_PATH = R60_ROOT / "r60_8_r3_operator_runtime_smoke_authorization_latest.json"
AUTH_HISTORY_CSV_PATH = R60_ROOT / "r60_8_r3_operator_runtime_smoke_authorization_history.csv"

RUNTIME_SMOKE_JSON_PATH = R60_ROOT / "r60_9_controlled_runtime_smoke_5_public_cycles_latest.json"
RUNTIME_SMOKE_CYCLES_CSV_PATH = R60_ROOT / "r60_9_controlled_runtime_smoke_5_public_cycles.csv"
RUNTIME_SMOKE_HISTORY_CSV_PATH = R60_ROOT / "r60_9_controlled_runtime_smoke_history.csv"
DASHBOARD_STATUS_PATH = R60_ROOT / "r60_9_latest_runtime_status_smoke.json"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_8_r3_r60_9_source_of_truth.json"

BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
DEFAULT_CYCLES = 5
DEFAULT_SLEEP_SECONDS = 60
MAX_ALLOWED_CYCLES = 5


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def governance_locks() -> Dict[str, object]:
    return {
        "public_data_only": True,
        "paper_only": True,
        "api_key_required": False,
        "api_key_used": False,
        "real_credentials_loaded": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "withdrawal_endpoint_used": False,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "budget_expansion_allowed_now": False,
        "leverage_enabled": False,
        "runtime_publish_allowed": False,
        "paper_smoke_auto_started": False,
        "auto_start_enabled": False,
        "position_opening_enabled": False,
    }


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, payload: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _f(value, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def public_get(route: str, params: Dict[str, object], timeout: int = 15):
    url = BINANCE_PUBLIC_BASE_URL + route
    if params:
        url += "?" + urlencode(params)
    with urlopen(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_public_price(symbol: str) -> float:
    data = public_get("/api/v3/ticker/price", {"symbol": symbol})
    return float(data["price"])


def build_authorization(
    operator_name: str,
    issue_operator_authorization: bool,
    cycles: int,
    sleep_seconds: int,
    allow_public_network: bool,
) -> Dict[str, object]:
    smoke_r2 = _read_json(SMOKE_R2_PATH)
    portfolio = _read_json(PORTFOLIO_RISK_R1_PATH)
    atr = _read_json(ATR_TIMING_R1_PATH)

    blockers: List[str] = []
    if not smoke_r2:
        blockers.append("SOURCE_R60_8_R2_SMOKE_REVIEW_MISSING")
    if not smoke_r2.get("r60_8_r2_passed"):
        blockers.append("SOURCE_R60_8_R2_NOT_PASSED")
    if not portfolio:
        blockers.append("SOURCE_R60_5_R1_PORTFOLIO_RISK_MISSING")
    if not portfolio.get("r60_5_r1_passed"):
        blockers.append("SOURCE_R60_5_R1_NOT_PASSED")
    if not atr:
        blockers.append("SOURCE_R60_6_R1_ATR_TIMING_MISSING")
    if not atr.get("r60_6_r1_passed"):
        blockers.append("SOURCE_R60_6_R1_NOT_PASSED")
    if not issue_operator_authorization:
        blockers.append("OPERATOR_AUTHORIZATION_FLAG_NOT_PROVIDED")
    if not operator_name.strip():
        blockers.append("OPERATOR_NAME_REQUIRED")
    if cycles != DEFAULT_CYCLES or cycles > MAX_ALLOWED_CYCLES:
        blockers.append("CYCLE_COUNT_MUST_BE_EXACTLY_5")
    if sleep_seconds < 0:
        blockers.append("SLEEP_SECONDS_INVALID")
    if not allow_public_network:
        blockers.append("PUBLIC_NETWORK_PERMISSION_REQUIRED_FOR_LIVE_PUBLIC_SMOKE")

    candidate_symbol = smoke_r2.get("candidate_symbol")
    candidate_edge_type = smoke_r2.get("candidate_edge_type")
    candidate_allocation_usd = smoke_r2.get("candidate_allocation_usd")
    candidate_risk_heat_usd = smoke_r2.get("candidate_risk_heat_usd")
    candidate_atr_policy = smoke_r2.get("candidate_atr_policy_name")
    candidate_min_age = smoke_r2.get("candidate_minimum_age_seconds")

    payload = {
        "step_name": "r60.8-r3 Operator Review + Manual Runtime Smoke Authorization Artifact",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "authorization_status": "OPERATOR_RUNTIME_SMOKE_AUTHORIZATION_ISSUED" if not blockers else "OPERATOR_RUNTIME_SMOKE_AUTHORIZATION_HELD",
        "authorization_decision": "MANUAL_RUNTIME_SMOKE_AUTHORIZED_FOR_R60_9_5_PUBLIC_CYCLES" if not blockers else "AUTHORIZATION_HELD_FOR_REPAIR",
        "operator_name": operator_name,
        "operator_authorization_flag_provided": bool(issue_operator_authorization),
        "operator_authorization_granted": len(blockers) == 0,
        "manual_start_required": True,
        "auto_start_enabled": False,
        "manual_start_allowed_now": len(blockers) == 0,
        "source_r60_8_r2_smoke_review_loaded": bool(smoke_r2),
        "source_r60_8_r2_passed": bool(smoke_r2.get("r60_8_r2_passed")),
        "source_r60_5_r1_portfolio_risk_loaded": bool(portfolio),
        "source_r60_5_r1_passed": bool(portfolio.get("r60_5_r1_passed")),
        "source_r60_6_r1_atr_timing_loaded": bool(atr),
        "source_r60_6_r1_passed": bool(atr.get("r60_6_r1_passed")),
        "candidate_symbol": candidate_symbol,
        "candidate_edge_type": candidate_edge_type,
        "candidate_direction": smoke_r2.get("candidate_direction"),
        "candidate_allocation_usd": candidate_allocation_usd,
        "candidate_risk_heat_usd": candidate_risk_heat_usd,
        "candidate_atr_policy_name": candidate_atr_policy,
        "candidate_minimum_age_seconds": candidate_min_age,
        "configured_cycles": cycles,
        "configured_sleep_seconds": sleep_seconds,
        "public_network_permission_recorded": bool(allow_public_network),
        "runtime_smoke_scope": "PAPER_OBSERVATION_ONLY_NO_ORDERS",
        "paper_observation_allowed": len(blockers) == 0,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "next_step_allowed": "r60.9_CONTROLLED_RUNTIME_SMOKE_5_PUBLIC_CYCLES_IF_MANUAL_START_FLAG_PROVIDED",
        "blocker_summary": blockers,
        "r60_8_r3_passed": len(blockers) == 0,
        **governance_locks(),
    }
    payload["network_used"] = False
    payload["runner_execution_started"] = False
    payload["paper_runtime_started"] = False
    return payload


def compute_pnl(direction: str, entry_price: float, current_price: float, allocation_usd: float) -> Dict[str, float]:
    if entry_price <= 0 or allocation_usd <= 0:
        return {"pnl_usd": 0.0, "return_percent": 0.0}
    raw_return = (current_price - entry_price) / entry_price
    if direction == "SHORT":
        raw_return = -raw_return
    pnl = allocation_usd * raw_return
    return {"pnl_usd": round(pnl, 8), "return_percent": round(raw_return * 100.0, 8)}


def run_runtime_smoke(
    authorization: Dict[str, object],
    manual_start_smoke: bool,
    allow_public_network: bool,
    cycles: int,
    sleep_seconds: int,
    progress: bool = False,
) -> Dict[str, object]:
    blockers: List[str] = []
    if not authorization.get("r60_8_r3_passed"):
        blockers.append("OPERATOR_AUTHORIZATION_NOT_PASSED")
    if not manual_start_smoke:
        blockers.append("MANUAL_START_SMOKE_FLAG_NOT_PROVIDED")
    if not allow_public_network:
        blockers.append("PUBLIC_NETWORK_NOT_ALLOWED")
    if cycles != DEFAULT_CYCLES or cycles > MAX_ALLOWED_CYCLES:
        blockers.append("CYCLE_COUNT_MUST_BE_EXACTLY_5")

    symbol = authorization.get("candidate_symbol")
    direction = authorization.get("candidate_direction")
    allocation = _f(authorization.get("candidate_allocation_usd"), 0.0)
    risk_heat = _f(authorization.get("candidate_risk_heat_usd"), 0.0)

    cycle_rows: List[Dict[str, object]] = []
    fetch_failure_count = 0
    entry_price = None

    if not blockers:
        for idx in range(1, cycles + 1):
            price = None
            cycle_blockers: List[str] = []
            try:
                price = fetch_public_price(symbol)
                if entry_price is None:
                    entry_price = price
            except Exception as exc:
                fetch_failure_count += 1
                cycle_blockers.append(f"PUBLIC_PRICE_FETCH_FAILED:{exc}")

            pnl = compute_pnl(direction, entry_price or 0.0, price or 0.0, allocation)
            row = {
                "cycle_index": idx,
                "cycle_timestamp_utc": utc_now(),
                "cycle_status": "PUBLIC_PAPER_OBSERVATION_CYCLE_COMPLETED" if not cycle_blockers else "PUBLIC_PAPER_OBSERVATION_CYCLE_FETCH_FAILED",
                "symbol": symbol,
                "edge_type": authorization.get("candidate_edge_type"),
                "direction": direction,
                "public_price": price,
                "paper_entry_reference_price": entry_price,
                "allocation_usd": allocation,
                "risk_heat_usd": risk_heat,
                "unrealized_pnl_usd": pnl["pnl_usd"],
                "unrealized_return_percent": pnl["return_percent"],
                "paper_observation_created": not cycle_blockers,
                "paper_position_created": False,
                "paper_order_request_created": False,
                "real_order_submitted": False,
                "private_endpoint_used": False,
                "signed_request_used": False,
                "order_endpoint_used": False,
                "cycle_blockers": cycle_blockers,
            }
            cycle_rows.append(row)
            if progress:
                print(f"r60.9 cycle={idx}/{cycles} symbol={symbol} price={price} pnl_usd={pnl['pnl_usd']} blockers={cycle_blockers}", flush=True)
            if idx < cycles and sleep_seconds > 0:
                time.sleep(sleep_seconds)

    successful_cycles = sum(1 for r in cycle_rows if r.get("cycle_status") == "PUBLIC_PAPER_OBSERVATION_CYCLE_COMPLETED")
    if fetch_failure_count > 0:
        blockers.append("ONE_OR_MORE_PUBLIC_PRICE_FETCH_FAILURES")
    if not blockers and successful_cycles != cycles:
        blockers.append("SUCCESSFUL_CYCLE_COUNT_MISMATCH")

    final_pnl = cycle_rows[-1]["unrealized_pnl_usd"] if cycle_rows else 0.0
    final_return = cycle_rows[-1]["unrealized_return_percent"] if cycle_rows else 0.0

    payload = {
        "step_name": "r60.9 Controlled Runtime Smoke Start / 5 Live Public Cycles",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "runtime_smoke_status": "CONTROLLED_RUNTIME_SMOKE_5_PUBLIC_CYCLES_COMPLETED" if not blockers else "CONTROLLED_RUNTIME_SMOKE_5_PUBLIC_CYCLES_HELD",
        "runtime_smoke_decision": "RUNTIME_SMOKE_COMPLETED_READY_FOR_OPERATOR_REVIEW_NO_AUTO_EXPANSION" if not blockers else "RUNTIME_SMOKE_HELD_FOR_REPAIR",
        "authorization_loaded": bool(authorization),
        "authorization_passed": bool(authorization.get("r60_8_r3_passed")),
        "manual_start_smoke_flag_provided": bool(manual_start_smoke),
        "auto_start_enabled": False,
        "manual_start_executed": bool(manual_start_smoke and authorization.get("r60_8_r3_passed") and allow_public_network and cycles == DEFAULT_CYCLES),
        "configured_cycles": cycles,
        "successful_cycle_count": successful_cycles,
        "fetch_failure_count": fetch_failure_count,
        "candidate_symbol": symbol,
        "candidate_edge_type": authorization.get("candidate_edge_type"),
        "candidate_direction": direction,
        "candidate_allocation_usd": allocation,
        "candidate_risk_heat_usd": risk_heat,
        "candidate_atr_policy_name": authorization.get("candidate_atr_policy_name"),
        "candidate_minimum_age_seconds": authorization.get("candidate_minimum_age_seconds"),
        "cycle_rows": cycle_rows,
        "final_unrealized_pnl_usd": final_pnl,
        "final_unrealized_return_percent": final_return,
        "paper_observation_only": True,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "runner_execution_started": bool(cycle_rows),
        "paper_runtime_started": bool(cycle_rows),
        "network_used": bool(cycle_rows),
        "public_network_permission_recorded": bool(allow_public_network),
        "next_step_allowed": "OPERATOR_REVIEW_AFTER_R60_9_SMOKE_NO_AUTO_EXPANSION",
        "blocker_summary": blockers,
        "r60_9_passed": len(blockers) == 0,
        **governance_locks(),
    }
    payload["runner_execution_started"] = bool(cycle_rows)
    payload["paper_runtime_started"] = bool(cycle_rows)
    payload["network_used"] = bool(cycle_rows)
    payload["manual_start_executed"] = bool(payload["manual_start_executed"])
    payload["position_opening_enabled"] = False
    return payload


def dashboard_payload(auth: Dict[str, object], runtime: Dict[str, object]) -> Dict[str, object]:
    return {
        "version": VERSION,
        "mode": "R60_RUNTIME_SMOKE_5_PUBLIC_CYCLES_PAPER_OBSERVATION_ONLY",
        "authorization_status": auth.get("authorization_status"),
        "authorization_decision": auth.get("authorization_decision"),
        "runtime_smoke_status": runtime.get("runtime_smoke_status"),
        "runtime_smoke_decision": runtime.get("runtime_smoke_decision"),
        "candidate_symbol": runtime.get("candidate_symbol") or auth.get("candidate_symbol"),
        "candidate_edge_type": runtime.get("candidate_edge_type") or auth.get("candidate_edge_type"),
        "candidate_allocation_usd": runtime.get("candidate_allocation_usd") or auth.get("candidate_allocation_usd"),
        "candidate_risk_heat_usd": runtime.get("candidate_risk_heat_usd") or auth.get("candidate_risk_heat_usd"),
        "configured_cycles": runtime.get("configured_cycles"),
        "successful_cycle_count": runtime.get("successful_cycle_count"),
        "final_unrealized_pnl_usd": runtime.get("final_unrealized_pnl_usd"),
        "final_unrealized_return_percent": runtime.get("final_unrealized_return_percent"),
        "auto_start_enabled": False,
        "manual_start_executed": runtime.get("manual_start_executed", False),
        "runner_execution_started": runtime.get("runner_execution_started", False),
        "paper_runtime_started": runtime.get("paper_runtime_started", False),
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "r60_8_r3_passed": auth.get("r60_8_r3_passed"),
        "r60_9_passed": runtime.get("r60_9_passed"),
        "blocker_summary": list(auth.get("blocker_summary", [])) + list(runtime.get("blocker_summary", [])),
    }


def write_outputs(auth: Dict[str, object], runtime: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(AUTH_JSON_PATH, auth)
    _write_json(RUNTIME_SMOKE_JSON_PATH, runtime)
    _write_json(DASHBOARD_STATUS_PATH, dashboard_payload(auth, runtime))
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.8-r3 + r60.9 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "CONTROLLED_RUNTIME_SMOKE_PAPER_OBSERVATION_ONLY",
        "authorization_path": str(AUTH_JSON_PATH),
        "runtime_smoke_path": str(RUNTIME_SMOKE_JSON_PATH),
        "runtime_smoke_cycles_csv_path": str(RUNTIME_SMOKE_CYCLES_CSV_PATH),
        "dashboard_status_path": str(DASHBOARD_STATUS_PATH),
        "candidate_symbol": auth.get("candidate_symbol"),
        "candidate_allocation_usd": auth.get("candidate_allocation_usd"),
        "r60_8_r3_passed": auth.get("r60_8_r3_passed"),
        "r60_9_passed": runtime.get("r60_9_passed"),
        "next_implementation_step": "Operator review after r60.9 smoke; no auto expansion",
        **governance_locks(),
        "runner_execution_started": runtime.get("runner_execution_started", False),
        "paper_runtime_started": runtime.get("paper_runtime_started", False),
        "network_used": runtime.get("network_used", False),
    })

    auth_hist_exists = AUTH_HISTORY_CSV_PATH.exists()
    with AUTH_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields = ["timestamp_utc", "operator_name", "authorization_status", "candidate_symbol", "candidate_allocation_usd", "configured_cycles", "manual_start_allowed_now", "r60_8_r3_passed"]
        writer = csv.DictWriter(f, fieldnames=fields)
        if not auth_hist_exists:
            writer.writeheader()
        writer.writerow({
            "timestamp_utc": auth.get("timestamp_utc"),
            "operator_name": auth.get("operator_name"),
            "authorization_status": auth.get("authorization_status"),
            "candidate_symbol": auth.get("candidate_symbol"),
            "candidate_allocation_usd": auth.get("candidate_allocation_usd"),
            "configured_cycles": auth.get("configured_cycles"),
            "manual_start_allowed_now": auth.get("manual_start_allowed_now"),
            "r60_8_r3_passed": auth.get("r60_8_r3_passed"),
        })

    fields = [
        "cycle_index", "cycle_timestamp_utc", "cycle_status", "symbol", "edge_type", "direction",
        "public_price", "paper_entry_reference_price", "allocation_usd", "risk_heat_usd",
        "unrealized_pnl_usd", "unrealized_return_percent", "paper_observation_created",
        "paper_position_created", "paper_order_request_created", "real_order_submitted",
        "private_endpoint_used", "signed_request_used", "order_endpoint_used", "cycle_blockers",
    ]
    with RUNTIME_SMOKE_CYCLES_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in runtime.get("cycle_rows", []):
            out = dict(row)
            out["cycle_blockers"] = "|".join(row.get("cycle_blockers", []))
            writer.writerow(out)

    hist_exists = RUNTIME_SMOKE_HISTORY_CSV_PATH.exists()
    with RUNTIME_SMOKE_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields = ["timestamp_utc", "candidate_symbol", "configured_cycles", "successful_cycle_count", "candidate_allocation_usd", "final_unrealized_pnl_usd", "final_unrealized_return_percent", "manual_start_executed", "r60_9_passed"]
        writer = csv.DictWriter(f, fieldnames=fields)
        if not hist_exists:
            writer.writeheader()
        writer.writerow({
            "timestamp_utc": runtime.get("timestamp_utc"),
            "candidate_symbol": runtime.get("candidate_symbol"),
            "configured_cycles": runtime.get("configured_cycles"),
            "successful_cycle_count": runtime.get("successful_cycle_count"),
            "candidate_allocation_usd": runtime.get("candidate_allocation_usd"),
            "final_unrealized_pnl_usd": runtime.get("final_unrealized_pnl_usd"),
            "final_unrealized_return_percent": runtime.get("final_unrealized_return_percent"),
            "manual_start_executed": runtime.get("manual_start_executed"),
            "r60_9_passed": runtime.get("r60_9_passed"),
        })


def run_authorization_and_smoke(
    operator_name: str,
    issue_operator_authorization: bool,
    manual_start_smoke: bool,
    allow_public_network: bool,
    cycles: int,
    sleep_seconds: int,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, object]:
    auth = build_authorization(
        operator_name=operator_name,
        issue_operator_authorization=issue_operator_authorization,
        cycles=cycles,
        sleep_seconds=sleep_seconds,
        allow_public_network=allow_public_network,
    )
    runtime = run_runtime_smoke(
        authorization=auth,
        manual_start_smoke=manual_start_smoke,
        allow_public_network=allow_public_network,
        cycles=cycles,
        sleep_seconds=sleep_seconds,
        progress=progress,
    )
    write_outputs(auth, runtime)
    combined = {
        "combined_status": "R60_8_R3_R60_9_COMPLETED" if auth.get("r60_8_r3_passed") and runtime.get("r60_9_passed") else "R60_8_R3_R60_9_HELD",
        "combined_decision": "R60_9_SMOKE_COMPLETED_READY_FOR_OPERATOR_REVIEW_NO_AUTO_EXPANSION" if auth.get("r60_8_r3_passed") and runtime.get("r60_9_passed") else "HELD_FOR_REPAIR",
        "version": VERSION,
        "r60_8_r3_passed": auth.get("r60_8_r3_passed"),
        "r60_9_passed": runtime.get("r60_9_passed"),
        "candidate_symbol": auth.get("candidate_symbol"),
        "candidate_allocation_usd": auth.get("candidate_allocation_usd"),
        "successful_cycle_count": runtime.get("successful_cycle_count"),
        "final_unrealized_pnl_usd": runtime.get("final_unrealized_pnl_usd"),
        "auto_start_enabled": False,
        "manual_start_executed": runtime.get("manual_start_executed", False),
        "runner_execution_started": runtime.get("runner_execution_started", False),
        "paper_runtime_started": runtime.get("paper_runtime_started", False),
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": runtime.get("network_used", False),
        "blocker_summary": list(auth.get("blocker_summary", [])) + list(runtime.get("blocker_summary", [])),
        "next_step_allowed": "OPERATOR_REVIEW_AFTER_R60_9_SMOKE_NO_AUTO_EXPANSION",
    }
    if progress:
        print(f"r60.8-r3 authorization_status={auth['authorization_status']}")
        print(f"r60.9 runtime_smoke_status={runtime['runtime_smoke_status']}")
        print(f"r60.9 candidate={runtime.get('candidate_symbol')} successful_cycles={runtime.get('successful_cycle_count')} final_pnl_usd={runtime.get('final_unrealized_pnl_usd')}")
        print(f"r60.9 next_step_allowed={combined['next_step_allowed']}")
    return combined


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    p.add_argument("--operator-name", default="")
    p.add_argument("--issue-operator-authorization", action="store_true")
    p.add_argument("--manual-start-smoke", action="store_true")
    p.add_argument("--allow-public-network", action="store_true")
    p.add_argument("--cycles", type=int, default=DEFAULT_CYCLES)
    p.add_argument("--sleep-seconds", type=int, default=DEFAULT_SLEEP_SECONDS)
    args = p.parse_args(argv)

    payload = run_authorization_and_smoke(
        operator_name=args.operator_name,
        issue_operator_authorization=args.issue_operator_authorization,
        manual_start_smoke=args.manual_start_smoke,
        allow_public_network=args.allow_public_network,
        cycles=args.cycles,
        sleep_seconds=args.sleep_seconds,
        overwrite=args.overwrite,
        progress=args.progress,
    )

    for key in [
        "combined_status",
        "combined_decision",
        "version",
        "r60_8_r3_passed",
        "r60_9_passed",
        "candidate_symbol",
        "candidate_allocation_usd",
        "successful_cycle_count",
        "final_unrealized_pnl_usd",
        "auto_start_enabled",
        "manual_start_executed",
        "runner_execution_started",
        "paper_runtime_started",
        "paper_position_created",
        "paper_order_request_created",
        "real_order_submitted",
        "live_trading",
        "network_used",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_8_r3_passed") and payload.get("r60_9_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
