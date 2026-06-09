from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.40-r13.15-r1"
STEP_NAME = "Candidate State Attribution Repair / Market-State Recovery for Final Candidates"

DEFAULT_R13_14_DIR = Path("memory/calibrated_full_lifecycle_rerun")
DEFAULT_R13_13_DIR = Path("memory/calibrated_lifecycle_replay_review")
DEFAULT_R13_10_DIR = Path("memory/runtime_component_telemetry_review_rerun_on_patched_source")
DEFAULT_R13_11_R2_DIR = Path("memory/entry_engine_runtime_source_patch_validation_rerun")
DEFAULT_BASE_LIFECYCLE_DIR = Path("memory/virtual_trader_full_lifecycle_replay")
DEFAULT_OUTPUT_DIR = Path("memory/candidate_state_attribution_repair")

STATUS_COMPLETED = "CANDIDATE_STATE_ATTRIBUTION_REPAIR_COMPLETED"
DECISION_READY = "CANDIDATE_STATE_ATTRIBUTION_REPAIR_READY_FOR_QUALITY_RERUN"
DECISION_HELD = "CANDIDATE_STATE_ATTRIBUTION_REPAIR_HELD_FOR_SOURCE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "paper_execution_enabled": False,
    "paper_order_request_created": False,
    "market_close_order_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "network_used": False,
    "leverage_activation_allowed": False,
    "paperbroker_activation_allowed": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

STATE_KEYS = [
    "market_state",
    "recovered_market_state",
    "state_label",
    "market_regime",
    "regime",
    "regime_label",
    "market_state_label",
]

DEFAULT_CONFIG = {
    "expected_full_record_count": 5000,
    "minimum_final_candidate_count": 20,
    "maximum_unknown_state_share_percent": 0.0,
    "minimum_recovery_rate_percent": 90.0,
    "minimum_recovered_candidate_state_count": 1,
}


@dataclass(frozen=True)
class StateRecoverySourceRecord:
    lifecycle_id: str
    recovered_market_state: str
    source_name: str
    source_priority: int


@dataclass(frozen=True)
class CandidateStateRepairRecord:
    lifecycle_id: str
    symbol: str
    timeframe: str
    original_market_state: str
    recovered_market_state: str
    market_state_repair_source: str
    market_state_repaired: bool
    calibrated_entry_score: float
    selected_threshold: float
    final_candidate: bool
    calibration_id: str


@dataclass(frozen=True)
class CandidateStateDistributionRecord:
    market_state: str
    candidate_count: int
    candidate_share_percent: float
    avg_score: float
    min_score: float
    max_score: float


@dataclass(frozen=True)
class CandidateStateRepairGate:
    gate_name: str
    passed: bool
    observed_value: float
    required_value: float
    detail: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        out = float(value)
        if math.isnan(out) or math.isinf(out):
            return default
        return out
    except Exception:
        return default


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _safe_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "ready", "passed", "pass", "approved"}:
        return True
    if text in {"false", "0", "no", "blocked", "failed", "fail", "rejected"}:
        return False
    return default


def _is_unknown_state(value: Any) -> bool:
    text = _safe_str(value, "UNKNOWN_STATE").strip().upper()
    return text in {"", "UNKNOWN", "UNKNOWN_STATE", "NONE", "NULL", "N/A"}


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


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


def _extract_state(row: Dict[str, Any]) -> str:
    for key in STATE_KEYS:
        if key in row and not _is_unknown_state(row.get(key)):
            return _safe_str(row.get(key))
    return "UNKNOWN_STATE"


def _extract_lifecycle_id(row: Dict[str, Any], idx: int) -> str:
    return _safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}")


def collect_state_sources(
    r13_13_dir: Path,
    r13_10_dir: Path,
    r13_11_r2_dir: Path,
    base_lifecycle_dir: Path,
) -> Dict[str, StateRecoverySourceRecord]:
    sources = [
        ("r13_13_calibrated_lifecycle_review", 1, r13_13_dir / "calibrated_lifecycle_replay_records.csv"),
        ("r13_10_runtime_component_telemetry", 2, r13_10_dir / "runtime_component_telemetry_review_records.csv"),
        ("r13_11_r2_runtime_source_patch", 3, r13_11_r2_dir / "runtime_source_patch_validation_records.csv"),
        ("base_virtual_trader_lifecycle", 4, base_lifecycle_dir / "virtual_trader_full_lifecycle_replay_records.csv"),
    ]
    recovered: Dict[str, StateRecoverySourceRecord] = {}
    for source_name, priority, path in sources:
        for idx, row in enumerate(_read_csv(path)):
            lifecycle_id = _extract_lifecycle_id(row, idx)
            state = _extract_state(row)
            if _is_unknown_state(state):
                continue
            current = recovered.get(lifecycle_id)
            if current is None or priority < current.source_priority:
                recovered[lifecycle_id] = StateRecoverySourceRecord(
                    lifecycle_id=lifecycle_id,
                    recovered_market_state=state,
                    source_name=source_name,
                    source_priority=priority,
                )
    return recovered


def repair_candidate_states(
    full_lifecycle_rows: List[Dict[str, Any]],
    state_sources: Dict[str, StateRecoverySourceRecord],
) -> List[CandidateStateRepairRecord]:
    repaired: List[CandidateStateRepairRecord] = []
    for idx, row in enumerate(full_lifecycle_rows):
        lifecycle_id = _extract_lifecycle_id(row, idx)
        original_state = _safe_str(row.get("market_state"), "UNKNOWN_STATE")
        source = state_sources.get(lifecycle_id)
        recovered_state = original_state
        repair_source = "original_calibrated_full_lifecycle"
        market_state_repaired = False

        if _is_unknown_state(original_state) and source is not None:
            recovered_state = source.recovered_market_state
            repair_source = source.source_name
            market_state_repaired = True
        elif not _is_unknown_state(original_state):
            recovered_state = original_state

        repaired.append(CandidateStateRepairRecord(
            lifecycle_id=lifecycle_id,
            symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            original_market_state=original_state,
            recovered_market_state=recovered_state,
            market_state_repair_source=repair_source,
            market_state_repaired=market_state_repaired,
            calibrated_entry_score=_safe_float(row.get("calibrated_entry_score"), 0.0),
            selected_threshold=_safe_float(row.get("selected_threshold"), 0.0),
            final_candidate=_safe_bool(row.get("final_candidate"), False),
            calibration_id=_safe_str(row.get("calibration_id"), "UNKNOWN_CALIBRATION"),
        ))
    return repaired


def build_candidate_state_distribution(repaired_rows: List[CandidateStateRepairRecord]) -> List[CandidateStateDistributionRecord]:
    candidates = [row for row in repaired_rows if row.final_candidate]
    grouped: Dict[str, List[CandidateStateRepairRecord]] = {}
    for row in candidates:
        grouped.setdefault(row.recovered_market_state, []).append(row)

    total = max(len(candidates), 1)
    out: List[CandidateStateDistributionRecord] = []
    for state, rows in sorted(grouped.items(), key=lambda item: (-len(item[1]), item[0])):
        scores = [row.calibrated_entry_score for row in rows]
        out.append(CandidateStateDistributionRecord(
            market_state=state,
            candidate_count=len(rows),
            candidate_share_percent=round(len(rows) / total * 100.0, 10),
            avg_score=round(mean(scores), 10) if scores else 0.0,
            min_score=round(min(scores), 10) if scores else 0.0,
            max_score=round(max(scores), 10) if scores else 0.0,
        ))
    return out


def build_repair_gates(
    repaired_rows: List[CandidateStateRepairRecord],
    distribution: List[CandidateStateDistributionRecord],
    config: Dict[str, float],
) -> List[CandidateStateRepairGate]:
    total = len(repaired_rows)
    candidates = [row for row in repaired_rows if row.final_candidate]
    candidate_count = len(candidates)
    unknown_candidates = sum(1 for row in candidates if _is_unknown_state(row.recovered_market_state))
    originally_unknown_candidates = sum(1 for row in candidates if _is_unknown_state(row.original_market_state))
    repaired_candidates = sum(1 for row in candidates if row.market_state_repaired)
    unknown_share = unknown_candidates / max(candidate_count, 1) * 100.0
    recovery_rate = repaired_candidates / max(originally_unknown_candidates, 1) * 100.0 if originally_unknown_candidates else 100.0
    state_count = len(distribution)

    return [
        CandidateStateRepairGate(
            "FULL_RECORD_COUNT",
            total == config["expected_full_record_count"],
            float(total),
            float(config["expected_full_record_count"]),
            "Full lifecycle record count must remain unchanged.",
        ),
        CandidateStateRepairGate(
            "FINAL_CANDIDATE_COUNT",
            candidate_count >= config["minimum_final_candidate_count"],
            float(candidate_count),
            float(config["minimum_final_candidate_count"]),
            "Final candidate count must remain enough after state repair.",
        ),
        CandidateStateRepairGate(
            "UNKNOWN_STATE_SHARE",
            unknown_share <= config["maximum_unknown_state_share_percent"],
            round(unknown_share, 10),
            float(config["maximum_unknown_state_share_percent"]),
            "Unknown state share among final candidates must be removed.",
        ),
        CandidateStateRepairGate(
            "STATE_RECOVERY_RATE",
            recovery_rate >= config["minimum_recovery_rate_percent"],
            round(recovery_rate, 10),
            float(config["minimum_recovery_rate_percent"]),
            "Most originally unknown final candidates must recover state labels.",
        ),
        CandidateStateRepairGate(
            "RECOVERED_STATE_COUNT",
            state_count >= config["minimum_recovered_candidate_state_count"],
            float(state_count),
            float(config["minimum_recovered_candidate_state_count"]),
            "At least one recovered candidate state must exist.",
        ),
    ]


def run_candidate_state_attribution_repair(
    r13_14_dir: Path | str = DEFAULT_R13_14_DIR,
    r13_13_dir: Path | str = DEFAULT_R13_13_DIR,
    r13_10_dir: Path | str = DEFAULT_R13_10_DIR,
    r13_11_r2_dir: Path | str = DEFAULT_R13_11_R2_DIR,
    base_lifecycle_dir: Path | str = DEFAULT_BASE_LIFECYCLE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    r13_14_dir = Path(r13_14_dir)
    r13_13_dir = Path(r13_13_dir)
    r13_10_dir = Path(r13_10_dir)
    r13_11_r2_dir = Path(r13_11_r2_dir)
    base_lifecycle_dir = Path(base_lifecycle_dir)
    output_dir = Path(output_dir)

    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    active_config = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in active_config:
                active_config[key] = _safe_float(value, active_config[key])

    source_r13_15 = _read_json(Path("memory/final_candidate_quality_review/final_candidate_quality_review_report.json"))
    source_r13_14 = _read_json(r13_14_dir / "calibrated_full_lifecycle_rerun_report.json")
    full_rows = _read_csv(r13_14_dir / "calibrated_full_lifecycle_records.csv")
    state_sources = collect_state_sources(r13_13_dir, r13_10_dir, r13_11_r2_dir, base_lifecycle_dir)
    repaired = repair_candidate_states(full_rows, state_sources)
    distribution = build_candidate_state_distribution(repaired)
    gates = build_repair_gates(repaired, distribution, active_config)

    _write_csv(output_dir / "candidate_state_repaired_lifecycle_records.csv", [asdict(item) for item in repaired])
    _write_csv(output_dir / "candidate_state_recovery_sources.csv", [asdict(item) for item in state_sources.values()])
    _write_csv(output_dir / "candidate_state_distribution_after_repair.csv", [asdict(item) for item in distribution])
    _write_csv(output_dir / "candidate_state_repair_gates.csv", [asdict(item) for item in gates])

    total = len(repaired)
    candidates = [row for row in repaired if row.final_candidate]
    candidate_count = len(candidates)
    originally_unknown_candidates = sum(1 for row in candidates if _is_unknown_state(row.original_market_state))
    unknown_after = sum(1 for row in candidates if _is_unknown_state(row.recovered_market_state))
    repaired_candidates = sum(1 for row in candidates if row.market_state_repaired)
    unknown_before_share = originally_unknown_candidates / max(candidate_count, 1) * 100.0
    unknown_after_share = unknown_after / max(candidate_count, 1) * 100.0
    recovery_rate = repaired_candidates / max(originally_unknown_candidates, 1) * 100.0 if originally_unknown_candidates else 100.0
    state_count = len(distribution)
    dominant_state = distribution[0].market_state if distribution else "NONE"
    top_state_share = distribution[0].candidate_share_percent if distribution else 0.0
    gate_fail_count = sum(1 for gate in gates if not gate.passed)

    blockers: List[str] = []
    if source_r13_14 and not source_r13_14.get("next_candidate_quality_review_required", False):
        blockers.append("SOURCE_R13_14_NOT_READY_FOR_STATE_REPAIR")
    if total != int(active_config["expected_full_record_count"]):
        blockers.append("FULL_RECORD_COUNT_MISMATCH")
    if candidate_count < active_config["minimum_final_candidate_count"]:
        blockers.append("INSUFFICIENT_FINAL_CANDIDATES")
    if unknown_after_share > active_config["maximum_unknown_state_share_percent"]:
        blockers.append("UNKNOWN_STATE_REMAINING_AFTER_REPAIR")
    if recovery_rate < active_config["minimum_recovery_rate_percent"]:
        blockers.append("STATE_RECOVERY_RATE_TOO_LOW")
    if gate_fail_count > 0:
        blockers.append("STATE_REPAIR_GATE_FAILURES_PRESENT")

    ready = not blockers

    report = {
        "candidate_state_attribution_repair_status": STATUS_COMPLETED,
        "candidate_state_attribution_repair_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r13_15_report_loaded": bool(source_r13_15),
        "source_r13_15_decision": source_r13_15.get("final_candidate_quality_review_decision"),
        "source_r13_14_report_loaded": bool(source_r13_14),
        "source_r13_14_decision": source_r13_14.get("calibrated_full_lifecycle_rerun_decision"),
        "full_lifecycle_record_count": total,
        "record_count_matches_expected": total == int(active_config["expected_full_record_count"]),
        "state_source_record_count": len(state_sources),
        "state_repaired_records_created": bool(repaired),
        "final_candidate_count": candidate_count,
        "originally_unknown_final_candidate_count": originally_unknown_candidates,
        "unknown_final_candidate_count_after_repair": unknown_after,
        "unknown_state_share_before_repair_percent": round(unknown_before_share, 10),
        "unknown_state_share_after_repair_percent": round(unknown_after_share, 10),
        "market_state_repaired_candidate_count": repaired_candidates,
        "market_state_recovery_rate_percent": round(recovery_rate, 10),
        "candidate_state_distribution_created": bool(distribution),
        "candidate_state_count_after_repair": state_count,
        "dominant_state_after_repair": dominant_state,
        "top_state_share_after_repair_percent": round(top_state_share, 10),
        "repair_gate_count": len(gates),
        "repair_gate_fail_count": gate_fail_count,
        "candidate_state_attribution_repair_passed": ready,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_candidate_quality_rerun_required": ready,
        "next_diversification_review_required": ready,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "candidate_state_attribution_repair_report.json", report)

    if progress:
        for key in [
            "candidate_state_attribution_repair_status",
            "candidate_state_attribution_repair_decision",
            "version",
            "source_r13_15_decision",
            "source_r13_14_decision",
            "full_lifecycle_record_count",
            "record_count_matches_expected",
            "state_source_record_count",
            "final_candidate_count",
            "originally_unknown_final_candidate_count",
            "unknown_final_candidate_count_after_repair",
            "unknown_state_share_before_repair_percent",
            "unknown_state_share_after_repair_percent",
            "market_state_repaired_candidate_count",
            "market_state_recovery_rate_percent",
            "candidate_state_count_after_repair",
            "dominant_state_after_repair",
            "top_state_share_after_repair_percent",
            "repair_gate_fail_count",
            "candidate_state_attribution_repair_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_candidate_quality_rerun_required",
            "next_diversification_review_required",
            "next_paperbroker_shadow_review_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_candidate_state_attribution_repair(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_candidate_state_attribution_repair(
        r13_14_dir=DEFAULT_R13_14_DIR,
        r13_13_dir=DEFAULT_R13_13_DIR,
        r13_10_dir=DEFAULT_R13_10_DIR,
        r13_11_r2_dir=DEFAULT_R13_11_R2_DIR,
        base_lifecycle_dir=DEFAULT_BASE_LIFECYCLE_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r13-14-dir", default=str(DEFAULT_R13_14_DIR))
    parser.add_argument("--r13-13-dir", default=str(DEFAULT_R13_13_DIR))
    parser.add_argument("--r13-10-dir", default=str(DEFAULT_R13_10_DIR))
    parser.add_argument("--r13-11-r2-dir", default=str(DEFAULT_R13_11_R2_DIR))
    parser.add_argument("--base-lifecycle-dir", default=str(DEFAULT_BASE_LIFECYCLE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_candidate_state_attribution_repair(
        r13_14_dir=Path(args.r13_14_dir),
        r13_13_dir=Path(args.r13_13_dir),
        r13_10_dir=Path(args.r13_10_dir),
        r13_11_r2_dir=Path(args.r13_11_r2_dir),
        base_lifecycle_dir=Path(args.base_lifecycle_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
