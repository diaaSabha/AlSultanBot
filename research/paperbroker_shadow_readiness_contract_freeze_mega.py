from __future__ import annotations

import argparse
import csv
import json
import math
import hashlib
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.57-r13.23-mega"
STEP_NAME = "PaperBroker Shadow Readiness + Contract Freeze + No-Execution Dry Plan"

DEFAULT_LIFECYCLE_DIR = Path("memory/virtual_lifecycle_shadow_readiness_mega_review")
DEFAULT_OUTPUT_DIR = Path("memory/paperbroker_shadow_readiness_contract_freeze_mega")

STATUS_COMPLETED = "PAPERBROKER_SHADOW_READINESS_CONTRACT_FREEZE_MEGA_COMPLETED"
DECISION_READY = "PAPERBROKER_SHADOW_READINESS_CONTRACT_FREEZE_MEGA_READY_FOR_PAPERBROKER_SHADOW_DRY_RUN_NO_ORDERS"
DECISION_HELD = "PAPERBROKER_SHADOW_READINESS_CONTRACT_FREEZE_MEGA_HELD_FOR_LIFECYCLE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "paper_execution_enabled": False,
    "paperbroker_shadow_execution_enabled": False,
    "paperbroker_record_created": False,
    "paper_order_request_created": False,
    "market_close_order_created": False,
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
    "leverage_activation_allowed": False,
    "paperbroker_activation_allowed": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

DEFAULT_CONFIG = {
    "minimum_candidate_count": 1000,
    "minimum_symbol_count": 6,
    "minimum_timeframe_count": 3,
    "minimum_state_count": 3,
    "minimum_lifecycle_group_count": 12,
    "minimum_positive_lifecycle_group_count": 3,
    "minimum_positive_outcome_share_percent": 50.0,
    "minimum_exit_quality_pass_share_percent": 55.0,
    "minimum_stability_pass_share_percent": 60.0,
    "maximum_virtual_drawdown_proxy_percent": 35.0,
    "minimum_avg_virtual_r": 0.01,
    "minimum_contract_field_count": 18,
}


@dataclass(frozen=True)
class ShadowContractFieldRecord:
    field_name: str
    field_type: str
    required: bool
    frozen: bool
    allowed_source: str
    execution_permission: str


@dataclass(frozen=True)
class NoExecutionDryPlanRecord:
    plan_step: int
    stage_name: str
    input_artifact: str
    output_artifact: str
    allowed_action: str
    forbidden_action: str
    execution_enabled: bool


@dataclass(frozen=True)
class ShadowReadinessGateRecord:
    gate_name: str
    passed: bool
    observed_value: float
    required_value: float
    severity: str
    detail: str


@dataclass(frozen=True)
class FrozenArtifactRecord:
    artifact_name: str
    source_path: str
    frozen_path: str
    sha256: str
    exists: bool
    copied: bool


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


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except Exception:
        return default


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _safe_bool(value: Any, default: bool = False) -> bool:
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "ready", "passed", "pass", "approved"}:
        return True
    if text in {"false", "0", "no", "blocked", "failed", "fail", "rejected"}:
        return False
    return default


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="", errors="ignore") as handle:
        return list(csv.DictReader(handle))


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _sha256(path: Path) -> str:
    if not path.exists() or not path.is_file():
        return ""
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_contract_fields() -> List[ShadowContractFieldRecord]:
    specs = [
        ("shadow_candidate_id", "string", "virtual_lifecycle_outcome_records.csv", "NO_EXECUTION"),
        ("symbol", "string", "virtual_lifecycle_outcome_records.csv", "NO_EXECUTION"),
        ("timeframe", "string", "virtual_lifecycle_outcome_records.csv", "NO_EXECUTION"),
        ("market_state", "string", "virtual_lifecycle_outcome_records.csv", "NO_EXECUTION"),
        ("rule_family", "string", "virtual_lifecycle_outcome_records.csv", "NO_EXECUTION"),
        ("virtual_r_multiple", "float", "virtual_lifecycle_outcome_records.csv", "NO_EXECUTION"),
        ("virtual_entry_quality", "float", "virtual_lifecycle_outcome_records.csv", "NO_EXECUTION"),
        ("virtual_hold_quality", "float", "virtual_lifecycle_outcome_records.csv", "NO_EXECUTION"),
        ("virtual_exit_quality", "float", "virtual_lifecycle_outcome_records.csv", "NO_EXECUTION"),
        ("exit_quality_passed", "bool", "virtual_lifecycle_outcome_records.csv", "NO_EXECUTION"),
        ("stability_passed", "bool", "virtual_lifecycle_outcome_records.csv", "NO_EXECUTION"),
        ("shadow_review_decision", "string", "derived_review_only", "NO_EXECUTION"),
        ("shadow_review_reason", "string", "derived_review_only", "NO_EXECUTION"),
        ("readiness_gate_version", "string", "this_step", "NO_EXECUTION"),
        ("paper_order_request_created", "bool", "constant_false", "FORBIDDEN"),
        ("real_order_request_created", "bool", "constant_false", "FORBIDDEN"),
        ("paperbroker_record_created", "bool", "constant_false", "FORBIDDEN"),
        ("runtime_publish_allowed", "bool", "constant_false", "FORBIDDEN"),
        ("config_write_allowed", "bool", "constant_false", "FORBIDDEN"),
        ("risk_final_authority", "bool", "constant_true", "LOCKED"),
    ]
    return [
        ShadowContractFieldRecord(
            field_name=name,
            field_type=typ,
            required=True,
            frozen=True,
            allowed_source=source,
            execution_permission=permission,
        )
        for name, typ, source, permission in specs
    ]


def build_dry_plan() -> List[NoExecutionDryPlanRecord]:
    steps = [
        ("LOAD_LIFECYCLE_REVIEW", "virtual_lifecycle_shadow_readiness_mega_review_report.json", "loaded_lifecycle_context.json", "read local review artifacts", "network/private/order endpoint", False),
        ("FREEZE_CONTRACT_FIELDS", "contract schema", "paperbroker_shadow_contract_fields.csv", "freeze review-only schema", "submit paper order", False),
        ("CREATE_NO_EXECUTION_DRY_PLAN", "readiness report", "paperbroker_shadow_no_execution_dry_plan.csv", "create dry plan only", "create PaperBroker record", False),
        ("FREEZE_ARTIFACTS", "lifecycle artifacts", "frozen_artifacts/*", "copy artifacts locally", "runtime publish", False),
        ("GOVERNANCE_LOCK_AUDIT", "all step outputs", "paperbroker_shadow_governance_lock_audit.csv", "verify forbidden flags false", "enable execution", False),
        ("REPLAY_INSTRUCTIONS", "frozen plan", "PAPERBROKER_SHADOW_REPLAY_INSTRUCTIONS.md", "write manual replay commands", "activate orders", False),
    ]
    return [
        NoExecutionDryPlanRecord(
            plan_step=i,
            stage_name=name,
            input_artifact=inp,
            output_artifact=out,
            allowed_action=allowed,
            forbidden_action=forbidden,
            execution_enabled=enabled,
        )
        for i, (name, inp, out, allowed, forbidden, enabled) in enumerate(steps, start=1)
    ]


def freeze_artifacts(lifecycle_dir: Path, output_dir: Path) -> List[FrozenArtifactRecord]:
    frozen_dir = output_dir / "frozen_artifacts"
    frozen_dir.mkdir(parents=True, exist_ok=True)
    names = [
        "virtual_lifecycle_shadow_readiness_mega_review_report.json",
        "virtual_lifecycle_outcome_records.csv",
        "virtual_lifecycle_group_summary.csv",
        "virtual_lifecycle_distribution.csv",
        "virtual_lifecycle_shadow_readiness_gates.csv",
    ]
    records: List[FrozenArtifactRecord] = []
    for name in names:
        src = lifecycle_dir / name
        dst = frozen_dir / name
        exists = src.exists() and src.is_file()
        copied = False
        if exists:
            dst.write_bytes(src.read_bytes())
            copied = dst.exists() and _sha256(src) == _sha256(dst)
        records.append(FrozenArtifactRecord(
            artifact_name=name,
            source_path=str(src),
            frozen_path=str(dst),
            sha256=_sha256(dst),
            exists=exists,
            copied=copied,
        ))
    return records


def build_governance_lock_audit(report: Dict[str, Any]) -> List[ShadowReadinessGateRecord]:
    checks = [
        ("PAPER_EXECUTION_DISABLED", not _safe_bool(report.get("paper_execution_enabled"), False), 1.0, 1.0, "CRITICAL", "Paper execution must remain disabled."),
        ("PAPERBROKER_EXECUTION_DISABLED", not _safe_bool(report.get("paperbroker_shadow_execution_enabled"), False), 1.0, 1.0, "CRITICAL", "PaperBroker shadow execution must remain disabled."),
        ("NO_PAPERBROKER_RECORD_CREATED", not _safe_bool(report.get("paperbroker_record_created"), False), 1.0, 1.0, "CRITICAL", "No PaperBroker records may be created."),
        ("NO_PAPER_ORDER_REQUEST", not _safe_bool(report.get("paper_order_request_created"), False), 1.0, 1.0, "CRITICAL", "No paper order request may be created."),
        ("NO_REAL_ORDER_REQUEST", not _safe_bool(report.get("real_order_request_created"), False), 1.0, 1.0, "CRITICAL", "No real order request may be created."),
        ("NO_LIVE_TRADING", not _safe_bool(report.get("live_trading_enabled"), False), 1.0, 1.0, "CRITICAL", "Live trading must remain disabled."),
        ("NO_RUNTIME_PUBLISH", not _safe_bool(report.get("runtime_publish_allowed"), False), 1.0, 1.0, "CRITICAL", "Runtime publish must remain disabled."),
        ("NO_CONFIG_WRITE", not _safe_bool(report.get("config_write_allowed"), False), 1.0, 1.0, "CRITICAL", "Config write must remain disabled."),
        ("RISK_FINAL_AUTHORITY", _safe_bool(report.get("risk_final_authority"), True), 1.0, 1.0, "CRITICAL", "Risk remains final authority."),
    ]
    return [ShadowReadinessGateRecord(name, passed, observed, required, severity, detail) for name, passed, observed, required, severity, detail in checks]


def build_readiness_gates(
    lifecycle_report: Dict[str, Any],
    lifecycle_records: List[Dict[str, Any]],
    contract_fields: List[ShadowContractFieldRecord],
    dry_plan: List[NoExecutionDryPlanRecord],
    frozen_artifacts: List[FrozenArtifactRecord],
    governance_gates: List[ShadowReadinessGateRecord],
    config: Dict[str, float],
) -> List[ShadowReadinessGateRecord]:
    gates = [
        ShadowReadinessGateRecord("SOURCE_LIFECYCLE_APPROVED", _safe_str(lifecycle_report.get("virtual_lifecycle_shadow_readiness_mega_review_decision")) == "VIRTUAL_LIFECYCLE_SHADOW_READINESS_MEGA_REVIEW_READY_FOR_PAPERBROKER_SHADOW_READINESS_REVIEW", 1.0 if _safe_str(lifecycle_report.get("virtual_lifecycle_shadow_readiness_mega_review_decision")) == "VIRTUAL_LIFECYCLE_SHADOW_READINESS_MEGA_REVIEW_READY_FOR_PAPERBROKER_SHADOW_READINESS_REVIEW" else 0.0, 1.0, "CRITICAL", "Source lifecycle mega step must be approved."),
        ShadowReadinessGateRecord("CANDIDATE_COUNT", _safe_int(lifecycle_report.get("candidate_count")) >= config["minimum_candidate_count"], float(_safe_int(lifecycle_report.get("candidate_count"))), float(config["minimum_candidate_count"]), "HIGH", "Candidate count must be enough."),
        ShadowReadinessGateRecord("SYMBOL_COUNT", _safe_int(lifecycle_report.get("candidate_symbol_count")) >= config["minimum_symbol_count"], float(_safe_int(lifecycle_report.get("candidate_symbol_count"))), float(config["minimum_symbol_count"]), "HIGH", "Symbol count must be enough."),
        ShadowReadinessGateRecord("TIMEFRAME_COUNT", _safe_int(lifecycle_report.get("candidate_timeframe_count")) >= config["minimum_timeframe_count"], float(_safe_int(lifecycle_report.get("candidate_timeframe_count"))), float(config["minimum_timeframe_count"]), "HIGH", "Timeframe count must be enough."),
        ShadowReadinessGateRecord("STATE_COUNT", _safe_int(lifecycle_report.get("candidate_state_count")) >= config["minimum_state_count"], float(_safe_int(lifecycle_report.get("candidate_state_count"))), float(config["minimum_state_count"]), "HIGH", "State count must be enough."),
        ShadowReadinessGateRecord("LIFECYCLE_GROUP_COUNT", _safe_int(lifecycle_report.get("lifecycle_group_count")) >= config["minimum_lifecycle_group_count"], float(_safe_int(lifecycle_report.get("lifecycle_group_count"))), float(config["minimum_lifecycle_group_count"]), "HIGH", "Lifecycle group count must be enough."),
        ShadowReadinessGateRecord("POSITIVE_GROUP_COUNT", _safe_int(lifecycle_report.get("positive_lifecycle_group_count")) >= config["minimum_positive_lifecycle_group_count"], float(_safe_int(lifecycle_report.get("positive_lifecycle_group_count"))), float(config["minimum_positive_lifecycle_group_count"]), "HIGH", "Positive lifecycle groups must be enough."),
        ShadowReadinessGateRecord("POSITIVE_OUTCOME_SHARE", _safe_float(lifecycle_report.get("positive_outcome_share_percent")) >= config["minimum_positive_outcome_share_percent"], _safe_float(lifecycle_report.get("positive_outcome_share_percent")), float(config["minimum_positive_outcome_share_percent"]), "HIGH", "Positive outcome share must be enough."),
        ShadowReadinessGateRecord("AVG_VIRTUAL_R", _safe_float(lifecycle_report.get("avg_virtual_r")) >= config["minimum_avg_virtual_r"], _safe_float(lifecycle_report.get("avg_virtual_r")), float(config["minimum_avg_virtual_r"]), "HIGH", "Average virtual R must be positive."),
        ShadowReadinessGateRecord("EXIT_QUALITY_PASS_SHARE", _safe_float(lifecycle_report.get("exit_quality_pass_share_percent")) >= config["minimum_exit_quality_pass_share_percent"], _safe_float(lifecycle_report.get("exit_quality_pass_share_percent")), float(config["minimum_exit_quality_pass_share_percent"]), "HIGH", "Exit quality must be acceptable."),
        ShadowReadinessGateRecord("STABILITY_PASS_SHARE", _safe_float(lifecycle_report.get("stability_pass_share_percent")) >= config["minimum_stability_pass_share_percent"], _safe_float(lifecycle_report.get("stability_pass_share_percent")), float(config["minimum_stability_pass_share_percent"]), "HIGH", "Stability must be acceptable."),
        ShadowReadinessGateRecord("DRAWDOWN_PROXY", _safe_float(lifecycle_report.get("virtual_drawdown_proxy_percent")) <= config["maximum_virtual_drawdown_proxy_percent"], _safe_float(lifecycle_report.get("virtual_drawdown_proxy_percent")), float(config["maximum_virtual_drawdown_proxy_percent"]), "HIGH", "Drawdown proxy must be controlled."),
        ShadowReadinessGateRecord("CONTRACT_FIELD_COUNT", len(contract_fields) >= config["minimum_contract_field_count"], float(len(contract_fields)), float(config["minimum_contract_field_count"]), "CRITICAL", "Contract must include enough required fields."),
        ShadowReadinessGateRecord("DRY_PLAN_CREATED", len(dry_plan) >= 5 and not any(row.execution_enabled for row in dry_plan), float(len(dry_plan)), 5.0, "CRITICAL", "Dry plan must exist and execution must remain disabled."),
        ShadowReadinessGateRecord("FROZEN_ARTIFACTS_INTEGRITY", all(row.copied for row in frozen_artifacts), float(sum(1 for row in frozen_artifacts if row.copied)), float(len(frozen_artifacts)), "CRITICAL", "All required artifacts must be frozen with matching hashes."),
        ShadowReadinessGateRecord("GOVERNANCE_LOCKS_PASSED", all(row.passed for row in governance_gates), float(sum(1 for row in governance_gates if row.passed)), float(len(governance_gates)), "CRITICAL", "Governance locks must pass."),
    ]
    return gates


def write_replay_instructions(output_dir: Path) -> None:
    text = """# PaperBroker Shadow Readiness Replay Instructions

This checkpoint is review-only.

Allowed next command after approval:

```powershell
python tools\\audit_step_r13_23_mega_paperbroker_shadow_readiness.py
python -m unittest tests.test_paperbroker_shadow_readiness_contract_freeze_mega -v
python -u -m research.paperbroker_shadow_readiness_contract_freeze_mega --overwrite --progress
python -m unittest discover -s tests
```

Forbidden in this step:

- PaperBroker execution
- paper order requests
- real order requests
- live trading
- Binance private endpoints
- signed requests
- runtime publish
- config write

Next step after approval may be PaperBroker Shadow Dry Run / No Orders only.
"""
    (output_dir / "PAPERBROKER_SHADOW_REPLAY_INSTRUCTIONS.md").write_text(text, encoding="utf-8")


def run_paperbroker_shadow_readiness_contract_freeze_mega(
    lifecycle_dir: Path | str = DEFAULT_LIFECYCLE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    lifecycle_dir = Path(lifecycle_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
            elif child.is_dir() and child.name == "frozen_artifacts":
                for nested in child.iterdir():
                    if nested.is_file():
                        nested.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    cfg = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in cfg:
                cfg[key] = _safe_float(value, cfg[key])

    lifecycle_report = _read_json(lifecycle_dir / "virtual_lifecycle_shadow_readiness_mega_review_report.json")
    lifecycle_records = _read_csv(lifecycle_dir / "virtual_lifecycle_outcome_records.csv")

    contract_fields = build_contract_fields()
    dry_plan = build_dry_plan()
    frozen_artifacts = freeze_artifacts(lifecycle_dir, output_dir)

    provisional_report = {
        **NO_EXECUTION_FLAGS,
        "risk_final_authority": True,
    }
    governance_gates = build_governance_lock_audit(provisional_report)
    readiness_gates = build_readiness_gates(
        lifecycle_report=lifecycle_report,
        lifecycle_records=lifecycle_records,
        contract_fields=contract_fields,
        dry_plan=dry_plan,
        frozen_artifacts=frozen_artifacts,
        governance_gates=governance_gates,
        config=cfg,
    )

    _write_csv(output_dir / "paperbroker_shadow_contract_fields.csv", [asdict(row) for row in contract_fields])
    _write_csv(output_dir / "paperbroker_shadow_no_execution_dry_plan.csv", [asdict(row) for row in dry_plan])
    _write_csv(output_dir / "paperbroker_shadow_frozen_artifact_manifest.csv", [asdict(row) for row in frozen_artifacts])
    _write_csv(output_dir / "paperbroker_shadow_governance_lock_audit.csv", [asdict(row) for row in governance_gates])
    _write_csv(output_dir / "paperbroker_shadow_readiness_gates.csv", [asdict(row) for row in readiness_gates])
    write_replay_instructions(output_dir)

    critical_fail_count = sum(1 for gate in readiness_gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in readiness_gates if not gate.passed and gate.severity == "HIGH")

    blockers: List[str] = []
    if critical_fail_count > 0:
        blockers.append("CRITICAL_PAPERBROKER_SHADOW_READINESS_GATE_FAILURES_PRESENT")
    if high_fail_count > 0:
        blockers.append("HIGH_PAPERBROKER_SHADOW_READINESS_GATE_FAILURES_PRESENT")
    if not lifecycle_report:
        blockers.append("SOURCE_LIFECYCLE_REPORT_MISSING")

    ready = not blockers

    report = {
        "paperbroker_shadow_readiness_contract_freeze_mega_status": STATUS_COMPLETED,
        "paperbroker_shadow_readiness_contract_freeze_mega_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_lifecycle_report_loaded": bool(lifecycle_report),
        "source_lifecycle_decision": lifecycle_report.get("virtual_lifecycle_shadow_readiness_mega_review_decision"),
        "source_candidate_count": _safe_int(lifecycle_report.get("candidate_count")),
        "source_lifecycle_group_count": _safe_int(lifecycle_report.get("lifecycle_group_count")),
        "source_positive_outcome_share_percent": _safe_float(lifecycle_report.get("positive_outcome_share_percent")),
        "source_avg_virtual_r": _safe_float(lifecycle_report.get("avg_virtual_r")),
        "source_exit_quality_pass_share_percent": _safe_float(lifecycle_report.get("exit_quality_pass_share_percent")),
        "source_stability_pass_share_percent": _safe_float(lifecycle_report.get("stability_pass_share_percent")),
        "source_virtual_drawdown_proxy_percent": _safe_float(lifecycle_report.get("virtual_drawdown_proxy_percent")),
        "contract_field_count": len(contract_fields),
        "dry_plan_step_count": len(dry_plan),
        "frozen_artifact_count": len(frozen_artifacts),
        "frozen_artifact_copy_count": sum(1 for row in frozen_artifacts if row.copied),
        "frozen_artifact_integrity_passed": all(row.copied for row in frozen_artifacts),
        "governance_lock_gate_count": len(governance_gates),
        "governance_lock_pass_count": sum(1 for row in governance_gates if row.passed),
        "readiness_gate_count": len(readiness_gates),
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        "contract_frozen": True,
        "no_execution_dry_plan_created": True,
        "replay_instructions_created": True,
        "paperbroker_shadow_readiness_contract_freeze_mega_passed": ready,
        **NO_EXECUTION_FLAGS,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_paperbroker_shadow_dry_run_no_orders_allowed": ready,
        "next_paperbroker_shadow_execution_allowed": False,
        "next_paper_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "paperbroker_shadow_readiness_contract_freeze_mega_report.json", report)

    if progress:
        for key in [
            "paperbroker_shadow_readiness_contract_freeze_mega_status",
            "paperbroker_shadow_readiness_contract_freeze_mega_decision",
            "version",
            "source_lifecycle_decision",
            "source_candidate_count",
            "source_lifecycle_group_count",
            "source_positive_outcome_share_percent",
            "source_avg_virtual_r",
            "source_exit_quality_pass_share_percent",
            "source_stability_pass_share_percent",
            "source_virtual_drawdown_proxy_percent",
            "contract_field_count",
            "dry_plan_step_count",
            "frozen_artifact_count",
            "frozen_artifact_copy_count",
            "frozen_artifact_integrity_passed",
            "governance_lock_pass_count",
            "readiness_gate_count",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "contract_frozen",
            "no_execution_dry_plan_created",
            "replay_instructions_created",
            "paperbroker_shadow_readiness_contract_freeze_mega_passed",
            "paper_execution_enabled",
            "paperbroker_shadow_execution_enabled",
            "paperbroker_record_created",
            "paper_order_request_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "risk_final_authority",
            "next_paperbroker_shadow_dry_run_no_orders_allowed",
            "next_paperbroker_shadow_execution_allowed",
            "next_paper_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_paperbroker_shadow_readiness_contract_freeze_mega(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_paperbroker_shadow_readiness_contract_freeze_mega(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--lifecycle-dir", default=str(DEFAULT_LIFECYCLE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--minimum-candidate-count", type=int, default=int(DEFAULT_CONFIG["minimum_candidate_count"]))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_paperbroker_shadow_readiness_contract_freeze_mega(
        lifecycle_dir=Path(args.lifecycle_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        config={"minimum_candidate_count": args.minimum_candidate_count},
    )


if __name__ == "__main__":
    main()
