
from __future__ import annotations

"""
r60.4-r1 — Entry Quality Gate True RSI Integration

No Runtime / No Orders

Purpose:
- Officially integrate r60.8-r1 true RSI review into the Entry Quality Gate.
- Replace rsi_proxy as a final hard blocker with true_rsi_14 from r60.8-r1.
- Preserve all non-RSI hard blocks from r60.4.
- Produce a new r60_4_r1_entry_gate_latest artifact used by r60.5-r1.
- Do NOT overwrite r60.4 baseline.
- Do NOT start runtime.
- Do NOT open paper positions.
- Do NOT create paper or real order requests.
- Do NOT use private endpoints, signed requests, account endpoints, or API keys.
"""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.60-r60.4-r1"
STEP_NAME = "Entry Quality Gate True RSI Integration"

R60_ROOT = Path("memory/institutional_runner_v2")
R60_1_MARKET_SNAPSHOT_PATH = R60_ROOT / "r60_1_market_snapshot_latest.json"
R60_2_REGIME_SNAPSHOT_PATH = R60_ROOT / "r60_2_regime_snapshot_latest.json"
R60_3_SIGNAL_SCORES_PATH = R60_ROOT / "r60_3_signal_scores_latest.json"
R60_4_BASE_ENTRY_GATE_PATH = R60_ROOT / "r60_4_entry_gate_latest.json"
TRUE_INDICATOR_SNAPSHOT_PATH = R60_ROOT / "r60_8_r1_true_indicator_snapshot_latest.json"
TRUE_RSI_REVIEW_PATH = R60_ROOT / "r60_8_r1_entry_gate_true_rsi_review_latest.json"

ENTRY_GATE_R1_JSON_PATH = R60_ROOT / "r60_4_r1_entry_gate_latest.json"
ENTRY_GATE_R1_CSV_PATH = R60_ROOT / "r60_4_r1_entry_gate_latest.csv"
ENTRY_GATE_R1_HISTORY_CSV_PATH = R60_ROOT / "r60_4_r1_entry_gate_history.csv"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_4_r1_source_of_truth.json"

TREND_LONG_TRUE_RSI_HARD_BLOCK = 82.0
PULLBACK_TRUE_RSI_HARD_BLOCK = 85.0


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


def review_by_symbol_edge(true_review: dict) -> Dict[tuple, dict]:
    out = {}
    for row in true_review.get("review_rows", []):
        key = (row.get("symbol"), row.get("edge_type"), row.get("direction"))
        out[key] = row
    return out


def indicator_by_symbol(true_indicator: dict) -> Dict[str, dict]:
    return {row.get("symbol"): row for row in true_indicator.get("indicator_rows", []) if row.get("symbol")}


def integrate_true_rsi_row(base_row: dict, true_review_row: dict | None, true_indicator_row: dict | None) -> dict:
    edge_type = base_row.get("edge_type")
    symbol = base_row.get("symbol")
    true_rsi = None
    if true_review_row:
        true_rsi = true_review_row.get("true_rsi_14")
    elif true_indicator_row:
        true_rsi = true_indicator_row.get("true_rsi_14")

    base_hard = list(base_row.get("entry_hard_block_codes", []) or [])
    base_soft = list(base_row.get("entry_soft_block_codes", []) or [])
    base_pass = list(base_row.get("entry_pass_codes", []) or [])
    integration_codes: List[str] = []

    # Start from r60.8-r1 reviewed blocks when available. This preserves non-RSI hard blocks.
    if true_review_row:
        hard_after = list(true_review_row.get("entry_hard_block_codes_after_true_rsi", []) or [])
        soft_after = list(true_review_row.get("entry_soft_block_codes_after_true_rsi", []) or [])
        pass_after = list(true_review_row.get("entry_pass_codes_after_true_rsi", []) or [])
        integration_codes.extend(true_review_row.get("true_rsi_adjustment_codes", []) or [])
    else:
        hard_after = list(base_hard)
        soft_after = list(base_soft)
        pass_after = list(base_pass)
        if true_rsi is None:
            hard_after.append("TRUE_RSI_UNAVAILABLE")
            integration_codes.append("TRUE_RSI_UNAVAILABLE_KEEP_BLOCKED")

    # Defensive enforcement in case the review artifact is incomplete.
    if true_rsi is not None:
        true_rsi_float = _f(true_rsi)
        if edge_type == "TREND_BULL_LONG":
            if "LONG_CHASING_OVERBOUGHT_RSI" in hard_after and true_rsi_float <= TREND_LONG_TRUE_RSI_HARD_BLOCK:
                hard_after = [x for x in hard_after if x != "LONG_CHASING_OVERBOUGHT_RSI"]
                if "RSI_PROXY_OVERBOUGHT_BUT_TRUE_RSI_ACCEPTABLE" not in soft_after:
                    soft_after.append("RSI_PROXY_OVERBOUGHT_BUT_TRUE_RSI_ACCEPTABLE")
                if "TRUE_RSI_TREND_LONG_RANGE_PASSED" not in pass_after:
                    pass_after.append("TRUE_RSI_TREND_LONG_RANGE_PASSED")
                if "CONVERTED_PROXY_RSI_HARD_BLOCK_TO_SOFT_WARNING" not in integration_codes:
                    integration_codes.append("CONVERTED_PROXY_RSI_HARD_BLOCK_TO_SOFT_WARNING")
            if true_rsi_float > TREND_LONG_TRUE_RSI_HARD_BLOCK and "TRUE_RSI_TREND_LONG_OVERBOUGHT" not in hard_after:
                hard_after.append("TRUE_RSI_TREND_LONG_OVERBOUGHT")
                integration_codes.append("TRUE_RSI_CONFIRMS_OVERBOUGHT_BLOCK")
        elif edge_type == "VOLATILITY_PULLBACK":
            if "PULLBACK_LONG_TOO_OVERBOUGHT" in hard_after and true_rsi_float <= PULLBACK_TRUE_RSI_HARD_BLOCK:
                hard_after = [x for x in hard_after if x != "PULLBACK_LONG_TOO_OVERBOUGHT"]
                soft_after.append("RSI_PROXY_PULLBACK_WARNING_TRUE_RSI_ACCEPTABLE")
                pass_after.append("TRUE_RSI_PULLBACK_RANGE_PASSED")
                integration_codes.append("CONVERTED_PULLBACK_PROXY_RSI_HARD_BLOCK_TO_SOFT_WARNING")
            if true_rsi_float > PULLBACK_TRUE_RSI_HARD_BLOCK and "TRUE_RSI_PULLBACK_OVERBOUGHT" not in hard_after:
                hard_after.append("TRUE_RSI_PULLBACK_OVERBOUGHT")
                integration_codes.append("TRUE_RSI_CONFIRMS_PULLBACK_OVERBOUGHT")
    else:
        if "TRUE_RSI_UNAVAILABLE" not in hard_after:
            hard_after.append("TRUE_RSI_UNAVAILABLE")

    approved = len(hard_after) == 0
    out = dict(base_row)
    out.update({
        "entry_gate_version": VERSION,
        "true_rsi_14": true_rsi,
        "true_indicator_interval": (true_review_row or {}).get("true_indicator_interval") or (true_indicator_row or {}).get("interval"),
        "true_indicator_ready": bool((true_review_row or {}).get("true_indicator_ready") or (true_indicator_row or {}).get("indicator_ready")),
        "rsi_proxy_retained_as_soft_warning_only": True,
        "entry_hard_block_codes": hard_after,
        "entry_soft_block_codes": soft_after,
        "entry_pass_codes": pass_after,
        "true_rsi_integration_codes": integration_codes,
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


def build_entry_gate_r1() -> Dict[str, object]:
    market = _read_json(R60_1_MARKET_SNAPSHOT_PATH)
    regime = _read_json(R60_2_REGIME_SNAPSHOT_PATH)
    signals = _read_json(R60_3_SIGNAL_SCORES_PATH)
    base_entry = _read_json(R60_4_BASE_ENTRY_GATE_PATH)
    true_indicator = _read_json(TRUE_INDICATOR_SNAPSHOT_PATH)
    true_review = _read_json(TRUE_RSI_REVIEW_PATH)

    blockers: List[str] = []
    if not market:
        blockers.append("SOURCE_R60_1_MARKET_SNAPSHOT_MISSING")
    if not market.get("r60_1_passed"):
        blockers.append("SOURCE_R60_1_NOT_PASSED")
    if not regime:
        blockers.append("SOURCE_R60_2_REGIME_SNAPSHOT_MISSING")
    if not regime.get("r60_2_passed"):
        blockers.append("SOURCE_R60_2_NOT_PASSED")
    if not signals:
        blockers.append("SOURCE_R60_3_SIGNAL_SCORES_MISSING")
    if not signals.get("r60_3_passed"):
        blockers.append("SOURCE_R60_3_NOT_PASSED")
    if not base_entry:
        blockers.append("SOURCE_R60_4_BASE_ENTRY_GATE_MISSING")
    if not base_entry.get("r60_4_passed"):
        blockers.append("SOURCE_R60_4_BASE_NOT_PASSED")
    if not true_indicator:
        blockers.append("SOURCE_R60_8_R1_TRUE_INDICATOR_MISSING")
    if not true_indicator.get("true_indicator_engine_passed"):
        blockers.append("SOURCE_R60_8_R1_TRUE_INDICATOR_NOT_PASSED")
    if not true_review:
        blockers.append("SOURCE_R60_8_R1_TRUE_RSI_REVIEW_MISSING")
    if not true_review.get("entry_true_rsi_review_passed"):
        blockers.append("SOURCE_R60_8_R1_TRUE_RSI_REVIEW_NOT_PASSED")

    results: List[Dict[str, object]] = []
    if not blockers:
        review_map = review_by_symbol_edge(true_review)
        indicator_map = indicator_by_symbol(true_indicator)
        for row in base_entry.get("entry_gate_results", []):
            key = (row.get("symbol"), row.get("edge_type"), row.get("direction"))
            results.append(integrate_true_rsi_row(row, review_map.get(key), indicator_map.get(row.get("symbol"))))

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
        "source_r60_1_market_snapshot_loaded": bool(market),
        "source_r60_1_passed": bool(market.get("r60_1_passed")),
        "source_r60_2_regime_snapshot_loaded": bool(regime),
        "source_r60_2_passed": bool(regime.get("r60_2_passed")),
        "source_r60_3_signal_scores_loaded": bool(signals),
        "source_r60_3_passed": bool(signals.get("r60_3_passed")),
        "source_r60_4_base_entry_gate_loaded": bool(base_entry),
        "source_r60_4_base_passed": bool(base_entry.get("r60_4_passed")),
        "source_r60_8_r1_true_indicator_loaded": bool(true_indicator),
        "source_r60_8_r1_true_indicator_passed": bool(true_indicator.get("true_indicator_engine_passed")),
        "source_r60_8_r1_true_rsi_review_loaded": bool(true_review),
        "source_r60_8_r1_true_rsi_review_passed": bool(true_review.get("entry_true_rsi_review_passed")),
        "resolved_regime": regime.get("resolved_regime", base_entry.get("resolved_regime", "UNKNOWN")),
        "regime_confidence": regime.get("regime_confidence", base_entry.get("regime_confidence")),
        "entry_quality_gate_status": "ENTRY_QUALITY_GATE_TRUE_RSI_INTEGRATION_COMPLETED",
        "entry_quality_gate_decision": "ENTRY_QUALITY_GATE_TRUE_RSI_READY_FOR_R60_5_R1_PORTFOLIO_RISK_RERUN_NO_RUNTIME",
        "entry_gate_result_count": len(results),
        "entry_approved_review_only_count": approved_count,
        "entry_blocked_review_only_count": blocked_count,
        "top_approved_entry": top_approved,
        "entry_gate_results": results,
        "rsi_proxy_policy": "SOFT_WARNING_ONLY_NOT_FINAL_HARD_BLOCK",
        "true_rsi_policy": {
            "trend_long_hard_block_above": TREND_LONG_TRUE_RSI_HARD_BLOCK,
            "volatility_pullback_hard_block_above": PULLBACK_TRUE_RSI_HARD_BLOCK,
        },
        "entry_approval_review_only": True,
        "portfolio_risk_executed": False,
        "position_manager_executed": False,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "next_step_allowed": "r60.5-r1_PORTFOLIO_RISK_MANAGER_RERUN_AFTER_TRUE_RSI_NO_RUNTIME",
        "blocker_summary": blockers,
        "r60_4_r1_passed": len(blockers) == 0 and len(results) > 0,
        **governance_locks(),
    }
    return payload


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(ENTRY_GATE_R1_JSON_PATH, payload)
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.4-r1 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "ENTRY_GATE_TRUE_RSI_LAYER_ONLY_NO_RUNTIME",
        "entry_gate_r1_path": str(ENTRY_GATE_R1_JSON_PATH),
        "entry_gate_r1_csv_path": str(ENTRY_GATE_R1_CSV_PATH),
        "source_true_indicator_path": str(TRUE_INDICATOR_SNAPSHOT_PATH),
        "source_true_rsi_review_path": str(TRUE_RSI_REVIEW_PATH),
        "next_implementation_step": "r60.5-r1 Portfolio Risk Manager rerun using r60.4-r1 true RSI entry gate",
        "entry_approved_review_only_count": payload.get("entry_approved_review_only_count"),
        "entry_blocked_review_only_count": payload.get("entry_blocked_review_only_count"),
        "r60_4_r1_passed": payload.get("r60_4_r1_passed"),
        **governance_locks(),
    })

    with ENTRY_GATE_R1_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        fields = [
            "timestamp_utc", "symbol", "edge_type", "direction", "signal_score", "signal_tier",
            "entry_decision", "entry_approved_review_only", "entry_gate_score",
            "true_rsi_14", "rsi_proxy_retained_as_soft_warning_only",
            "entry_pass_codes", "entry_hard_block_codes", "entry_soft_block_codes", "true_rsi_integration_codes",
            "paper_position_created", "paper_order_request_created", "real_order_submitted"
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in payload.get("entry_gate_results", []):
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
                "rsi_proxy_retained_as_soft_warning_only": row.get("rsi_proxy_retained_as_soft_warning_only"),
                "entry_pass_codes": "|".join(row.get("entry_pass_codes", [])),
                "entry_hard_block_codes": "|".join(row.get("entry_hard_block_codes", [])),
                "entry_soft_block_codes": "|".join(row.get("entry_soft_block_codes", [])),
                "true_rsi_integration_codes": "|".join(row.get("true_rsi_integration_codes", [])),
                "paper_position_created": row.get("paper_position_created"),
                "paper_order_request_created": row.get("paper_order_request_created"),
                "real_order_submitted": row.get("real_order_submitted"),
            })

    hist_exists = ENTRY_GATE_R1_HISTORY_CSV_PATH.exists()
    with ENTRY_GATE_R1_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields = ["timestamp_utc", "resolved_regime", "entry_gate_result_count", "entry_approved_review_only_count", "entry_blocked_review_only_count", "top_approved_symbol", "top_approved_edge_type", "r60_4_r1_passed"]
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
            "r60_4_r1_passed": payload.get("r60_4_r1_passed"),
        })


def run_entry_gate_true_rsi_integration(overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    payload = build_entry_gate_r1()
    write_outputs(payload)
    if progress:
        print(f"r60.4-r1 resolved_regime={payload['resolved_regime']} approved={payload['entry_approved_review_only_count']} blocked={payload['entry_blocked_review_only_count']}")
        for row in payload.get("entry_gate_results", []):
            print(f"r60.4-r1 {row['symbol']} {row['edge_type']} decision={row['entry_decision']} true_rsi={row.get('true_rsi_14')} hard_blocks={row.get('entry_hard_block_codes')}", flush=True)
        print(f"r60.4-r1 next_step_allowed={payload['next_step_allowed']}")
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    payload = run_entry_gate_true_rsi_integration(overwrite=args.overwrite, progress=args.progress)

    for key in [
        "entry_quality_gate_status",
        "entry_quality_gate_decision",
        "version",
        "source_r60_1_market_snapshot_loaded",
        "source_r60_1_passed",
        "source_r60_2_regime_snapshot_loaded",
        "source_r60_2_passed",
        "source_r60_3_signal_scores_loaded",
        "source_r60_3_passed",
        "source_r60_4_base_entry_gate_loaded",
        "source_r60_4_base_passed",
        "source_r60_8_r1_true_indicator_loaded",
        "source_r60_8_r1_true_indicator_passed",
        "source_r60_8_r1_true_rsi_review_loaded",
        "source_r60_8_r1_true_rsi_review_passed",
        "resolved_regime",
        "regime_confidence",
        "entry_gate_result_count",
        "entry_approved_review_only_count",
        "entry_blocked_review_only_count",
        "rsi_proxy_policy",
        "entry_approval_review_only",
        "portfolio_risk_executed",
        "position_manager_executed",
        "dashboard_compatible",
        "dashboard_rebuild_required",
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
        "r60_4_r1_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_4_r1_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
