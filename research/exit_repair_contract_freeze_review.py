from __future__ import annotations

import argparse
import csv
import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.77-r13.30-r6"
STEP_NAME = "Exit Repair Contract Freeze Review / Combined Balanced Breathing Room / Freeze Only"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_MC_WF_DIR = Path("memory/exit_repair_limited_monte_carlo_walk_forward_review")
DEFAULT_SIM_DIR = Path("memory/exit_logic_repair_candidate_simulation")
DEFAULT_PRECHECK_DIR = Path("memory/exit_repair_robustness_precheck_review")
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_contract_freeze_review")

STATUS_COMPLETED = "EXIT_REPAIR_CONTRACT_FREEZE_REVIEW_COMPLETED"
DECISION_READY = "EXIT_REPAIR_CONTRACT_FREEZE_READY_FOR_SHADOW_REPLAY_CONTRACT_VALIDATION"
DECISION_HELD = "EXIT_REPAIR_CONTRACT_FREEZE_HELD_FOR_SOURCE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "exit_repair_contract_freeze_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "runtime_exit_logic_change_applied": False,
    "exit_logic_change_applied": False,
    "parameter_change_applied": False,
    "config_write_allowed": False,
    "runtime_publish_allowed": False,
    "paper_execution_enabled": False,
    "paper_order_submit_enabled": False,
    "paper_close_order_created": False,
    "paper_close_order_submitted": False,
    "market_close_order_created": False,
    "paper_position_close_submitted": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "network_used": False,
}

REQUIRED_SOURCE_FILES = [
    "exit_repair_limited_monte_carlo_walk_forward_report.json",
    "exit_repair_limited_monte_carlo_runs.csv",
    "exit_repair_limited_walk_forward_windows.csv",
    "exit_repair_limited_stability_summary.csv",
    "exit_repair_limited_mc_wf_gates.csv",
]

CONTRACT_SPEC = {
    "contract_id": "EXIT-REPAIR-CONTRACT-R13-30-R6-COMBINED-BALANCED-BREATHING-ROOM",
    "candidate_id": TARGET_CANDIDATE_ID,
    "candidate_name": "Combined Balanced Breathing Room",
    "contract_scope": "FREEZE_ONLY_NO_RUNTIME_CHANGE_NO_CLOSE_ORDERS_NO_REAL_ORDERS",
    "repair_components": [
        {
            "component_id": "TIME_DECAY_RELAXATION",
            "description": "Tested winner breathing room through longer simulated duration tolerance.",
            "frozen_simulation_policy": "duration_relaxation_allowed_in_shadow_replay_only",
            "runtime_enabled": False,
        },
        {
            "component_id": "ATR_BASED_TRAILING_EXPANSION",
            "description": "Tested wider trailing behavior to reduce noise exits.",
            "frozen_simulation_policy": "atr_trailing_expansion_allowed_in_shadow_replay_only",
            "runtime_enabled": False,
        },
        {
            "component_id": "HOLD_VETO_NOISE_FILTER",
            "description": "Tested stronger close confirmation and HOLD/VETO behavior for weak/noise-like close signals.",
            "frozen_simulation_policy": "hold_veto_noise_filter_allowed_in_shadow_replay_only",
            "runtime_enabled": False,
        },
        {
            "component_id": "COST_AWARE_EXIT_HURDLE",
            "description": "Tested minimum economic edge after fees/slippage before treating an exit as viable.",
            "frozen_simulation_policy": "cost_hurdle_allowed_in_shadow_replay_only",
            "runtime_enabled": False,
        },
    ],
    "activation_state": {
        "shadow_replay_contract_validation_allowed": True,
        "runtime_exit_logic_change_allowed": False,
        "paper_close_order_allowed": False,
        "real_order_allowed": False,
        "live_trading_allowed": False,
    },
    "required_next_validation": "SHADOW_REPLAY_CONTRACT_VALIDATION_NO_RUNTIME_CHANGE",
}


@dataclass(frozen=True)
class FrozenArtifactRecord:
    artifact_name: str
    source_path: str
    frozen_path: str
    exists: bool
    sha256: str
    size_bytes: int


@dataclass(frozen=True)
class ContractGateRecord:
    gate_name: str
    passed: bool
    observed_value: str
    required_value: str
    severity: str
    detail: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def _safe_bool(value: Any, default: bool = False) -> bool:
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "passed", "pass", "ready"}:
        return True
    if text in {"false", "0", "no", "failed", "fail", "held"}:
        return False
    return default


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
    with path.open("r", encoding="utf-8", newline="", errors="ignore") as handle:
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


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def freeze_artifacts(mc_wf_dir: Path, output_dir: Path) -> List[FrozenArtifactRecord]:
    frozen_dir = output_dir / "frozen_artifacts"
    frozen_dir.mkdir(parents=True, exist_ok=True)
    records: List[FrozenArtifactRecord] = []
    for name in REQUIRED_SOURCE_FILES:
        source = mc_wf_dir / name
        frozen = frozen_dir / name
        if source.exists():
            frozen.write_bytes(source.read_bytes())
            records.append(FrozenArtifactRecord(
                artifact_name=name,
                source_path=str(source),
                frozen_path=str(frozen),
                exists=True,
                sha256=_sha256(frozen),
                size_bytes=frozen.stat().st_size,
            ))
        else:
            records.append(FrozenArtifactRecord(
                artifact_name=name,
                source_path=str(source),
                frozen_path=str(frozen),
                exists=False,
                sha256="",
                size_bytes=0,
            ))
    return records


def build_contract_spec(mc_wf_report: Dict[str, Any], precheck_report: Dict[str, Any]) -> Dict[str, Any]:
    spec = dict(CONTRACT_SPEC)
    spec["frozen_at_utc"] = _now()
    spec["source_versions"] = {
        "limited_mc_wf_version": mc_wf_report.get("version"),
        "precheck_version": precheck_report.get("version"),
    }
    spec["source_performance_snapshot"] = {
        "target_net_pnl_usd": mc_wf_report.get("target_net_pnl_usd"),
        "target_profit_factor": mc_wf_report.get("target_profit_factor"),
        "target_average_net_bps": mc_wf_report.get("target_average_net_bps"),
        "target_average_r": mc_wf_report.get("target_average_r"),
        "target_win_rate_percent": mc_wf_report.get("target_win_rate_percent"),
        "monte_carlo_run_count": mc_wf_report.get("monte_carlo_run_count"),
        "mc_pass_share_percent": mc_wf_report.get("mc_pass_share_percent"),
        "mc_positive_share_percent": mc_wf_report.get("mc_positive_share_percent"),
        "mc_decision_flip_percent": mc_wf_report.get("mc_decision_flip_percent"),
        "walk_forward_window_count": mc_wf_report.get("walk_forward_window_count"),
        "wf_pass_share_percent": mc_wf_report.get("wf_pass_share_percent"),
        "wf_positive_share_percent": mc_wf_report.get("wf_positive_share_percent"),
        "wf_top_window_pnl_concentration_percent": mc_wf_report.get("wf_top_window_pnl_concentration_percent"),
    }
    spec["governance"] = {
        **NO_EXECUTION_FLAGS,
        "frozen_contract_is_not_runtime_activation": True,
        "risk_final_authority": True,
    }
    return spec


def build_replay_instructions(output_dir: Path) -> str:
    content = f"""# Exit Repair Contract Freeze Replay Instructions

Candidate: `{TARGET_CANDIDATE_ID}`

This freeze allows only shadow replay contract validation.

## Required previous step

```powershell
python -u -m research.exit_repair_limited_monte_carlo_walk_forward_review --overwrite --progress
```

## Contract freeze replay

```powershell
python -u -m research.exit_repair_contract_freeze_review --overwrite --progress
```

## Safety

No runtime change.
No parameter change.
No close order.
No real order.
No live trading.
No config write.
"""
    path = output_dir / "EXIT_REPAIR_CONTRACT_FREEZE_REPLAY_INSTRUCTIONS.md"
    path.write_text(content, encoding="utf-8")
    return str(path)


def build_gates(mc_wf_report: Dict[str, Any], precheck_report: Dict[str, Any], artifacts: List[FrozenArtifactRecord], contract_spec: Dict[str, Any]) -> List[ContractGateRecord]:
    missing_artifacts = [a.artifact_name for a in artifacts if not a.exists]
    all_integrity = all(a.exists and bool(a.sha256) and a.size_bytes > 0 for a in artifacts)
    return [
        ContractGateRecord("SOURCE_LIMITED_MC_WF_READY", _safe_str(mc_wf_report.get("exit_repair_limited_monte_carlo_walk_forward_decision")) == "EXIT_REPAIR_LIMITED_MONTE_CARLO_WALK_FORWARD_READY_FOR_EXIT_REPAIR_CONTRACT_FREEZE_REVIEW", _safe_str(mc_wf_report.get("exit_repair_limited_monte_carlo_walk_forward_decision")), "EXIT_REPAIR_LIMITED_MONTE_CARLO_WALK_FORWARD_READY_FOR_EXIT_REPAIR_CONTRACT_FREEZE_REVIEW", "CRITICAL", "r13.30-r5 must be ready."),
        ContractGateRecord("SOURCE_PRECHECK_READY", _safe_str(precheck_report.get("exit_repair_robustness_precheck_decision")) == "EXIT_REPAIR_ROBUSTNESS_PRECHECK_READY_FOR_LIMITED_MONTE_CARLO_WALK_FORWARD_REVIEW", _safe_str(precheck_report.get("exit_repair_robustness_precheck_decision")), "EXIT_REPAIR_ROBUSTNESS_PRECHECK_READY_FOR_LIMITED_MONTE_CARLO_WALK_FORWARD_REVIEW", "HIGH", "r13.30-r4 should be ready."),
        ContractGateRecord("TARGET_CANDIDATE_MATCH", _safe_str(mc_wf_report.get("target_candidate_id")) == TARGET_CANDIDATE_ID, _safe_str(mc_wf_report.get("target_candidate_id")), TARGET_CANDIDATE_ID, "CRITICAL", "Candidate must match frozen contract."),
        ContractGateRecord("MC_WF_PASSED", _safe_bool(mc_wf_report.get("exit_repair_limited_monte_carlo_walk_forward_passed"), False), str(mc_wf_report.get("exit_repair_limited_monte_carlo_walk_forward_passed")), "True", "CRITICAL", "Limited MC/WF must pass."),
        ContractGateRecord("ARTIFACTS_FROZEN", len(missing_artifacts) == 0, ",".join(missing_artifacts) if missing_artifacts else "NONE", "NONE", "CRITICAL", "All required artifacts must be frozen."),
        ContractGateRecord("ARTIFACT_INTEGRITY", all_integrity, str(all_integrity), "True", "CRITICAL", "Frozen artifacts must have hashes and nonzero sizes."),
        ContractGateRecord("CONTRACT_RUNTIME_DISABLED", not contract_spec["activation_state"]["runtime_exit_logic_change_allowed"], str(contract_spec["activation_state"]["runtime_exit_logic_change_allowed"]), "False", "CRITICAL", "Runtime change must remain disabled."),
        ContractGateRecord("CONTRACT_PAPER_CLOSE_DISABLED", not contract_spec["activation_state"]["paper_close_order_allowed"], str(contract_spec["activation_state"]["paper_close_order_allowed"]), "False", "CRITICAL", "Paper close order must remain disabled."),
        ContractGateRecord("CONTRACT_REAL_ORDER_DISABLED", not contract_spec["activation_state"]["real_order_allowed"], str(contract_spec["activation_state"]["real_order_allowed"]), "False", "CRITICAL", "Real orders must remain disabled."),
        ContractGateRecord("NO_RUNTIME_PUBLISH", not _safe_bool(mc_wf_report.get("runtime_publish_allowed"), False), str(mc_wf_report.get("runtime_publish_allowed")), "False", "CRITICAL", "Runtime publish must remain disabled."),
        ContractGateRecord("NO_CONFIG_WRITE", not _safe_bool(mc_wf_report.get("config_write_allowed"), False), str(mc_wf_report.get("config_write_allowed")), "False", "CRITICAL", "Config write must remain disabled."),
    ]


def run_exit_repair_contract_freeze_review(
    mc_wf_dir: Path | str = DEFAULT_MC_WF_DIR,
    precheck_dir: Path | str = DEFAULT_PRECHECK_DIR,
    simulation_dir: Path | str = DEFAULT_SIM_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    mc_wf_dir = Path(mc_wf_dir)
    precheck_dir = Path(precheck_dir)
    simulation_dir = Path(simulation_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
            elif child.is_dir():
                for sub in child.rglob("*"):
                    if sub.is_file():
                        sub.unlink()
                for sub in sorted(child.rglob("*"), reverse=True):
                    if sub.is_dir():
                        sub.rmdir()
                child.rmdir()
    output_dir.mkdir(parents=True, exist_ok=True)

    mc_wf_report = _read_json(mc_wf_dir / "exit_repair_limited_monte_carlo_walk_forward_report.json")
    precheck_report = _read_json(precheck_dir / "exit_repair_robustness_precheck_report.json")
    sim_report = _read_json(simulation_dir / "exit_logic_repair_candidate_simulation_report.json")

    artifacts = freeze_artifacts(mc_wf_dir, output_dir)
    contract_spec = build_contract_spec(mc_wf_report, precheck_report)
    replay_path = build_replay_instructions(output_dir)
    gates = build_gates(mc_wf_report, precheck_report, artifacts, contract_spec)

    _write_json(output_dir / "exit_repair_frozen_contract_spec.json", contract_spec)
    _write_csv(output_dir / "exit_repair_frozen_artifact_manifest.csv", [asdict(row) for row in artifacts])
    _write_csv(output_dir / "exit_repair_contract_freeze_gates.csv", [asdict(row) for row in gates])

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_fail_count:
        blockers.append("CRITICAL_EXIT_REPAIR_CONTRACT_FREEZE_GATE_FAILURES_PRESENT")
    if high_fail_count:
        blockers.append("HIGH_EXIT_REPAIR_CONTRACT_FREEZE_GATE_FAILURES_PRESENT")
    if not mc_wf_report:
        blockers.append("SOURCE_LIMITED_MC_WF_REPORT_MISSING")
    passed = not blockers

    status_marker = output_dir / "EXIT_REPAIR_CONTRACT_FREEZE_READY.marker"
    if passed:
        status_marker.write_text(f"{TARGET_CANDIDATE_ID}\n{VERSION}\n{_now()}\n", encoding="utf-8")

    report = {
        "exit_repair_contract_freeze_status": STATUS_COMPLETED,
        "exit_repair_contract_freeze_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_limited_mc_wf_report_loaded": bool(mc_wf_report),
        "source_limited_mc_wf_decision": mc_wf_report.get("exit_repair_limited_monte_carlo_walk_forward_decision"),
        "source_precheck_report_loaded": bool(precheck_report),
        "source_precheck_decision": precheck_report.get("exit_repair_robustness_precheck_decision"),
        "source_simulation_report_loaded": bool(sim_report),
        "source_simulation_decision": sim_report.get("exit_logic_repair_candidate_simulation_decision"),
        "frozen_contract_spec_created": True,
        "frozen_artifact_manifest_created": True,
        "frozen_artifact_count": len([a for a in artifacts if a.exists]),
        "frozen_artifact_integrity_passed": all(a.exists and bool(a.sha256) and a.size_bytes > 0 for a in artifacts),
        "replay_instructions_created": Path(replay_path).exists(),
        "official_status_marker_created": status_marker.exists(),
        "target_net_pnl_usd": mc_wf_report.get("target_net_pnl_usd"),
        "target_profit_factor": mc_wf_report.get("target_profit_factor"),
        "target_average_net_bps": mc_wf_report.get("target_average_net_bps"),
        "mc_pass_share_percent": mc_wf_report.get("mc_pass_share_percent"),
        "wf_pass_share_percent": mc_wf_report.get("wf_pass_share_percent"),
        "contract_component_count": len(CONTRACT_SPEC["repair_components"]),
        "contract_runtime_activation_allowed": False,
        "contract_shadow_replay_validation_allowed": passed,
        "exit_repair_contract_freeze_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        **NO_EXECUTION_FLAGS,
        "frozen_contract_is_not_runtime_activation": True,
        "no_close_preserved": True,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_shadow_replay_contract_validation_allowed": passed,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_contract_freeze_report.json", report)

    if progress:
        for key in [
            "exit_repair_contract_freeze_status",
            "exit_repair_contract_freeze_decision",
            "version",
            "target_candidate_id",
            "source_limited_mc_wf_decision",
            "source_precheck_decision",
            "frozen_contract_spec_created",
            "frozen_artifact_manifest_created",
            "frozen_artifact_count",
            "frozen_artifact_integrity_passed",
            "replay_instructions_created",
            "official_status_marker_created",
            "target_net_pnl_usd",
            "target_profit_factor",
            "target_average_net_bps",
            "mc_pass_share_percent",
            "wf_pass_share_percent",
            "contract_component_count",
            "contract_runtime_activation_allowed",
            "contract_shadow_replay_validation_allowed",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "exit_repair_contract_freeze_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_shadow_replay_contract_validation_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_repair_contract_freeze_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_contract_freeze_review(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--mc-wf-dir", default=str(DEFAULT_MC_WF_DIR))
    parser.add_argument("--precheck-dir", default=str(DEFAULT_PRECHECK_DIR))
    parser.add_argument("--simulation-dir", default=str(DEFAULT_SIM_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_contract_freeze_review(
        mc_wf_dir=Path(args.mc_wf_dir),
        precheck_dir=Path(args.precheck_dir),
        simulation_dir=Path(args.simulation_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
