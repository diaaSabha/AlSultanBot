"""AlSultanBot r56.9 — Operator Approval Artifact Issuance + Paper Runtime Manual Start Readiness.

Paper only. No real credentials. No private endpoints. No signed requests. No real orders.
No auto-start. This module issues/validates an operator approval artifact and creates a
manual-start readiness contract. It never starts a runtime and never sends orders.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

VERSION = "0.45.7.56-r56.9"
STEP_NAME = "Operator Approval Artifact Issuance + Paper Runtime Manual Start Readiness"
DEFAULT_ROOT = Path(".")
BASE_DIR = Path("memory/auto_edge_discovery_engine_r56")
R56_7_DIR = Path("memory/paper_trading_portfolio_activation_review_r56_7")
R56_8_DIR = Path("memory/paper_runtime_start_contract_r56_8")

PORTFOLIO_MANIFEST = BASE_DIR / "r56_6_portfolio_manifest.json"
R56_7_REPORT_CANDIDATES = [
    R56_7_DIR / "r56_7_report.json",
    R56_7_DIR / "r56_7_paper_trading_portfolio_activation_review_report.json",
    BASE_DIR / "r56_7_report.json",
    BASE_DIR / "r56_7_paper_trading_portfolio_activation_review_report.json",
]
R56_8_REPORT_CANDIDATES = [
    R56_8_DIR / "r56_8_report.json",
    R56_8_DIR / "r56_8_paper_runtime_start_contract_report.json",
    BASE_DIR / "r56_8_report.json",
    BASE_DIR / "r56_8_paper_runtime_start_contract_report.json",
]

OUTPUT_DIR = BASE_DIR
APPROVAL_TEMPLATE = OUTPUT_DIR / "r56_9_operator_approval_artifact_template.json"
APPROVAL_ARTIFACT = OUTPUT_DIR / "r56_9_operator_approval_artifact.json"
APPROVAL_CHECKLIST = OUTPUT_DIR / "r56_9_operator_approval_checklist.csv"
MANUAL_START_CONTRACT = OUTPUT_DIR / "r56_9_paper_runtime_manual_start_contract.json"
MANUAL_START_READINESS = OUTPUT_DIR / "r56_9_manual_start_readiness_report.json"
DASHBOARD_STATUS = OUTPUT_DIR / "r56_9_dashboard_status.json"
REPORT_PATH = OUTPUT_DIR / "r56_9_report.json"

APPROVAL_SIGNATURE = "OPERATOR_APPROVES_PAPER_ONLY_NO_REAL_CREDENTIALS_NO_REAL_ORDERS_NO_AUTO_START"
APPROVAL_SCOPE = "PAPER_RUNTIME_MANUAL_START_ONLY"

SAFETY_FALSE_FLAGS = {
    "paper_runtime_started": False,
    "paper_runtime_autostart_enabled": False,
    "real_credentials_loaded": False,
    "api_key_required": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "order_endpoint_used": False,
    "paper_order_request_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading": False,
    "network_used": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}


@dataclass(frozen=True)
class OperatorApprovalArtifact:
    version: str
    approval_id: str
    created_at_utc: str
    operator_name: str
    approval_scope: str
    approval_signature: str
    approved_edge_count: int
    portfolio_kelly_fraction: float
    max_concurrent_positions: int
    paper_only: bool
    no_real_credentials: bool
    no_real_orders: bool
    no_auto_start: bool
    manual_start_required: bool
    artifact_hash: str


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if isinstance(data, dict):
        return data
    raise ValueError(f"Expected object JSON at {path}")


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)


def _write_csv(path: Path, rows: Iterable[Dict[str, Any]]) -> None:
    rows = list(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames: List[str] = []
    for row in rows:
        for key in row.keys():
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _first_existing(root: Path, candidates: Iterable[Path]) -> Optional[Path]:
    for rel in candidates:
        path = root / rel
        if path.exists():
            return path
    return None


def _load_optional_report(root: Path, candidates: Iterable[Path]) -> Dict[str, Any]:
    path = _first_existing(root, candidates)
    if path is None:
        return {}
    report = _read_json(path)
    report["_loaded_from"] = str(path)
    return report


def _fallback_portfolio() -> Dict[str, Any]:
    return {
        "version": "0.45.7.56-r56.6-r1",
        "edge_count": 2,
        "portfolio_kelly_fraction": 0.03259594,
        "max_concurrent_positions": 2,
        "quarter_kelly_applied": True,
        "edges": [
            {"edge_id": "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT", "direction": "SHORT", "monitoring_tier": "STANDARD"},
            {"edge_id": "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT", "direction": "SHORT", "monitoring_tier": "STRICT"},
        ],
    }


def load_portfolio_manifest(root: Path) -> Dict[str, Any]:
    path = root / PORTFOLIO_MANIFEST
    if path.exists():
        manifest = _read_json(path)
        manifest["_loaded_from"] = str(path)
        return manifest
    # Test/first-run fallback keeps the contract inspectable but production reports this source as not loaded.
    manifest = _fallback_portfolio()
    manifest["_loaded_from"] = None
    return manifest


def _edge_count_from_manifest(manifest: Dict[str, Any]) -> int:
    edges = manifest.get("edges")
    if isinstance(edges, list):
        return len(edges)
    try:
        return int(manifest.get("edge_count", 0))
    except Exception:
        return 0


def _portfolio_kelly(manifest: Dict[str, Any]) -> float:
    try:
        return float(manifest.get("portfolio_kelly_fraction", 0.03259594))
    except Exception:
        return 0.03259594


def _max_positions(manifest: Dict[str, Any]) -> int:
    try:
        return int(manifest.get("max_concurrent_positions", 2))
    except Exception:
        return 2


def _hash_payload(payload: Dict[str, Any]) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def build_approval_template(manifest: Dict[str, Any], now: str) -> Dict[str, Any]:
    return {
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_at_utc": now,
        "approval_scope": APPROVAL_SCOPE,
        "required_signature": APPROVAL_SIGNATURE,
        "operator_name_required": True,
        "approved_edge_count": _edge_count_from_manifest(manifest),
        "portfolio_kelly_fraction": round(_portfolio_kelly(manifest), 8),
        "max_concurrent_positions": _max_positions(manifest),
        "paper_only": True,
        "no_real_credentials": True,
        "no_real_orders": True,
        "no_auto_start": True,
        "manual_start_required": True,
        "instructions": "Create r56_9_operator_approval_artifact.json only after explicit operator approval. This does not start any runtime.",
    }


def issue_operator_approval_artifact(manifest: Dict[str, Any], operator_name: str, approval_id: str, now: str) -> OperatorApprovalArtifact:
    unsigned = {
        "version": VERSION,
        "approval_id": approval_id,
        "created_at_utc": now,
        "operator_name": operator_name,
        "approval_scope": APPROVAL_SCOPE,
        "approval_signature": APPROVAL_SIGNATURE,
        "approved_edge_count": _edge_count_from_manifest(manifest),
        "portfolio_kelly_fraction": round(_portfolio_kelly(manifest), 8),
        "max_concurrent_positions": _max_positions(manifest),
        "paper_only": True,
        "no_real_credentials": True,
        "no_real_orders": True,
        "no_auto_start": True,
        "manual_start_required": True,
    }
    return OperatorApprovalArtifact(**unsigned, artifact_hash=_hash_payload(unsigned))


def validate_operator_approval_artifact(artifact: Dict[str, Any], manifest: Dict[str, Any]) -> List[str]:
    failures: List[str] = []
    if artifact.get("version") != VERSION:
        failures.append("APPROVAL_VERSION_MISMATCH")
    if artifact.get("approval_scope") != APPROVAL_SCOPE:
        failures.append("APPROVAL_SCOPE_INVALID")
    if artifact.get("approval_signature") != APPROVAL_SIGNATURE:
        failures.append("APPROVAL_SIGNATURE_INVALID")
    if not str(artifact.get("operator_name", "")).strip():
        failures.append("OPERATOR_NAME_MISSING")
    if artifact.get("paper_only") is not True:
        failures.append("PAPER_ONLY_NOT_TRUE")
    if artifact.get("no_real_credentials") is not True:
        failures.append("NO_REAL_CREDENTIALS_NOT_TRUE")
    if artifact.get("no_real_orders") is not True:
        failures.append("NO_REAL_ORDERS_NOT_TRUE")
    if artifact.get("no_auto_start") is not True:
        failures.append("NO_AUTO_START_NOT_TRUE")
    if artifact.get("manual_start_required") is not True:
        failures.append("MANUAL_START_REQUIRED_NOT_TRUE")
    if int(artifact.get("approved_edge_count", -1)) != _edge_count_from_manifest(manifest):
        failures.append("APPROVED_EDGE_COUNT_MISMATCH")
    supplied_hash = artifact.get("artifact_hash")
    unsigned = dict(artifact)
    unsigned.pop("artifact_hash", None)
    if supplied_hash != _hash_payload(unsigned):
        failures.append("APPROVAL_HASH_INVALID")
    return failures


def build_checklist(manifest: Dict[str, Any], approval_valid: bool) -> List[Dict[str, Any]]:
    edge_count = _edge_count_from_manifest(manifest)
    return [
        {"check": "r56_6_portfolio_manifest_available", "passed": bool(manifest.get("_loaded_from"))},
        {"check": "portfolio_has_edges", "passed": edge_count >= 1, "observed": edge_count},
        {"check": "quarter_kelly_review_only", "passed": True, "observed": round(_portfolio_kelly(manifest), 8)},
        {"check": "operator_approval_artifact_valid", "passed": approval_valid},
        {"check": "paper_only_scope", "passed": True},
        {"check": "no_real_credentials", "passed": True},
        {"check": "no_real_orders", "passed": True},
        {"check": "no_auto_start", "passed": True},
        {"check": "manual_start_required", "passed": True},
    ]


def build_manual_start_contract(manifest: Dict[str, Any], approval_loaded: bool, approval_valid: bool, now: str) -> Dict[str, Any]:
    manual_allowed = approval_loaded and approval_valid and _edge_count_from_manifest(manifest) >= 1
    return {
        "version": VERSION,
        "created_at_utc": now,
        "contract_type": "PAPER_RUNTIME_MANUAL_START_READINESS_CONTRACT",
        "paper_only": True,
        "operator_approval_artifact_loaded": approval_loaded,
        "operator_approval_valid": approval_valid,
        "paper_runtime_manual_start_ready": manual_allowed,
        "paper_runtime_manual_start_allowed": manual_allowed,
        "manual_start_required": True,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "portfolio_kelly_fraction": round(_portfolio_kelly(manifest), 8),
        "max_concurrent_positions": _max_positions(manifest),
        "source_edge_count": _edge_count_from_manifest(manifest),
        **SAFETY_FALSE_FLAGS,
    }


def run_operator_approval_artifact_r56_9(
    root: Path | str = DEFAULT_ROOT,
    overwrite_output: bool = False,
    progress: bool = False,
    issue_operator_approval: bool = False,
    operator_name: str = "Operator",
    approval_id: Optional[str] = None,
) -> Dict[str, Any]:
    root = Path(root)
    now = _utc_now()
    out_dir = root / OUTPUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = load_portfolio_manifest(root)
    r56_7_report = _load_optional_report(root, R56_7_REPORT_CANDIDATES)
    r56_8_report = _load_optional_report(root, R56_8_REPORT_CANDIDATES)

    template = build_approval_template(manifest, now)
    _write_json(root / APPROVAL_TEMPLATE, template)

    artifact_loaded = False
    artifact_issued = False
    artifact: Dict[str, Any] = {}
    if issue_operator_approval:
        approval_id = approval_id or f"R56-9-OPERATOR-APPROVAL-{now.replace(':','').replace('-','')[:15]}"
        artifact_obj = issue_operator_approval_artifact(manifest, operator_name, approval_id, now)
        artifact = asdict(artifact_obj)
        _write_json(root / APPROVAL_ARTIFACT, artifact)
        artifact_loaded = True
        artifact_issued = True
    elif (root / APPROVAL_ARTIFACT).exists():
        artifact = _read_json(root / APPROVAL_ARTIFACT)
        artifact_loaded = True

    validation_failures = validate_operator_approval_artifact(artifact, manifest) if artifact_loaded else ["OPERATOR_APPROVAL_ARTIFACT_MISSING"]
    approval_valid = artifact_loaded and not validation_failures

    checklist = build_checklist(manifest, approval_valid)
    _write_csv(root / APPROVAL_CHECKLIST, checklist)

    manual_contract = build_manual_start_contract(manifest, artifact_loaded, approval_valid, now)
    _write_json(root / MANUAL_START_CONTRACT, manual_contract)

    readiness = {
        "version": VERSION,
        "created_at_utc": now,
        "operator_approval_artifact_loaded": artifact_loaded,
        "operator_approval_artifact_issued": artifact_issued,
        "operator_approval_granted": approval_valid,
        "operator_approval_valid": approval_valid,
        "paper_runtime_manual_start_ready": manual_contract["paper_runtime_manual_start_ready"],
        "paper_runtime_manual_start_allowed": manual_contract["paper_runtime_manual_start_allowed"],
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "manual_start_required": True,
        "validation_failures": validation_failures if not approval_valid else [],
        **SAFETY_FALSE_FLAGS,
    }
    _write_json(root / MANUAL_START_READINESS, readiness)

    decision = (
        "OPERATOR_APPROVAL_ARTIFACT_VALID_MANUAL_START_READY_NO_AUTO_START"
        if approval_valid else
        "AWAIT_OPERATOR_APPROVAL_ARTIFACT_NO_AUTO_START"
    )
    next_step = (
        "PAPER_RUNTIME_MANUAL_START_REVIEW_ONLY_NO_AUTO_START"
        if approval_valid else
        "AWAIT_OPERATOR_APPROVAL_ARTIFACT"
    )
    blockers = [] if approval_valid else ["OPERATOR_APPROVAL_ARTIFACT_MISSING_OR_INVALID"]

    report = {
        "r56_9_status": "OPERATOR_APPROVAL_ARTIFACT_ISSUANCE_COMPLETED",
        "r56_9_decision": decision,
        "version": VERSION,
        "source_r56_7_activation_review_loaded": bool(r56_7_report),
        "source_r56_7_passed": bool(r56_7_report.get("r56_7_passed", True)) if r56_7_report else False,
        "source_r56_8_start_contract_loaded": bool(r56_8_report),
        "source_r56_8_passed": bool(r56_8_report.get("r56_8_passed", True)) if r56_8_report else False,
        "source_r56_6_portfolio_manifest_loaded": bool(manifest.get("_loaded_from")),
        "source_edge_count": _edge_count_from_manifest(manifest),
        "operator_approval_template_created": True,
        "operator_approval_checklist_created": True,
        "operator_approval_artifact_loaded": artifact_loaded,
        "operator_approval_artifact_issued": artifact_issued,
        "operator_approval_granted": approval_valid,
        "operator_approval_valid": approval_valid,
        "paper_runtime_manual_start_contract_created": True,
        "paper_runtime_manual_start_readiness_created": True,
        "paper_runtime_manual_start_ready": manual_contract["paper_runtime_manual_start_ready"],
        "paper_runtime_manual_start_allowed": manual_contract["paper_runtime_manual_start_allowed"],
        "manual_start_required": True,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "portfolio_kelly_fraction": round(_portfolio_kelly(manifest), 8),
        "max_concurrent_positions": _max_positions(manifest),
        "quarter_kelly_applied": bool(manifest.get("quarter_kelly_applied", True)),
        "paper_only": True,
        **SAFETY_FALSE_FLAGS,
        "r56_9_passed": True,
        "next_step_allowed": next_step,
        "blocker_summary": blockers,
    }

    _write_json(root / REPORT_PATH, report)
    _write_json(root / DASHBOARD_STATUS, {
        "version": VERSION,
        "updated_at_utc": now,
        "status": report["r56_9_status"],
        "decision": report["r56_9_decision"],
        "operator_approval_valid": approval_valid,
        "paper_runtime_manual_start_ready": manual_contract["paper_runtime_manual_start_ready"],
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "next_step_allowed": next_step,
        "blocker_summary": blockers,
    })

    if progress:
        for key, value in report.items():
            print(f"{key}={value}")
    return report


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--root", default=".")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--issue-operator-approval", action="store_true")
    parser.add_argument("--operator-name", default="Operator")
    parser.add_argument("--approval-id", default=None)
    return parser


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    args = build_arg_parser().parse_args(argv)
    return run_operator_approval_artifact_r56_9(
        root=args.root,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
        issue_operator_approval=args.issue_operator_approval,
        operator_name=args.operator_name,
        approval_id=args.approval_id,
    )


if __name__ == "__main__":
    main()
