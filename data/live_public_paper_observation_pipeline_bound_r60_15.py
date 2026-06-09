from __future__ import annotations

import argparse
import csv
import importlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

VERSION = "0.45.7.60-r60.15-hf3"
STEP_NAME = "Pre-Entry Pipeline Binding + Candidate Handoff Guard"

R60_ROOT = Path("memory/institutional_runner_v2")

PRE_ENTRY_REPORT_PATH = R60_ROOT / "r60_15_pre_entry_pipeline_binding_report.json"
PRE_ENTRY_LEDGER_PATH = R60_ROOT / "r60_15_pre_entry_pipeline_decision_ledger.csv"
LATEST_STATUS_PATH = R60_ROOT / "r60_15_latest_runtime_status.json"
BOUND_CANDIDATE_CONTRACT_PATH = R60_ROOT / "r60_15_bound_candidate_contract_latest.json"
HANDOFF_GUARD_REPORT_PATH = R60_ROOT / "r60_15_hf3_candidate_handoff_guard_report.json"

R60_1_PATH = R60_ROOT / "r60_1_market_snapshot_latest.json"
R60_2_PATH = R60_ROOT / "r60_2_regime_snapshot_latest.json"
R60_3_PATH = R60_ROOT / "r60_3_signal_scores_latest.json"
R60_4_R2_PATH = R60_ROOT / "r60_4_r2_entry_gate_latest.json"
R60_5_R1_PATH = R60_ROOT / "r60_5_r1_portfolio_risk_latest.json"
R60_6_R1_PATH = R60_ROOT / "r60_6_r1_atr_timing_contract_latest.json"
R60_7_R1_PATH = R60_ROOT / "r60_7_r1_dry_cycle_latest.json"

# r60.14 latest files are read only for mismatch detection.
R60_14_STATUS_PATH = R60_ROOT / "r60_14_latest_runtime_status.json"
R60_14_POSITION_STATE_PATH = R60_ROOT / "r60_14_position_state_latest.json"

ALLOWED_LONG_REGIMES = {"BULL", "EXTREME_BULL"}
REQUIRED_LAYER_SEQUENCE = [
    "r60.1_market_data_engine",
    "r60.2_regime_classifier",
    "r60.3_signal_generator",
    "r60.4_entry_quality_gate",
    "r60.8_true_indicator_engine",
    "r60.4-r1_true_rsi_entry_gate",
    "r60.4-r2_adaptive_entry_refinement",
    "r60.6-r1_atr_timing_contract",
    "r60.5-r1_portfolio_risk",
    "r60.7-r1_dry_cycle_rerun",
]

SEMANTIC_PASS_KEYS = {
    "r60.1_market_data_engine": "r60_1_passed",
    "r60.2_regime_classifier": "r60_2_passed",
    "r60.3_signal_generator": "r60_3_passed",
    "r60.4_entry_quality_gate": "r60_4_passed",
    "r60.8_true_indicator_engine": "r60_8_r1_passed",
    "r60.4-r1_true_rsi_entry_gate": "r60_4_r1_passed",
    "r60.4-r2_adaptive_entry_refinement": "r60_4_r2_passed",
    "r60.6-r1_atr_timing_contract": "r60_6_r1_passed",
    "r60.5-r1_portfolio_risk": "r60_5_r1_passed",
    "r60.7-r1_dry_cycle_rerun": "r60_7_r1_passed",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _append_csv(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists()
    fields = list(row.keys())
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        if not exists:
            writer.writeheader()
        writer.writerow(row)


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except Exception:
        return default


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def _find_callable(module_name: str, candidates: list[str]) -> Callable[..., Any] | None:
    try:
        module = importlib.import_module(module_name)
    except Exception:
        return None
    for name in candidates:
        fn = getattr(module, name, None)
        if callable(fn):
            return fn
    return None


def _safe_call(fn: Callable[..., Any], progress: bool = False) -> tuple[bool, dict[str, Any], str]:
    call_patterns = [
        {"overwrite": True, "progress": progress, "allow_public_network": True},
        {"overwrite_output": True, "progress": progress, "allow_public_network": True},
        {"overwrite": True, "progress": progress},
        {"overwrite_output": True, "progress": progress},
        {"overwrite": True},
        {},
    ]
    last_error = ""
    for kwargs in call_patterns:
        try:
            out = fn(**kwargs)
            return True, out if isinstance(out, dict) else {"return_value": str(out)}, ""
        except TypeError as exc:
            last_error = repr(exc)
            continue
        except Exception as exc:
            return False, {}, repr(exc)
    return False, {}, last_error or "NO_COMPATIBLE_SIGNATURE"


def _semantic_pass(layer_name: str, ok: bool, payload: dict[str, Any]) -> bool:
    if not ok:
        return False
    key = SEMANTIC_PASS_KEYS.get(layer_name)
    if not key:
        return ok
    return bool(payload.get(key) is True)


def _run_r60_1_public_network(progress: bool = False) -> tuple[bool, dict[str, Any], str]:
    candidate_cmds = [
        [
            sys.executable, "-u", "-m", "data.institutional_market_data_engine_r60_1",
            "--allow-public-network", "--overwrite", "--progress",
        ],
        [
            sys.executable, "-u", "-m", "data.institutional_market_data_engine_r60_1",
            "--allow-public-network", "--overwrite-output", "--progress",
        ],
        [
            sys.executable, "-u", "-m", "data.institutional_market_data_engine_r60_1",
            "--allow-public-network", "--progress",
        ],
    ]
    errors: list[str] = []
    for cmd in candidate_cmds:
        proc = subprocess.run(cmd, text=True, capture_output=True)
        payload = _read_json(R60_1_PATH)
        if progress and proc.stdout:
            print(proc.stdout[-2000:], flush=True)
        if proc.returncode == 0 and payload:
            return bool(payload.get("r60_1_passed") is True), payload, ""
        errors.append(f"cmd={' '.join(cmd)} returncode={proc.returncode} stderr={proc.stderr[-1000:]}")

    fn = _find_callable(
        "data.institutional_market_data_engine_r60_1",
        ["run_market_data_engine", "run_default_market_data_engine", "run_market_data_engine_v2", "run_default_market_data_engine_v2"],
    )
    if fn is not None:
        ok, payload, err = _safe_call(fn, progress=progress)
        payload = payload or _read_json(R60_1_PATH)
        return bool(ok and payload.get("r60_1_passed") is True), payload, err

    return False, _read_json(R60_1_PATH), " | ".join(errors)


def run_layer(layer_name: str, progress: bool = False) -> dict[str, Any]:
    if layer_name == "r60.1_market_data_engine":
        ok, payload, err = _run_r60_1_public_network(progress=progress)
        return {
            "layer_name": layer_name,
            "module_name": "data.institutional_market_data_engine_r60_1",
            "status": "COMPLETED" if payload else "ERROR",
            "passed": bool(ok),
            "semantic_pass_key": "r60_1_passed",
            "error": err,
            "summary": payload,
        }

    registry = {
        "r60.2_regime_classifier": (
            "data.institutional_regime_classifier_r60_2",
            ["run_regime_classifier"],
        ),
        "r60.3_signal_generator": (
            "data.institutional_signal_generator_r60_3",
            ["run_signal_generator", "run_signal_scores", "build_signal_scores"],
        ),
        "r60.4_entry_quality_gate": (
            "data.institutional_entry_quality_gate_r60_4",
            ["run_entry_quality_gate"],
        ),
        "r60.8_true_indicator_engine": (
            "data.institutional_true_indicator_engine_r60_8_r1",
            ["run_true_indicator_engine", "run_true_indicator_hardening", "run_indicator_engine", "run"],
        ),
        "r60.4-r1_true_rsi_entry_gate": (
            "data.institutional_entry_quality_gate_true_rsi_r60_4_r1",
            ["run_entry_gate_true_rsi_integration"],
        ),
        "r60.4-r2_adaptive_entry_refinement": (
            "data.institutional_entry_refinement_r60_4_r2",
            ["run_entry_refinement"],
        ),
        "r60.6-r1_atr_timing_contract": (
            "data.institutional_atr_timing_contract_r60_6_r1",
            ["run_atr_timing_contract", "run_atr_timing_integration", "run"],
        ),
        "r60.5-r1_portfolio_risk": (
            "data.institutional_portfolio_risk_manager_r60_5_r1",
            ["run_portfolio_risk_manager_r1", "run_portfolio_risk_r1", "run_portfolio_risk", "run"],
        ),
        "r60.7-r1_dry_cycle_rerun": (
            "data.institutional_dry_cycle_rerun_r60_7_r1",
            ["run_dry_cycle_rerun", "run_dry_cycle_r1", "run"],
        ),
    }
    module_name, candidates = registry[layer_name]
    fn = _find_callable(module_name, candidates)
    if fn is None:
        return {
            "layer_name": layer_name,
            "module_name": module_name,
            "status": "MISSING_CALLABLE",
            "passed": False,
            "semantic_pass_key": SEMANTIC_PASS_KEYS.get(layer_name),
            "error": "No compatible callable found",
            "summary": {},
        }
    ok, payload, err = _safe_call(fn, progress=progress)
    semantic_ok = _semantic_pass(layer_name, ok, payload)
    return {
        "layer_name": layer_name,
        "module_name": module_name,
        "status": "COMPLETED" if ok else "ERROR",
        "passed": bool(semantic_ok),
        "semantic_pass_key": SEMANTIC_PASS_KEYS.get(layer_name),
        "raw_callable_completed": bool(ok),
        "error": err,
        "summary": payload,
    }


def _top_candidate(entry: dict[str, Any], portfolio: dict[str, Any], atr: dict[str, Any]) -> dict[str, Any]:
    return (
        portfolio.get("top_portfolio_candidate")
        or atr.get("top_approved_position_plan")
        or entry.get("top_approved_entry")
        or {}
    )


def build_bound_candidate_contract(decision: dict[str, Any]) -> dict[str, Any]:
    contract = {
        "contract_status": "R60_15_BOUND_CANDIDATE_CONTRACT_CREATED",
        "contract_version": VERSION,
        "created_utc": utc_now(),
        "candidate_symbol": decision.get("candidate_symbol"),
        "candidate_edge_type": decision.get("candidate_edge_type"),
        "candidate_direction": decision.get("candidate_direction"),
        "candidate_allocation_usd": decision.get("candidate_allocation_usd"),
        "candidate_risk_heat_usd": decision.get("candidate_risk_heat_usd"),
        "resolved_regime": decision.get("resolved_regime"),
        "regime_confidence": decision.get("regime_confidence"),
        "source_pipeline_approved": decision.get("pipeline_approved"),
        "source_dry_candidate_carry_forward": decision.get("dry_candidate_carry_forward"),
        "r60_14_unbound_delegation_allowed": False,
        "candidate_handoff_guard_enabled": True,
        "required_runtime_match_fields": ["symbol", "edge_type", "direction"],
        "paper_only": True,
        "public_data_only": True,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
    }
    _write_json(BOUND_CANDIDATE_CONTRACT_PATH, contract)
    return contract


def evaluate_pre_entry_decision(layer_reports: list[dict[str, Any]]) -> dict[str, Any]:
    r60_1 = _read_json(R60_1_PATH)
    regime = _read_json(R60_2_PATH)
    signals = _read_json(R60_3_PATH)
    entry = _read_json(R60_4_R2_PATH)
    portfolio = _read_json(R60_5_R1_PATH)
    atr = _read_json(R60_6_R1_PATH)
    dry = _read_json(R60_7_R1_PATH)

    blockers: list[str] = []
    failed_layers = [r.get("layer_name") for r in layer_reports if not r.get("passed")]
    if failed_layers:
        blockers.append("FRESH_PIPELINE_LAYER_SEMANTIC_FAILURE:" + ",".join(str(x) for x in failed_layers))

    resolved_regime = str(
        entry.get("resolved_regime")
        or regime.get("resolved_regime")
        or portfolio.get("resolved_regime")
        or dry.get("resolved_regime")
        or "UNKNOWN"
    )

    if not r60_1.get("r60_1_passed"):
        blockers.append("R60_1_MARKET_DATA_NOT_PASSED")
    if not regime.get("r60_2_passed"):
        blockers.append("R60_2_REGIME_NOT_PASSED")
    if resolved_regime not in ALLOWED_LONG_REGIMES:
        blockers.append(f"REGIME_NOT_ALLOWED_FOR_TREND_BULL_LONG:{resolved_regime}")

    if not signals.get("r60_3_passed"):
        blockers.append("R60_3_SIGNAL_NOT_PASSED")
    if _as_int(signals.get("edge_signal_count")) <= 0:
        blockers.append("NO_EDGE_SIGNALS_AFTER_R60_3")

    if not entry.get("r60_4_r2_passed"):
        blockers.append("R60_4_R2_ENTRY_GATE_NOT_PASSED")
    if _as_int(entry.get("entry_approved_review_only_count")) <= 0:
        blockers.append("NO_ENTRY_APPROVED_AFTER_R60_4_R2")

    if not atr.get("r60_6_r1_passed"):
        blockers.append("R60_6_R1_ATR_TIMING_NOT_PASSED")
    if _as_int(atr.get("approved_position_plan_count")) <= 0:
        blockers.append("NO_POSITION_PLAN_APPROVED_AFTER_R60_6_R1")

    if not portfolio.get("r60_5_r1_passed"):
        blockers.append("R60_5_R1_PORTFOLIO_RISK_NOT_PASSED")
    if _as_int(portfolio.get("portfolio_approved_review_only_count")) <= 0:
        blockers.append("NO_PORTFOLIO_APPROVED_AFTER_R60_5_R1")

    if not dry.get("r60_7_r1_passed"):
        blockers.append("R60_7_R1_DRY_CYCLE_NOT_PASSED")
    if not bool(dry.get("dry_candidate_carry_forward")):
        blockers.append("DRY_CANDIDATE_NOT_CARRIED_FORWARD")

    candidate = _top_candidate(entry, portfolio, atr)
    if not candidate:
        blockers.append("NO_TOP_APPROVED_CANDIDATE_AVAILABLE")

    approved = len(blockers) == 0
    return {
        "timestamp_utc": utc_now(),
        "resolved_regime": resolved_regime,
        "regime_confidence": regime.get("regime_confidence", entry.get("regime_confidence")),
        "signal_top_score": (signals.get("top_edge") or {}).get("signal_score"),
        "entry_approved_review_only_count": _as_int(entry.get("entry_approved_review_only_count")),
        "approved_position_plan_count": _as_int(atr.get("approved_position_plan_count")),
        "portfolio_approved_review_only_count": _as_int(portfolio.get("portfolio_approved_review_only_count")),
        "dry_candidate_carry_forward": bool(dry.get("dry_candidate_carry_forward")),
        "failed_semantic_layers": failed_layers,
        "pipeline_approved": approved,
        "pipeline_decision": "APPROVED" if approved else "REJECTED",
        "rejection_reasons": blockers,
        "candidate_symbol": candidate.get("symbol"),
        "candidate_edge_type": candidate.get("edge_type"),
        "candidate_direction": candidate.get("direction"),
        "candidate_allocation_usd": candidate.get("proposed_allocation_usd"),
        "candidate_risk_heat_usd": candidate.get("estimated_risk_heat_usd"),
    }


def compare_candidate_to_r60_14(contract: dict[str, Any]) -> dict[str, Any]:
    status = _read_json(R60_14_STATUS_PATH)
    state = _read_json(R60_14_POSITION_STATE_PATH)
    observed = {}
    for src in (status, state):
        for key in ["symbol", "edge_type", "direction", "entry_price", "entry_reference_price", "open_observation_count", "closed_observation_count", "final_position_state"]:
            if key in src and key not in observed:
                observed[key] = src.get(key)

    expected = {
        "symbol": contract.get("candidate_symbol"),
        "edge_type": contract.get("candidate_edge_type"),
        "direction": contract.get("candidate_direction"),
    }
    mismatch_fields = []
    for field, expected_value in expected.items():
        observed_value = observed.get(field)
        if expected_value and observed_value and str(expected_value) != str(observed_value):
            mismatch_fields.append(field)

    open_count = _as_int(observed.get("open_observation_count"), 1 if observed.get("symbol") else 0)
    mismatch_detected = bool(mismatch_fields and open_count > 0)
    report = {
        "handoff_guard_status": "R60_15_HF3_CANDIDATE_HANDOFF_GUARD_COMPLETED",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "expected_candidate": expected,
        "observed_r60_14": observed,
        "mismatch_fields": mismatch_fields,
        "candidate_handoff_match": not mismatch_detected,
        "invalid_unbound_r60_14_observation_detected": mismatch_detected,
        "ignore_current_r60_14_open_observation": mismatch_detected,
        "next_step_allowed": "R60_14_BOUND_CANDIDATE_CONSUMER_REQUIRED" if mismatch_detected else "R60_15_BOUND_CANDIDATE_CONTRACT_READY",
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
    }
    _write_json(HANDOFF_GUARD_REPORT_PATH, report)
    return report


def run(
    cycles: int = 60,
    sleep_seconds: float = 60.0,
    precheck_cycles: int = 1,
    progress: bool = False,
    dry_run_no_delegate: bool = False,
    allow_unbound_r60_14_delegation: bool = False,
    guard_only: bool = False,
) -> dict[str, Any]:
    R60_ROOT.mkdir(parents=True, exist_ok=True)

    if guard_only:
        contract = _read_json(BOUND_CANDIDATE_CONTRACT_PATH)
        guard = compare_candidate_to_r60_14(contract)
        if progress:
            print(json.dumps(guard, indent=2, sort_keys=True), flush=True)
        return guard

    layer_reports: list[dict[str, Any]] = []
    for layer in REQUIRED_LAYER_SEQUENCE:
        rep = run_layer(layer, progress=progress)
        layer_reports.append(rep)
        if progress:
            print(f"r60.15-hf3 layer={layer} status={rep['status']} semantic_passed={rep['passed']}", flush=True)

    decision = evaluate_pre_entry_decision(layer_reports)
    candidate_contract = {}
    handoff_guard_report = {}
    paper_observation_opened = False
    delegation_report: dict[str, Any] = {}

    if decision["pipeline_approved"]:
        candidate_contract = build_bound_candidate_contract(decision)

    ledger_row = {
        "timestamp_utc": decision["timestamp_utc"],
        "resolved_regime": decision["resolved_regime"],
        "regime_confidence": decision.get("regime_confidence"),
        "signal_top_score": decision.get("signal_top_score"),
        "entry_approved_review_only_count": decision["entry_approved_review_only_count"],
        "approved_position_plan_count": decision["approved_position_plan_count"],
        "portfolio_approved_review_only_count": decision["portfolio_approved_review_only_count"],
        "dry_candidate_carry_forward": decision["dry_candidate_carry_forward"],
        "pipeline_decision": decision["pipeline_decision"],
        "failed_semantic_layers": "|".join(decision["failed_semantic_layers"]),
        "rejection_reasons": "|".join(decision["rejection_reasons"]),
        "candidate_symbol": decision.get("candidate_symbol"),
        "candidate_edge_type": decision.get("candidate_edge_type"),
        "candidate_direction": decision.get("candidate_direction"),
        "paper_observation_opened": False,
        "r60_14_unbound_delegation_blocked": False,
    }

    if decision["pipeline_approved"] and allow_unbound_r60_14_delegation:
        # This is intentionally off by default. It exists only for compatibility diagnostics.
        cmd = [
            sys.executable, "-u", "-m", "data.live_public_paper_observation_data_collection_r60_14",
            "--cycles", str(cycles), "--sleep-seconds", str(sleep_seconds), "--progress",
        ]
        proc = subprocess.run(cmd, text=True, capture_output=True)
        delegation_report = {
            "command": " ".join(cmd),
            "returncode": proc.returncode,
            "stdout_tail": proc.stdout[-4000:],
            "stderr_tail": proc.stderr[-4000:],
            "delegated": proc.returncode == 0,
            "unsafe_unbound_delegation_used": True,
        }
        handoff_guard_report = compare_candidate_to_r60_14(candidate_contract)
        paper_observation_opened = bool(delegation_report.get("delegated")) and bool(handoff_guard_report.get("candidate_handoff_match"))
        ledger_row["paper_observation_opened"] = paper_observation_opened
    elif decision["pipeline_approved"]:
        delegation_report = {
            "delegated": False,
            "reason": "R60_14_UNBOUND_DELEGATION_BLOCKED_BY_HF3_HANDOFF_GUARD",
        }
        ledger_row["r60_14_unbound_delegation_blocked"] = True
    else:
        delegation_report = {"delegated": False, "reason": "PIPELINE_REJECTED_WAIT_NEXT_CYCLE"}

    _append_csv(PRE_ENTRY_LEDGER_PATH, ledger_row)

    if decision["pipeline_approved"] and not allow_unbound_r60_14_delegation:
        status_decision = "R60_15_PIPELINE_APPROVED_BOUND_CANDIDATE_CONTRACT_CREATED_R60_14_UNBOUND_DELEGATION_BLOCKED"
        next_step = "R60_14_BOUND_CANDIDATE_CONSUMER_REQUIRED"
    elif paper_observation_opened:
        status_decision = "R60_15_PIPELINE_APPROVED_R60_14_BOUND_MATCH_VERIFIED_NO_ORDERS"
        next_step = "RUN_R60_15_BOUND_OBSERVATION_LOOP_UNTIL_VALID_CLOSED_OBSERVATIONS"
    elif not decision["pipeline_approved"]:
        status_decision = "R60_15_PIPELINE_REJECTED_NO_OBSERVATION_OPENED_WAIT_NEXT_CYCLE"
        next_step = "WAIT_AND_RECHECK_FRESH_PIPELINE_NEXT_CYCLE"
    else:
        status_decision = "R60_15_PIPELINE_APPROVED_BUT_HANDOFF_GUARD_BLOCKED_OBSERVATION"
        next_step = "R60_14_BOUND_CANDIDATE_CONSUMER_REQUIRED"

    report = {
        "r60_15_status": "R60_15_PRE_ENTRY_PIPELINE_BINDING_CANDIDATE_HANDOFF_GUARD_HF3_COMPLETED",
        "r60_15_decision": status_decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "fresh_pipeline_ran_before_entry": True,
        "public_network_allowed_for_r60_1_precheck": True,
        "semantic_layer_pass_enforced": True,
        "candidate_handoff_guard_enabled": True,
        "r60_14_unbound_delegation_allowed": bool(allow_unbound_r60_14_delegation),
        "r60_14_unbound_delegation_blocked": bool(decision["pipeline_approved"] and not allow_unbound_r60_14_delegation),
        "bound_candidate_contract_created": bool(candidate_contract),
        "bound_candidate_contract_path": str(BOUND_CANDIDATE_CONTRACT_PATH),
        "required_layer_sequence": REQUIRED_LAYER_SEQUENCE,
        "layer_reports": layer_reports,
        "pre_entry_decision": decision,
        "pipeline_approved": decision["pipeline_approved"],
        "paper_observation_opened": paper_observation_opened,
        "r60_14_delegation": delegation_report,
        "handoff_guard_report": handoff_guard_report,
        "entry_from_cached_regime_allowed": False,
        "entry_without_r60_7_r1_approval_allowed": False,
        "wait_next_cycle_on_rejection": True,
        "dry_run_no_delegate": dry_run_no_delegate,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "paper_only": True,
        "public_data_only": True,
        "api_key_required": False,
        "api_key_used": False,
        "real_credentials_loaded": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "r60_15_passed": True,
        "next_step_allowed": next_step,
        "blocker_summary": [],
    }

    _write_json(PRE_ENTRY_REPORT_PATH, report)
    _write_json(LATEST_STATUS_PATH, report)

    if progress:
        print(json.dumps(report, indent=2, sort_keys=True), flush=True)
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--cycles", type=int, default=60)
    parser.add_argument("--sleep-seconds", type=float, default=60.0)
    parser.add_argument("--precheck-cycles", type=int, default=1)
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--dry-run-no-delegate", action="store_true")
    parser.add_argument("--allow-unbound-r60-14-delegation", action="store_true")
    parser.add_argument("--guard-only", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    run(
        cycles=args.cycles,
        sleep_seconds=args.sleep_seconds,
        precheck_cycles=args.precheck_cycles,
        progress=args.progress,
        dry_run_no_delegate=args.dry_run_no_delegate,
        allow_unbound_r60_14_delegation=args.allow_unbound_r60_14_delegation,
        guard_only=args.guard_only,
    )


if __name__ == "__main__":
    main()
