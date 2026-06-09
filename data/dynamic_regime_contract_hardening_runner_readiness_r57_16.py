"""AlSultanBot r57.16 — Dynamic Regime Contract Hardening + Runner Readiness Review.

No activation. No runner. No network. No orders.
Consumes r57.15-r1 replay evidence and freezes a safer runtime contract:
- Momentum-first regime V2 tiers.
- EXTREME_BULL no-short rule.
- Confidence-based long budget ceilings.
- High-water-mark profit locking.
- Regime-aware circuit breakers.
- Runner readiness contract only.
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Mapping, List

VERSION = "0.45.7.57-r57.16"
STEP_NAME = "Dynamic Regime Contract Hardening + Runner Readiness Review"
MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_R57_15_DIR = MEMORY_DIR / "r57_15_dynamic_regime_hedge_replay_review_v2"
SOURCE_R57_15_REPORT = SOURCE_R57_15_DIR / "r57_15_dynamic_regime_hedge_replay_review_v2_report.json"
SOURCE_R57_15_CLASSIFICATION = SOURCE_R57_15_DIR / "r57_15_regime_v2_classification.csv"
SOURCE_R57_15_REPLAY = SOURCE_R57_15_DIR / "r57_15_replay_comparison.csv"
OUTPUT_DIR = MEMORY_DIR / "r57_16_dynamic_regime_contract_hardening_runner_readiness"
REPORT_JSON = OUTPUT_DIR / "r57_16_dynamic_regime_contract_hardening_runner_readiness_report.json"
REGIME_CONTRACT_JSON = OUTPUT_DIR / "r57_16_regime_v2_hardened_contract.json"
BUDGET_TIERS_CSV = OUTPUT_DIR / "r57_16_confidence_budget_tiers.csv"
HWM_RULES_CSV = OUTPUT_DIR / "r57_16_profit_locking_hwm_rules.csv"
RUNNER_READINESS_JSON = OUTPUT_DIR / "r57_16_runner_readiness_contract.json"
CIRCUIT_BREAKER_CSV = OUTPUT_DIR / "r57_16_regime_aware_circuit_breakers.csv"
FULL_SUITE_REPAIR_JSON = OUTPUT_DIR / "r57_16_dashboard_compatibility_repair_marker.json"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_float(value, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_bool(value, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y"}
    return default


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv_rows(path: Path) -> List[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, fieldnames: List[str], rows: Iterable[Mapping]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def write_json(path: Path, payload: Mapping) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


CONFIDENCE_BUDGET_TIERS = [
    {
        "regime_v2": "EXTREME_BULL",
        "confidence_tier": "LOW",
        "min_score": 6,
        "required_conditions": "session_momentum_confirmed + breadth_confirmed; funding unavailable/neutral allowed; no short entries",
        "short_budget_usd": 0.0,
        "long_budget_usd": 500.0,
        "max_positions": 5,
        "activation_note": "runner-readiness only",
    },
    {
        "regime_v2": "EXTREME_BULL",
        "confidence_tier": "MEDIUM",
        "min_score": 7,
        "required_conditions": "session_momentum_confirmed + short_momentum_or_funding_confirmation + breadth_confirmed",
        "short_budget_usd": 0.0,
        "long_budget_usd": 1000.0,
        "max_positions": 5,
        "activation_note": "requires r57.17 controlled review before runtime",
    },
    {
        "regime_v2": "EXTREME_BULL",
        "confidence_tier": "HIGH",
        "min_score": 8,
        "required_conditions": "multi-timeframe agreement + funding confirmation or sustained acceleration + no recent regime flip",
        "short_budget_usd": 0.0,
        "long_budget_usd": 1500.0,
        "max_positions": 5,
        "activation_note": "requires walk-forward validation before using higher size",
    },
    {
        "regime_v2": "STRONG_BULL",
        "confidence_tier": "STANDARD",
        "min_score": 4,
        "required_conditions": "momentum-first strong bull; breadth secondary; no breadth-only classification",
        "short_budget_usd": 100.0,
        "long_budget_usd": 600.0,
        "max_positions": 5,
        "activation_note": "no activation in r57.16",
    },
    {
        "regime_v2": "WEAK_BULL",
        "confidence_tier": "STANDARD",
        "min_score": 2,
        "required_conditions": "weak bull; preserve partial short but reduce exposure",
        "short_budget_usd": 200.0,
        "long_budget_usd": 400.0,
        "max_positions": 5,
        "activation_note": "no activation in r57.16",
    },
    {
        "regime_v2": "RANGING",
        "confidence_tier": "STANDARD",
        "min_score": 0,
        "required_conditions": "no strong trend confirmation",
        "short_budget_usd": 300.0,
        "long_budget_usd": 200.0,
        "max_positions": 5,
        "activation_note": "no activation in r57.16",
    },
    {
        "regime_v2": "BEAR",
        "confidence_tier": "STANDARD",
        "min_score": 4,
        "required_conditions": "bear score >= 4 with momentum/funding/breadth support",
        "short_budget_usd": 400.0,
        "long_budget_usd": 100.0,
        "max_positions": 7,
        "activation_note": "no activation in r57.16",
    },
]

HWM_RULES = [
    {"threshold_session_pnl_usd": 0.0, "risk_budget_multiplier_after_threshold": 1.0, "lock_rule": "normal risk until profit cushion exists"},
    {"threshold_session_pnl_usd": 500.0, "risk_budget_multiplier_after_threshold": 0.5, "lock_rule": "protect half the session gain; reduce new exposure 50%"},
    {"threshold_session_pnl_usd": 1000.0, "risk_budget_multiplier_after_threshold": 0.25, "lock_rule": "protect most gains; reduce new exposure 75%"},
    {"threshold_session_drawdown_from_hwm_usd": -300.0, "risk_budget_multiplier_after_threshold": 0.25, "lock_rule": "if profit gives back 300 USD from HWM, throttle to 25%"},
]

CIRCUIT_BREAKERS = [
    {"regime_v2": "EXTREME_BULL", "max_cycle_loss_r": -0.5, "consecutive_loss_gate": 2, "session_loss_limit_r": -3.0, "cooling_cycles": 1},
    {"regime_v2": "STRONG_BULL", "max_cycle_loss_r": -0.5, "consecutive_loss_gate": 2, "session_loss_limit_r": -4.0, "cooling_cycles": 1},
    {"regime_v2": "WEAK_BULL", "max_cycle_loss_r": -0.7, "consecutive_loss_gate": 2, "session_loss_limit_r": -5.0, "cooling_cycles": 1},
    {"regime_v2": "RANGING", "max_cycle_loss_r": -0.9, "consecutive_loss_gate": 3, "session_loss_limit_r": -5.0, "cooling_cycles": 1},
    {"regime_v2": "BEAR", "max_cycle_loss_r": -1.0, "consecutive_loss_gate": 3, "session_loss_limit_r": -5.0, "cooling_cycles": 1},
]


def no_breadth_only_contract() -> dict:
    return {
        "breadth_role": "secondary_confirmation_only",
        "hard_rule": "breadth must never classify EXTREME_BULL by itself",
        "minimum_extreme_bull_requirement": "session momentum > 2% OR equivalent multi-timeframe momentum confirmation; breadth can add at most one confirmation point",
        "funding_policy": "funding is confirmation only when available; unavailable funding remains neutral and non-decisive",
    }


def determine_confidence_tier(source: Mapping) -> str:
    score = safe_float(source.get("bull_total_score"), 0.0)
    funding_available = safe_bool(source.get("funding_available"), False)
    short_score = safe_float(source.get("short_momentum_score"), 0.0)
    regime = str(source.get("selected_regime_v2") or source.get("regime_v2") or "")
    if regime != "EXTREME_BULL":
        return "STANDARD"
    if score >= 8 and (funding_available or short_score >= 3):
        return "HIGH"
    if score >= 7 and (funding_available or short_score >= 1):
        return "MEDIUM"
    return "LOW"


def selected_budget_for(source: Mapping) -> dict:
    regime = str(source.get("selected_regime_v2") or source.get("regime_v2") or "RANGING")
    tier = determine_confidence_tier(source)
    for row in CONFIDENCE_BUDGET_TIERS:
        if row["regime_v2"] == regime and row["confidence_tier"] == tier:
            return dict(row)
    for row in CONFIDENCE_BUDGET_TIERS:
        if row["regime_v2"] == regime:
            return dict(row)
    return next(row for row in CONFIDENCE_BUDGET_TIERS if row["regime_v2"] == "RANGING")


def build_contract(source: Mapping) -> dict:
    budget = selected_budget_for(source)
    return {
        "contract_status": "DYNAMIC_REGIME_CONTRACT_HARDENED_RUNNER_READINESS_ONLY",
        "version": VERSION,
        "activation_allowed": False,
        "runtime_change_allowed": False,
        "runner_start_allowed": False,
        "order_creation_allowed": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "regime_v2_rules": {
            "momentum_first": True,
            "short_momentum": "MA20/last 20 lifecycle points; not sufficient alone unless > threshold",
            "session_momentum": "full observation/session move; can dominate when >2%",
            "classification": {
                "EXTREME_BULL": "score >= 6 and momentum-first requirement met; no new SHORT",
                "STRONG_BULL": "score >= 4; heavily reduced SHORT",
                "WEAK_BULL": "score >= 2; reduced SHORT with matched LONG",
                "BEAR": "bear_score >= 4; short-led with symbolic long protection",
                "RANGING": "fallback balanced mode",
            },
            "no_breadth_only": no_breadth_only_contract(),
        },
        "selected_readiness_tier_from_r57_15": budget,
        "profit_locking_hwm": HWM_RULES,
        "regime_aware_circuit_breakers": CIRCUIT_BREAKERS,
        "runner_readiness_requirements": [
            "compute regime every cycle before candidate selection",
            "block all new SHORT entries in EXTREME_BULL",
            "apply confidence-based long budget ceilings before position creation",
            "apply high-water-mark profit locking before accepting new exposure",
            "block new entries for one cycle after regime flip",
            "persist all regime/sizing decisions to a review ledger",
            "remain public-data paper-only with no private/signed/order endpoints",
        ],
    }


def build_report(overwrite: bool = False, progress: bool = False) -> dict:
    if OUTPUT_DIR.exists() and not overwrite:
        raise FileExistsError(f"Output exists: {OUTPUT_DIR}; use --overwrite")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    source15 = read_json(SOURCE_R57_15_REPORT)
    classification_rows = read_csv_rows(SOURCE_R57_15_CLASSIFICATION)
    replay_rows = read_csv_rows(SOURCE_R57_15_REPLAY)
    selected_budget = selected_budget_for(source15)
    contract = build_contract(source15)
    budget_rows = CONFIDENCE_BUDGET_TIERS

    # Estimate high-confidence impact only as a diagnostic ceiling, not as an activation promise.
    source_profit = safe_float(source15.get("v2_replay_total_pnl_usd"), 0.0)
    v2_selected_long = safe_float(source15.get("selected_long_budget_usd"), 500.0)
    readiness_long = safe_float(selected_budget.get("long_budget_usd"), 500.0)
    readiness_scaled_profit = source_profit * (readiness_long / v2_selected_long) if v2_selected_long else source_profit

    runner_readiness = {
        "runner_readiness_status": "READY_FOR_DESIGN_REVIEW_NOT_START",
        "version": VERSION,
        "source_r57_15_passed": bool(source15.get("r57_15_passed")),
        "source_r57_15_positive_replay": bool(source15.get("v2_replay_profit_positive")),
        "source_regime_v2": source15.get("selected_regime_v2"),
        "selected_confidence_tier": selected_budget.get("confidence_tier"),
        "selected_short_budget_usd": selected_budget.get("short_budget_usd"),
        "selected_long_budget_usd": selected_budget.get("long_budget_usd"),
        "runner_start_allowed": False,
        "activation_allowed": False,
        "reason_no_activation": "r57.16 hardens contract only; r57.17 must run controlled paper review separately",
    }
    full_suite_repair = {
        "dashboard_compatibility_repair_included": True,
        "target_module": "dashboard.r57_12_r1_read_only_dashboard",
        "compatibility_items": ["REPORT_FILE", "STATUS_FILE", "OPEN_FILE", "CLOSED_FILE", "build_snapshot", "write_once", "build_dashboard_payload", "render_dashboard_html", "build_once_report"],
        "repair_reason": "restore full-suite dashboard compatibility while keeping r57.16 no-activation",
    }

    write_csv(BUDGET_TIERS_CSV, list(CONFIDENCE_BUDGET_TIERS[0].keys()), budget_rows)
    write_csv(HWM_RULES_CSV, sorted({k for r in HWM_RULES for k in r.keys()}), HWM_RULES)
    write_csv(CIRCUIT_BREAKER_CSV, list(CIRCUIT_BREAKERS[0].keys()), CIRCUIT_BREAKERS)
    write_json(REGIME_CONTRACT_JSON, contract)
    write_json(RUNNER_READINESS_JSON, runner_readiness)
    write_json(FULL_SUITE_REPAIR_JSON, full_suite_repair)

    report = {
        "r57_16_status": "DYNAMIC_REGIME_CONTRACT_HARDENING_RUNNER_READINESS_COMPLETED",
        "r57_16_decision": "R57_16_READY_FOR_R57_17_CONTROLLED_REGIME_AWARE_PAPER_RUNNER_REVIEW_NO_ACTIVATION",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": utc_now(),
        "source_r57_15_report_loaded": bool(source15),
        "source_r57_15_passed": bool(source15.get("r57_15_passed")),
        "source_selected_regime_v2": source15.get("selected_regime_v2"),
        "source_m_btc_short_pct": safe_float(source15.get("m_btc_short_pct")),
        "source_m_btc_session_pct": safe_float(source15.get("m_btc_session_pct")),
        "source_breadth_percent": safe_float(source15.get("breadth_percent")),
        "source_bull_total_score": safe_float(source15.get("bull_total_score")),
        "source_v2_replay_total_pnl_usd": safe_float(source15.get("v2_replay_total_pnl_usd")),
        "source_v2_replay_total_r": safe_float(source15.get("v2_replay_total_r")),
        "source_v2_replay_profit_positive": bool(source15.get("v2_replay_profit_positive")),
        "classification_rows_loaded": len(classification_rows),
        "replay_rows_loaded": len(replay_rows),
        "no_breadth_only_rule_created": True,
        "extreme_bull_no_short_rule_created": True,
        "confidence_budget_tiers_created": True,
        "selected_confidence_tier_from_r57_15": selected_budget.get("confidence_tier"),
        "selected_hardened_short_budget_usd": selected_budget.get("short_budget_usd"),
        "selected_hardened_long_budget_usd": selected_budget.get("long_budget_usd"),
        "diagnostic_scaled_profit_at_selected_tier_usd": round(readiness_scaled_profit, 6),
        "profit_locking_hwm_created": True,
        "regime_aware_circuit_breakers_created": True,
        "runner_readiness_contract_created": True,
        "dashboard_compatibility_repair_included": True,
        "activation_allowed": False,
        "runner_start_allowed": False,
        "runtime_change_allowed": False,
        "order_creation_allowed": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "r57_16_passed": bool(source15.get("r57_15_passed")) and bool(source15.get("v2_replay_profit_positive")),
        "next_step_allowed": "R57_17_CONTROLLED_REGIME_AWARE_PAPER_RUNNER_REVIEW_NO_REAL_ORDERS",
        "blocker_summary": [],
        "artifacts": {
            "regime_contract_json": str(REGIME_CONTRACT_JSON),
            "confidence_budget_tiers_csv": str(BUDGET_TIERS_CSV),
            "profit_locking_hwm_rules_csv": str(HWM_RULES_CSV),
            "circuit_breakers_csv": str(CIRCUIT_BREAKER_CSV),
            "runner_readiness_json": str(RUNNER_READINESS_JSON),
            "dashboard_compatibility_repair_marker_json": str(FULL_SUITE_REPAIR_JSON),
        },
    }
    write_json(REPORT_JSON, report)
    if progress:
        for key in [
            "r57_16_status", "r57_16_decision", "version", "source_selected_regime_v2",
            "selected_confidence_tier_from_r57_15", "selected_hardened_short_budget_usd",
            "selected_hardened_long_budget_usd", "profit_locking_hwm_created",
            "runner_readiness_contract_created", "activation_allowed", "real_order_request_created",
            "real_order_submitted", "live_trading", "r57_16_passed", "next_step_allowed", "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    build_report(overwrite=args.overwrite, progress=args.progress)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
