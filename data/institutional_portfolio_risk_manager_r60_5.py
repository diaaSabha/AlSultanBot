from __future__ import annotations

"""
r60.5 — Portfolio Risk Manager v2 / Correlation + Budget + Exposure Guard
No Runtime / No Orders
"""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.60-r60.5"
STEP_NAME = "Portfolio Risk Manager v2 / Correlation + Budget + Exposure Guard"

R60_ROOT = Path("memory/institutional_runner_v2")
MARKET_SNAPSHOT_PATH = R60_ROOT / "r60_1_market_snapshot_latest.json"
REGIME_SNAPSHOT_PATH = R60_ROOT / "r60_2_regime_snapshot_latest.json"
SIGNAL_SCORES_PATH = R60_ROOT / "r60_3_signal_scores_latest.json"
ENTRY_GATE_PATH = R60_ROOT / "r60_4_entry_gate_latest.json"
PORTFOLIO_RISK_JSON_PATH = R60_ROOT / "r60_5_portfolio_risk_latest.json"
PORTFOLIO_RISK_CSV_PATH = R60_ROOT / "r60_5_portfolio_risk_latest.csv"
PORTFOLIO_RISK_HISTORY_CSV_PATH = R60_ROOT / "r60_5_portfolio_risk_history.csv"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_5_source_of_truth.json"

REFERENCE_ACCOUNT_SIZE_USD = 500.0
MAX_OPEN_POSITIONS = 2
MAX_CORRELATED_LONG_POSITIONS = 1
MAX_SYMBOL_EXPOSURE_FRACTION = 0.35
MAX_PORTFOLIO_HEAT_FRACTION = 0.06
MAX_EDGE_BUDGET_FRACTION = {
    "EXTREME_BULL": {"TREND_BULL_LONG": 0.60, "VOLATILITY_PULLBACK": 0.30, "FUNDING_SHORT": 0.00},
    "BULL": {"TREND_BULL_LONG": 0.40, "VOLATILITY_PULLBACK": 0.30, "FUNDING_SHORT": 0.10},
    "SIDEWAYS": {"TREND_BULL_LONG": 0.00, "VOLATILITY_PULLBACK": 0.10, "FUNDING_SHORT": 0.40},
    "HIGH_VOLATILITY": {"TREND_BULL_LONG": 0.15, "VOLATILITY_PULLBACK": 0.15, "FUNDING_SHORT": 0.10},
    "BEAR": {"TREND_BULL_LONG": 0.00, "VOLATILITY_PULLBACK": 0.00, "FUNDING_SHORT": 0.30},
    "EXTREME_BEAR": {"TREND_BULL_LONG": 0.00, "VOLATILITY_PULLBACK": 0.00, "FUNDING_SHORT": 0.20},
}
CORRELATION_GROUPS = {"BTC_BETA_LONG_BASKET": {"BTCUSDT", "BNBUSDT", "SOLUSDT", "ETHUSDT"}}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def governance_locks() -> Dict[str, object]:
    return {
        "public_data_only": True, "paper_only": True,
        "api_key_required": False, "api_key_used": False, "real_credentials_loaded": False,
        "private_endpoint_used": False, "signed_request_used": False, "account_endpoint_used": False,
        "order_endpoint_used": False, "withdrawal_endpoint_used": False,
        "paper_order_request_created": False, "paper_position_created": False,
        "real_order_request_created": False, "real_order_submitted": False, "live_trading": False,
        "budget_expansion_allowed_now": False, "leverage_enabled": False, "runtime_publish_allowed": False,
        "runner_execution_started": False, "paper_runtime_started": False, "r60_runtime_start_allowed": False,
        "network_used": False,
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


def _indicator(row: dict, key: str, default: float = 0.0) -> float:
    return _f((row.get("indicator_snapshot") or {}).get(key), default)


def estimate_pair_correlation(a: dict, b: dict) -> float:
    """Conservative review-only correlation guard. r60.5-r1 can replace with rolling close-return correlation."""
    if a.get("direction") != b.get("direction"):
        return 0.20
    symbols = {a.get("symbol"), b.get("symbol")}
    if symbols <= CORRELATION_GROUPS["BTC_BETA_LONG_BASKET"] and a.get("direction") == "LONG":
        return 0.90
    a_vec = [_indicator(a, "return_1m_window_percent"), _indicator(a, "return_5m_window_percent"), _indicator(a, "return_15m_window_percent"), _indicator(a, "return_1h_window_percent")]
    b_vec = [_indicator(b, "return_1m_window_percent"), _indicator(b, "return_5m_window_percent"), _indicator(b, "return_15m_window_percent"), _indicator(b, "return_1h_window_percent")]
    mean_a = sum(a_vec) / len(a_vec); mean_b = sum(b_vec) / len(b_vec)
    cov = sum((x - mean_a) * (y - mean_b) for x, y in zip(a_vec, b_vec)) / len(a_vec)
    var_a = sum((x - mean_a) ** 2 for x in a_vec) / len(a_vec)
    var_b = sum((y - mean_b) ** 2 for y in b_vec) / len(b_vec)
    if var_a <= 0 or var_b <= 0:
        return 0.0
    return max(-1.0, min(1.0, cov / ((var_a ** 0.5) * (var_b ** 0.5))))


def estimate_position_risk_fraction(row: dict) -> float:
    natr_1h = _indicator(row, "natr_1h_percent", 1.0)
    stop_distance_fraction = max(0.0025, min(0.08, (natr_1h * 1.5) / 100.0))
    return stop_distance_fraction


def regime_edge_budget_fraction(regime: str, edge_type: str) -> float:
    return MAX_EDGE_BUDGET_FRACTION.get(regime, {}).get(edge_type, 0.0)


def proposed_allocation_fraction(row: dict, regime: str) -> float:
    edge_budget = regime_edge_budget_fraction(regime, row.get("edge_type"))
    if edge_budget <= 0:
        return 0.0
    gate_score = _f(row.get("entry_gate_score"), 0.0)
    signal_score = _f(row.get("signal_score"), 0.0)
    quality_scalar = max(0.0, min(1.0, (gate_score / 100.0) * 0.70 + (signal_score / 10.0) * 0.30))
    return min(edge_budget * 0.20 * quality_scalar, MAX_SYMBOL_EXPOSURE_FRACTION)


def evaluate_portfolio_candidates(entry_gate: dict, regime: dict) -> List[dict]:
    resolved_regime = regime.get("resolved_regime", entry_gate.get("resolved_regime", "UNKNOWN"))
    approved = [row for row in entry_gate.get("entry_gate_results", []) if row.get("entry_approved_review_only") is True]
    ranked = sorted(approved, key=lambda x: (_f(x.get("entry_gate_score")), _f(x.get("signal_score"))), reverse=True)
    accepted, results = [], []
    portfolio_heat = 0.0
    edge_budget_used: Dict[str, float] = {}
    for row in ranked:
        hard_blocks, pass_codes = [], []
        edge_type = row.get("edge_type"); direction = row.get("direction")
        allocation_fraction = proposed_allocation_fraction(row, resolved_regime)
        position_risk_fraction = estimate_position_risk_fraction(row)
        risk_heat = allocation_fraction * position_risk_fraction
        if allocation_fraction <= 0: hard_blocks.append("REGIME_EDGE_BUDGET_ZERO")
        else: pass_codes.append("REGIME_EDGE_BUDGET_AVAILABLE")
        if allocation_fraction > MAX_SYMBOL_EXPOSURE_FRACTION: hard_blocks.append("SYMBOL_EXPOSURE_LIMIT_EXCEEDED")
        else: pass_codes.append("SYMBOL_EXPOSURE_LIMIT_PASSED")
        if len(accepted) >= MAX_OPEN_POSITIONS: hard_blocks.append("MAX_OPEN_POSITIONS_LIMIT_REACHED")
        else: pass_codes.append("MAX_OPEN_POSITIONS_PASSED")
        if portfolio_heat + risk_heat > MAX_PORTFOLIO_HEAT_FRACTION: hard_blocks.append("PORTFOLIO_HEAT_LIMIT_EXCEEDED")
        else: pass_codes.append("PORTFOLIO_HEAT_LIMIT_PASSED")
        current_edge_used = edge_budget_used.get(edge_type, 0.0)
        max_edge_budget = regime_edge_budget_fraction(resolved_regime, edge_type)
        if current_edge_used + allocation_fraction > max_edge_budget: hard_blocks.append("EDGE_BUDGET_LIMIT_EXCEEDED")
        else: pass_codes.append("EDGE_BUDGET_LIMIT_PASSED")
        correlated_long_count = 0; max_pair_corr = 0.0
        for acc in accepted:
            corr = estimate_pair_correlation(row, acc)
            max_pair_corr = max(max_pair_corr, abs(corr))
            if direction == "LONG" and acc.get("direction") == "LONG" and abs(corr) >= 0.80:
                correlated_long_count += 1
        if direction == "LONG" and correlated_long_count >= MAX_CORRELATED_LONG_POSITIONS:
            hard_blocks.append("CORRELATED_LONG_BASKET_LIMIT_EXCEEDED")
        else:
            pass_codes.append("CORRELATION_GUARD_PASSED")
        portfolio_approved = len(hard_blocks) == 0
        out = dict(row)
        out.update({
            "portfolio_risk_executed": True,
            "portfolio_approved_review_only": portfolio_approved,
            "portfolio_decision": "PORTFOLIO_APPROVED_REVIEW_ONLY" if portfolio_approved else "PORTFOLIO_BLOCKED_REVIEW_ONLY",
            "portfolio_pass_codes": pass_codes,
            "portfolio_hard_block_codes": hard_blocks,
            "proposed_allocation_fraction": round(allocation_fraction, 8) if portfolio_approved else 0.0,
            "proposed_allocation_usd": round(allocation_fraction * REFERENCE_ACCOUNT_SIZE_USD, 6) if portfolio_approved else 0.0,
            "estimated_position_risk_fraction": round(position_risk_fraction, 8),
            "estimated_portfolio_heat_add": round(risk_heat, 8) if portfolio_approved else 0.0,
            "max_pair_correlation_vs_accepted": round(max_pair_corr, 6),
            "reference_account_size_usd": REFERENCE_ACCOUNT_SIZE_USD,
            "paper_position_created": False, "paper_order_request_created": False,
            "real_order_request_created": False, "real_order_submitted": False, "live_trading": False,
        })
        results.append(out)
        if portfolio_approved:
            accepted.append(out)
            portfolio_heat += risk_heat
            edge_budget_used[edge_type] = edge_budget_used.get(edge_type, 0.0) + allocation_fraction
    return results


def build_portfolio_risk() -> Dict[str, object]:
    market = _read_json(MARKET_SNAPSHOT_PATH)
    regime = _read_json(REGIME_SNAPSHOT_PATH)
    signals = _read_json(SIGNAL_SCORES_PATH)
    entry_gate = _read_json(ENTRY_GATE_PATH)
    blockers = []
    if not market: blockers.append("SOURCE_R60_1_MARKET_SNAPSHOT_MISSING")
    if not market.get("r60_1_passed"): blockers.append("SOURCE_R60_1_NOT_PASSED")
    if not regime: blockers.append("SOURCE_R60_2_REGIME_SNAPSHOT_MISSING")
    if not regime.get("r60_2_passed"): blockers.append("SOURCE_R60_2_NOT_PASSED")
    if not signals: blockers.append("SOURCE_R60_3_SIGNAL_SCORES_MISSING")
    if not signals.get("r60_3_passed"): blockers.append("SOURCE_R60_3_NOT_PASSED")
    if not entry_gate: blockers.append("SOURCE_R60_4_ENTRY_GATE_MISSING")
    if not entry_gate.get("r60_4_passed"): blockers.append("SOURCE_R60_4_NOT_PASSED")
    portfolio_notes: List[str] = []
    portfolio_results: List[dict] = []
    if not blockers:
        if int(entry_gate.get("entry_approved_review_only_count", 0) or 0) == 0:
            portfolio_notes.append("NO_APPROVED_ENTRIES_FOR_PORTFOLIO_RISK")
        portfolio_results = evaluate_portfolio_candidates(entry_gate, regime)
    approved_count = sum(1 for x in portfolio_results if x.get("portfolio_approved_review_only"))
    blocked_count = sum(1 for x in portfolio_results if not x.get("portfolio_approved_review_only"))
    total_allocation_fraction = sum(_f(x.get("proposed_allocation_fraction")) for x in portfolio_results if x.get("portfolio_approved_review_only"))
    total_allocation_usd = sum(_f(x.get("proposed_allocation_usd")) for x in portfolio_results if x.get("portfolio_approved_review_only"))
    total_heat = sum(_f(x.get("estimated_portfolio_heat_add")) for x in portfolio_results if x.get("portfolio_approved_review_only"))
    top = None
    approved = [x for x in portfolio_results if x.get("portfolio_approved_review_only")]
    if approved:
        top = sorted(approved, key=lambda x: (_f(x.get("entry_gate_score")), _f(x.get("signal_score"))), reverse=True)[0]
    resolved_regime = regime.get("resolved_regime", entry_gate.get("resolved_regime", "UNKNOWN"))
    return {
        "step_name": STEP_NAME, "version": VERSION, "timestamp_utc": utc_now(),
        "source_r60_1_market_snapshot_loaded": bool(market), "source_r60_1_passed": bool(market.get("r60_1_passed")),
        "source_r60_2_regime_snapshot_loaded": bool(regime), "source_r60_2_passed": bool(regime.get("r60_2_passed")),
        "source_r60_3_signal_scores_loaded": bool(signals), "source_r60_3_passed": bool(signals.get("r60_3_passed")),
        "source_r60_4_entry_gate_loaded": bool(entry_gate), "source_r60_4_passed": bool(entry_gate.get("r60_4_passed")),
        "resolved_regime": resolved_regime, "regime_confidence": regime.get("regime_confidence", entry_gate.get("regime_confidence")),
        "portfolio_risk_status": "PORTFOLIO_RISK_MANAGER_V2_COMPLETED",
        "portfolio_risk_decision": "PORTFOLIO_RISK_MANAGER_V2_READY_FOR_R60_6_POSITION_MANAGER_NO_RUNTIME",
        "entry_approved_review_only_count": int(entry_gate.get("entry_approved_review_only_count", 0) or 0),
        "portfolio_candidate_count": len(portfolio_results),
        "portfolio_approved_review_only_count": approved_count,
        "portfolio_blocked_review_only_count": blocked_count,
        "top_portfolio_candidate": top,
        "portfolio_results": portfolio_results,
        "portfolio_notes": portfolio_notes,
        "reference_account_size_usd": REFERENCE_ACCOUNT_SIZE_USD,
        "max_open_positions": MAX_OPEN_POSITIONS,
        "max_correlated_long_positions": MAX_CORRELATED_LONG_POSITIONS,
        "max_symbol_exposure_fraction": MAX_SYMBOL_EXPOSURE_FRACTION,
        "max_portfolio_heat_fraction": MAX_PORTFOLIO_HEAT_FRACTION,
        "total_proposed_allocation_fraction": round(total_allocation_fraction, 8),
        "total_proposed_allocation_usd": round(total_allocation_usd, 6),
        "total_estimated_portfolio_heat": round(total_heat, 8),
        "regime_budget_policy": MAX_EDGE_BUDGET_FRACTION.get(resolved_regime, {}),
        "portfolio_risk_review_only": True,
        "position_manager_executed": False,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "next_step_allowed": "r60.6_POSITION_MANAGER_V2_DYNAMIC_EXIT_CONTRACT_NO_RUNTIME",
        "blocker_summary": blockers,
        "r60_5_passed": len(blockers) == 0,
        **governance_locks(),
    }


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(PORTFOLIO_RISK_JSON_PATH, payload)
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.5 Source of Truth", "version": VERSION, "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2", "official_runtime_status": "PORTFOLIO_RISK_LAYER_ONLY_NO_RUNTIME",
        "portfolio_risk_path": str(PORTFOLIO_RISK_JSON_PATH), "portfolio_risk_csv_path": str(PORTFOLIO_RISK_CSV_PATH),
        "source_entry_gate_path": str(ENTRY_GATE_PATH),
        "next_implementation_step": "r60.6 Position Manager v2 / Dynamic Exit Contract",
        "resolved_regime": payload.get("resolved_regime"),
        "entry_approved_review_only_count": payload.get("entry_approved_review_only_count"),
        "portfolio_approved_review_only_count": payload.get("portfolio_approved_review_only_count"),
        "total_proposed_allocation_usd": payload.get("total_proposed_allocation_usd"),
        "r60_5_passed": payload.get("r60_5_passed"),
        **governance_locks(),
    })
    fields = ["timestamp_utc","edge_id","edge_name","edge_type","symbol","direction","resolved_regime","entry_decision","entry_gate_score","signal_score","signal_tier","portfolio_decision","portfolio_approved_review_only","portfolio_pass_codes","portfolio_hard_block_codes","proposed_allocation_fraction","proposed_allocation_usd","estimated_position_risk_fraction","estimated_portfolio_heat_add","max_pair_correlation_vs_accepted","reference_account_size_usd"]
    with PORTFOLIO_RISK_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader()
        for row in payload.get("portfolio_results", []):
            writer.writerow({
                "timestamp_utc": payload.get("timestamp_utc"), "edge_id": row.get("edge_id"), "edge_name": row.get("edge_name"),
                "edge_type": row.get("edge_type"), "symbol": row.get("symbol"), "direction": row.get("direction"),
                "resolved_regime": payload.get("resolved_regime"), "entry_decision": row.get("entry_decision"),
                "entry_gate_score": row.get("entry_gate_score"), "signal_score": row.get("signal_score"), "signal_tier": row.get("signal_tier"),
                "portfolio_decision": row.get("portfolio_decision"), "portfolio_approved_review_only": row.get("portfolio_approved_review_only"),
                "portfolio_pass_codes": "|".join(row.get("portfolio_pass_codes", [])), "portfolio_hard_block_codes": "|".join(row.get("portfolio_hard_block_codes", [])),
                "proposed_allocation_fraction": row.get("proposed_allocation_fraction"), "proposed_allocation_usd": row.get("proposed_allocation_usd"),
                "estimated_position_risk_fraction": row.get("estimated_position_risk_fraction"), "estimated_portfolio_heat_add": row.get("estimated_portfolio_heat_add"),
                "max_pair_correlation_vs_accepted": row.get("max_pair_correlation_vs_accepted"), "reference_account_size_usd": row.get("reference_account_size_usd"),
            })
    hist_exists = PORTFOLIO_RISK_HISTORY_CSV_PATH.exists()
    with PORTFOLIO_RISK_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields_hist = ["timestamp_utc","resolved_regime","entry_approved_review_only_count","portfolio_candidate_count","portfolio_approved_review_only_count","portfolio_blocked_review_only_count","total_proposed_allocation_usd","total_estimated_portfolio_heat","portfolio_notes","r60_5_passed"]
        writer = csv.DictWriter(f, fieldnames=fields_hist)
        if not hist_exists: writer.writeheader()
        writer.writerow({
            "timestamp_utc": payload.get("timestamp_utc"), "resolved_regime": payload.get("resolved_regime"),
            "entry_approved_review_only_count": payload.get("entry_approved_review_only_count"), "portfolio_candidate_count": payload.get("portfolio_candidate_count"),
            "portfolio_approved_review_only_count": payload.get("portfolio_approved_review_only_count"), "portfolio_blocked_review_only_count": payload.get("portfolio_blocked_review_only_count"),
            "total_proposed_allocation_usd": payload.get("total_proposed_allocation_usd"), "total_estimated_portfolio_heat": payload.get("total_estimated_portfolio_heat"),
            "portfolio_notes": "|".join(payload.get("portfolio_notes", [])), "r60_5_passed": payload.get("r60_5_passed"),
        })


def run_portfolio_risk_manager(overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    payload = build_portfolio_risk(); write_outputs(payload)
    if progress:
        print(f"r60.5 resolved_regime={payload['resolved_regime']} entry_approved={payload['entry_approved_review_only_count']} portfolio_approved={payload['portfolio_approved_review_only_count']} allocation_usd={payload['total_proposed_allocation_usd']}", flush=True)
        if payload.get("portfolio_notes"): print(f"r60.5 portfolio_notes={payload['portfolio_notes']}", flush=True)
        for row in payload.get("portfolio_results", []):
            print(f"r60.5 {row['symbol']} {row['edge_type']} decision={row['portfolio_decision']} alloc_usd={row['proposed_allocation_usd']} blocks={row['portfolio_hard_block_codes']}", flush=True)
        print(f"r60.5 next_step_allowed={payload['next_step_allowed']}", flush=True)
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser(); p.add_argument("--overwrite", action="store_true"); p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv); payload = run_portfolio_risk_manager(args.overwrite, args.progress)
    for key in ["portfolio_risk_status","portfolio_risk_decision","version","source_r60_1_market_snapshot_loaded","source_r60_1_passed","source_r60_2_regime_snapshot_loaded","source_r60_2_passed","source_r60_3_signal_scores_loaded","source_r60_3_passed","source_r60_4_entry_gate_loaded","source_r60_4_passed","resolved_regime","regime_confidence","entry_approved_review_only_count","portfolio_candidate_count","portfolio_approved_review_only_count","portfolio_blocked_review_only_count","total_proposed_allocation_usd","total_estimated_portfolio_heat","portfolio_risk_review_only","position_manager_executed","dashboard_compatible","dashboard_rebuild_required","runner_execution_started","paper_runtime_started","paper_position_created","paper_order_request_created","real_order_request_created","real_order_submitted","private_endpoint_used","signed_request_used","order_endpoint_used","live_trading","network_used","r60_5_passed","next_step_allowed","blocker_summary"]:
        print(f"{key}={payload[key]}")
    print(f"portfolio_notes={payload.get('portfolio_notes', [])}")
    return 0 if payload.get("r60_5_passed") else 1

if __name__ == "__main__":
    raise SystemExit(main())
