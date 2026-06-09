
from __future__ import annotations

"""
r60.4-r2 — Adaptive Anti-Chase + True Indicator Entry Refinement

No Runtime / No Orders

Purpose:
- Refine r60.4-r1 entry decisions using true indicators from r60.8-r1.
- Replace fixed anti-chase with NATR-relative anti-chase.
- Use true MACD histogram and EMA stack as entry confirmation.
- Keep true_rsi_14 as final RSI gate.
- Keep rsi_proxy as soft warning only.
- Do NOT overwrite r60.4 or r60.4-r1.
- Do NOT start runtime, open positions, or create orders.
"""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.60-r60.4-r2"
STEP_NAME = "Adaptive Anti-Chase + True Indicator Entry Refinement"

R60_ROOT = Path("memory/institutional_runner_v2")
ENTRY_GATE_R1_PATH = R60_ROOT / "r60_4_r1_entry_gate_latest.json"
TRUE_INDICATOR_PATH = R60_ROOT / "r60_8_r1_true_indicator_snapshot_latest.json"

ENTRY_GATE_R2_JSON_PATH = R60_ROOT / "r60_4_r2_entry_gate_latest.json"
ENTRY_GATE_R2_CSV_PATH = R60_ROOT / "r60_4_r2_entry_gate_latest.csv"
ENTRY_GATE_R2_HISTORY_CSV_PATH = R60_ROOT / "r60_4_r2_entry_gate_history.csv"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_4_r2_source_of_truth.json"

TREND_LONG_TRUE_RSI_HARD_BLOCK = 82.0
PULLBACK_TRUE_RSI_HARD_BLOCK = 85.0
SOFT_CHASE_NATR_MULT = 2.0
HARD_CHASE_NATR_MULT = 3.0
MIN_HARD_CHASE_PERCENT = 0.55
MIN_SOFT_CHASE_PERCENT = 0.35
PULLBACK_HARD_CHASE_NATR_MULT = 3.5
PULLBACK_SOFT_CHASE_NATR_MULT = 2.5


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
        "paper_order_request_created": False,
        "paper_position_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "budget_expansion_allowed_now": False,
        "leverage_enabled": False,
        "runtime_publish_allowed": False,
        "runner_execution_started": False,
        "paper_runtime_started": False,
        "r60_runtime_start_allowed": False,
        "position_opening_enabled": False,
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


def true_indicator_by_symbol(snapshot: dict) -> Dict[str, dict]:
    return {r.get("symbol"): r for r in snapshot.get("indicator_rows", []) if r.get("symbol")}


def _unique(items: List[str]) -> List[str]:
    out = []
    for item in items:
        if item not in out:
            out.append(item)
    return out


def adaptive_chase_thresholds(edge_type: str, natr_5m_percent: float) -> Dict[str, float]:
    if edge_type == "VOLATILITY_PULLBACK":
        soft = max(MIN_SOFT_CHASE_PERCENT, PULLBACK_SOFT_CHASE_NATR_MULT * natr_5m_percent)
        hard = max(MIN_HARD_CHASE_PERCENT, PULLBACK_HARD_CHASE_NATR_MULT * natr_5m_percent)
    else:
        soft = max(MIN_SOFT_CHASE_PERCENT, SOFT_CHASE_NATR_MULT * natr_5m_percent)
        hard = max(MIN_HARD_CHASE_PERCENT, HARD_CHASE_NATR_MULT * natr_5m_percent)
    return {"soft_chase_threshold_percent": round(soft, 8), "hard_chase_threshold_percent": round(hard, 8)}


def refine_row(row: dict, true_indicator: dict | None) -> dict:
    edge_type = row.get("edge_type")
    direction = row.get("direction")
    symbol = row.get("symbol")
    indicator_snapshot = row.get("indicator_snapshot", {}) or {}
    hard = list(row.get("entry_hard_block_codes", []) or [])
    soft = list(row.get("entry_soft_block_codes", []) or [])
    passed = list(row.get("entry_pass_codes", []) or [])
    refinement_codes: List[str] = []

    true_indicator = true_indicator or {}
    true_rsi = true_indicator.get("true_rsi_14", row.get("true_rsi_14"))
    true_macd_hist = true_indicator.get("macd_hist")
    ema_9_gt_21 = bool(true_indicator.get("ema_9_gt_21"))
    ema_21_gt_50 = bool(true_indicator.get("ema_21_gt_50"))
    natr_5m = _f(indicator_snapshot.get("natr_5m_percent"), 0.0)
    return_1m = _f(indicator_snapshot.get("return_1m_window_percent"), 0.0)
    thresholds = adaptive_chase_thresholds(edge_type, natr_5m)

    # Remove old fixed anti-chase if present; replace with adaptive.
    old_fixed_chase_codes = {
        "CHASING_SPIKE_1M",
        "PULLBACK_CHASING_SPIKE_1M",
    }
    hard = [x for x in hard if x not in old_fixed_chase_codes]

    if direction == "LONG":
        if return_1m > thresholds["hard_chase_threshold_percent"]:
            hard.append("ADAPTIVE_CHASING_SPIKE_HARD_BLOCK")
            refinement_codes.append("ADAPTIVE_NATR_CHASE_HARD_BLOCK")
        elif return_1m > thresholds["soft_chase_threshold_percent"]:
            soft.append("ADAPTIVE_CHASING_SPIKE_SOFT_WARNING")
            refinement_codes.append("ADAPTIVE_NATR_CHASE_SOFT_WARNING")
        else:
            passed.append("ADAPTIVE_ANTI_CHASE_PASSED")
            refinement_codes.append("ADAPTIVE_NATR_CHASE_PASSED")

        if true_macd_hist is None:
            hard.append("TRUE_MACD_UNAVAILABLE")
        elif _f(true_macd_hist) > 0:
            passed.append("TRUE_MACD_HIST_POSITIVE")
            refinement_codes.append("TRUE_MACD_CONFIRMS_LONG")
        else:
            hard.append("TRUE_MACD_HIST_NOT_SUPPORTING_LONG")
            refinement_codes.append("TRUE_MACD_BLOCKS_LONG")

        if ema_9_gt_21 and ema_21_gt_50:
            passed.append("TRUE_EMA_STACK_BULLISH")
            refinement_codes.append("TRUE_EMA_STACK_CONFIRMS_LONG")
        elif ema_9_gt_21:
            soft.append("TRUE_EMA_STACK_PARTIAL_BULLISH")
            refinement_codes.append("TRUE_EMA_STACK_PARTIAL_CONFIRMATION")
        else:
            soft.append("TRUE_EMA_STACK_NOT_BULLISH_SOFT_WARNING")
            refinement_codes.append("TRUE_EMA_STACK_BLOCKS_LONG")

        if true_rsi is None:
            hard.append("TRUE_RSI_UNAVAILABLE")
        elif edge_type == "TREND_BULL_LONG" and _f(true_rsi) > TREND_LONG_TRUE_RSI_HARD_BLOCK:
            hard.append("TRUE_RSI_TREND_LONG_OVERBOUGHT")
        elif edge_type == "VOLATILITY_PULLBACK" and _f(true_rsi) > PULLBACK_TRUE_RSI_HARD_BLOCK:
            hard.append("TRUE_RSI_PULLBACK_OVERBOUGHT")
        else:
            passed.append("TRUE_RSI_FINAL_GATE_PASSED")
    elif direction == "SHORT":
        if true_macd_hist is not None and _f(true_macd_hist) < 0:
            passed.append("TRUE_MACD_HIST_NEGATIVE_FOR_SHORT")
            refinement_codes.append("TRUE_MACD_CONFIRMS_SHORT")
        elif true_macd_hist is not None:
            hard.append("TRUE_MACD_HIST_NOT_SUPPORTING_SHORT")
            refinement_codes.append("TRUE_MACD_BLOCKS_SHORT")
        if ema_9_gt_21 and ema_21_gt_50:
            soft.append("TRUE_EMA_STACK_BULLISH_AGAINST_SHORT")
            refinement_codes.append("TRUE_EMA_STACK_AGAINST_SHORT")

    hard = _unique(hard)
    soft = _unique(soft)
    passed = _unique(passed)
    approved = len(hard) == 0

    out = dict(row)
    out.update({
        "entry_gate_version": VERSION,
        "true_rsi_14": true_rsi,
        "true_macd_hist": true_macd_hist,
        "true_ema_9_gt_21": ema_9_gt_21,
        "true_ema_21_gt_50": ema_21_gt_50,
        "adaptive_anti_chase_policy": {
            "natr_5m_percent": natr_5m,
            "return_1m_window_percent": return_1m,
            **thresholds,
        },
        "rsi_proxy_retained_as_soft_warning_only": True,
        "entry_hard_block_codes": hard,
        "entry_soft_block_codes": soft,
        "entry_pass_codes": passed,
        "true_indicator_refinement_codes": _unique(refinement_codes),
        "entry_approved_review_only": approved,
        "entry_decision": "ENTRY_APPROVED_REVIEW_ONLY" if approved else "ENTRY_BLOCKED_REVIEW_ONLY",
        "entry_approved": False,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
    })
    return out


def build_entry_gate_r2() -> Dict[str, object]:
    r1 = _read_json(ENTRY_GATE_R1_PATH)
    indicators = _read_json(TRUE_INDICATOR_PATH)

    blockers: List[str] = []
    if not r1:
        blockers.append("SOURCE_R60_4_R1_ENTRY_GATE_MISSING")
    if not r1.get("r60_4_r1_passed"):
        blockers.append("SOURCE_R60_4_R1_NOT_PASSED")
    if not indicators:
        blockers.append("SOURCE_TRUE_INDICATOR_SNAPSHOT_MISSING")
    if not indicators.get("true_indicator_engine_passed"):
        blockers.append("SOURCE_TRUE_INDICATOR_NOT_PASSED")

    results: List[Dict[str, object]] = []
    if not blockers:
        ind_map = true_indicator_by_symbol(indicators)
        for row in r1.get("entry_gate_results", []):
            results.append(refine_row(row, ind_map.get(row.get("symbol"))))

    approved_count = sum(1 for r in results if r.get("entry_approved_review_only"))
    blocked_count = len(results) - approved_count
    top_approved = None
    if approved_count:
        approved = [r for r in results if r.get("entry_approved_review_only")]
        top_approved = sorted(approved, key=lambda x: (_f(x.get("entry_gate_score")), _f(x.get("signal_score"))), reverse=True)[0]

    payload = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "source_r60_4_r1_entry_gate_loaded": bool(r1),
        "source_r60_4_r1_passed": bool(r1.get("r60_4_r1_passed")),
        "source_true_indicator_loaded": bool(indicators),
        "source_true_indicator_passed": bool(indicators.get("true_indicator_engine_passed")),
        "resolved_regime": r1.get("resolved_regime", "UNKNOWN"),
        "regime_confidence": r1.get("regime_confidence"),
        "entry_quality_gate_status": "ADAPTIVE_ANTI_CHASE_TRUE_INDICATOR_ENTRY_REFINEMENT_COMPLETED",
        "entry_quality_gate_decision": "ADAPTIVE_ENTRY_REFINEMENT_READY_FOR_ATR_TIMEFRAME_POLICY_NO_RUNTIME",
        "entry_gate_result_count": len(results),
        "entry_approved_review_only_count": approved_count,
        "entry_blocked_review_only_count": blocked_count,
        "top_approved_entry": top_approved,
        "entry_gate_results": results,
        "rsi_proxy_policy": "SOFT_WARNING_ONLY_NOT_FINAL_HARD_BLOCK",
        "adaptive_anti_chase_enabled": True,
        "true_macd_enabled": True,
        "true_ema_stack_enabled": True,
        "entry_approval_review_only": True,
        "portfolio_risk_executed": False,
        "position_manager_executed": False,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "next_step_allowed": "r60.6-r1_ATR_TIMEFRAME_POLICY_POSITION_TIMING_CONTRACT_NO_RUNTIME",
        "blocker_summary": blockers,
        "r60_4_r2_passed": len(blockers) == 0 and len(results) > 0,
        **governance_locks(),
    }
    return payload


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(ENTRY_GATE_R2_JSON_PATH, payload)
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.4-r2 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "ADAPTIVE_ENTRY_REFINEMENT_ONLY_NO_RUNTIME",
        "entry_gate_r2_path": str(ENTRY_GATE_R2_JSON_PATH),
        "entry_gate_r2_csv_path": str(ENTRY_GATE_R2_CSV_PATH),
        "source_entry_gate_r1_path": str(ENTRY_GATE_R1_PATH),
        "source_true_indicator_path": str(TRUE_INDICATOR_PATH),
        "next_implementation_step": "r60.6-r1 ATR Timeframe Policy + Position Timing Contract",
        "entry_approved_review_only_count": payload.get("entry_approved_review_only_count"),
        "entry_blocked_review_only_count": payload.get("entry_blocked_review_only_count"),
        "r60_4_r2_passed": payload.get("r60_4_r2_passed"),
        **governance_locks(),
    })

    with ENTRY_GATE_R2_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        fields = [
            "timestamp_utc", "symbol", "edge_type", "direction", "signal_score", "signal_tier",
            "entry_decision", "entry_approved_review_only", "entry_gate_score",
            "true_rsi_14", "true_macd_hist", "true_ema_9_gt_21", "true_ema_21_gt_50",
            "natr_5m_percent", "return_1m_window_percent", "soft_chase_threshold_percent",
            "hard_chase_threshold_percent", "entry_pass_codes", "entry_hard_block_codes",
            "entry_soft_block_codes", "true_indicator_refinement_codes",
            "paper_position_created", "paper_order_request_created", "real_order_submitted",
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in payload.get("entry_gate_results", []):
            policy = row.get("adaptive_anti_chase_policy", {}) or {}
            writer.writerow({
                "timestamp_utc": payload.get("timestamp_utc"),
                "symbol": row.get("symbol"),
                "edge_type": row.get("edge_type"),
                "direction": row.get("direction"),
                "signal_score": row.get("signal_score"),
                "signal_tier": row.get("signal_tier"),
                "entry_decision": row.get("entry_decision"),
                "entry_approved_review_only": row.get("entry_approved_review_only"),
                "entry_gate_score": row.get("entry_gate_score"),
                "true_rsi_14": row.get("true_rsi_14"),
                "true_macd_hist": row.get("true_macd_hist"),
                "true_ema_9_gt_21": row.get("true_ema_9_gt_21"),
                "true_ema_21_gt_50": row.get("true_ema_21_gt_50"),
                "natr_5m_percent": policy.get("natr_5m_percent"),
                "return_1m_window_percent": policy.get("return_1m_window_percent"),
                "soft_chase_threshold_percent": policy.get("soft_chase_threshold_percent"),
                "hard_chase_threshold_percent": policy.get("hard_chase_threshold_percent"),
                "entry_pass_codes": "|".join(row.get("entry_pass_codes", [])),
                "entry_hard_block_codes": "|".join(row.get("entry_hard_block_codes", [])),
                "entry_soft_block_codes": "|".join(row.get("entry_soft_block_codes", [])),
                "true_indicator_refinement_codes": "|".join(row.get("true_indicator_refinement_codes", [])),
                "paper_position_created": row.get("paper_position_created"),
                "paper_order_request_created": row.get("paper_order_request_created"),
                "real_order_submitted": row.get("real_order_submitted"),
            })

    hist_exists = ENTRY_GATE_R2_HISTORY_CSV_PATH.exists()
    with ENTRY_GATE_R2_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields = ["timestamp_utc", "resolved_regime", "entry_gate_result_count", "entry_approved_review_only_count", "entry_blocked_review_only_count", "top_approved_symbol", "top_approved_edge_type", "r60_4_r2_passed"]
        writer = csv.DictWriter(f, fieldnames=fields)
        if not hist_exists:
            writer.writeheader()
        top = payload.get("top_approved_entry") or {}
        writer.writerow({
            "timestamp_utc": payload.get("timestamp_utc"),
            "resolved_regime": payload.get("resolved_regime"),
            "entry_gate_result_count": payload.get("entry_gate_result_count"),
            "entry_approved_review_only_count": payload.get("entry_approved_review_only_count"),
            "entry_blocked_review_only_count": payload.get("entry_blocked_review_only_count"),
            "top_approved_symbol": top.get("symbol"),
            "top_approved_edge_type": top.get("edge_type"),
            "r60_4_r2_passed": payload.get("r60_4_r2_passed"),
        })


def run_entry_refinement(overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    payload = build_entry_gate_r2()
    write_outputs(payload)
    if progress:
        print(f"r60.4-r2 resolved_regime={payload['resolved_regime']} approved={payload['entry_approved_review_only_count']} blocked={payload['entry_blocked_review_only_count']}")
        for row in payload.get("entry_gate_results", []):
            print(f"r60.4-r2 {row['symbol']} {row['edge_type']} decision={row['entry_decision']} true_rsi={row.get('true_rsi_14')} macd={row.get('true_macd_hist')} hard_blocks={row.get('entry_hard_block_codes')}", flush=True)
        print(f"r60.4-r2 next_step_allowed={payload['next_step_allowed']}")
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    payload = run_entry_refinement(overwrite=args.overwrite, progress=args.progress)

    for key in [
        "entry_quality_gate_status",
        "entry_quality_gate_decision",
        "version",
        "source_r60_4_r1_entry_gate_loaded",
        "source_r60_4_r1_passed",
        "source_true_indicator_loaded",
        "source_true_indicator_passed",
        "resolved_regime",
        "regime_confidence",
        "entry_gate_result_count",
        "entry_approved_review_only_count",
        "entry_blocked_review_only_count",
        "rsi_proxy_policy",
        "adaptive_anti_chase_enabled",
        "true_macd_enabled",
        "true_ema_stack_enabled",
        "entry_approval_review_only",
        "portfolio_risk_executed",
        "position_manager_executed",
        "runner_execution_started",
        "paper_runtime_started",
        "paper_position_created",
        "paper_order_request_created",
        "real_order_request_created",
        "real_order_submitted",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "live_trading",
        "network_used",
        "r60_4_r2_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_4_r2_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())


# r60.18-HF9 marker: 5m TRUE_EMA_STACK_NOT_BULLISH moved out of hard-entry blocker.
HF9_TRUE_EMA_STACK_5M_SOFT_GATE_REPAIR_APPLIED = True


# r60.18-HF9b marker: TRUE_EMA_STACK soft warning uses the existing r60.4-r2 soft list.
HF9B_TRUE_EMA_STACK_SOFT_VARIABLE_FIX_APPLIED = True
