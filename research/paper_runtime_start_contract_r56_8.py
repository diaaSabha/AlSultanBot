"""r56.8 — Operator Approval Gate + Paper Runtime Start Contract.

Paper-only approval gate. This module never loads real credentials, never touches private
endpoints, never creates paper/real orders, and never starts a runtime automatically.
It creates a paper-runtime start contract whose state depends on an explicit operator
approval artifact.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.56-r56.8"
STEP_NAME = "Operator Approval Gate + Paper Runtime Start Contract"

MEMORY_R56 = Path("memory/auto_edge_discovery_engine_r56")
DEFAULT_R56_7_REPORT_CANDIDATES = (
    MEMORY_R56 / "r56_7_paper_trading_portfolio_activation_review_report.json",
    MEMORY_R56 / "r56_7_report.json",
)
DEFAULT_R56_6_MANIFEST = MEMORY_R56 / "r56_6_portfolio_manifest.json"
DEFAULT_APPROVAL_FILE = MEMORY_R56 / "r56_8_operator_approval.json"

OUTPUT_CONTRACT = MEMORY_R56 / "r56_8_paper_runtime_start_contract.json"
OUTPUT_CHECKLIST = MEMORY_R56 / "r56_8_operator_approval_checklist.json"
OUTPUT_APPROVAL_TEMPLATE = MEMORY_R56 / "r56_8_operator_approval_template.json"
OUTPUT_REPORT = MEMORY_R56 / "r56_8_report.json"
OUTPUT_MANIFEST = MEMORY_R56 / "r56_8_artifact_manifest.json"

REQUIRED_APPROVAL_FLAGS = {
    "operator_approval_granted": True,
    "paper_only_confirmed": True,
    "no_real_credentials_confirmed": True,
    "no_private_endpoints_confirmed": True,
    "no_signed_requests_confirmed": True,
    "no_real_orders_confirmed": True,
    "no_live_trading_confirmed": True,
    "no_autostart_confirmed": True,
    "portfolio_review_accepted": True,
}

REQUIRED_R56_7_FIELDS = {
    "r56_7_passed": True,
    "source_r56_6_passed": True,
    "operator_approval_required": True,
    "paper_runtime_contract_created": True,
    "paper_start_allowed": False,
    "paper_runtime_started": False,
    "paper_runtime_autostart_enabled": False,
    "real_credentials_loaded": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "order_endpoint_used": False,
    "real_order_request_created": False,
    "live_trading": False,
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"JSON root must be object: {path}")
    return data


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)
        f.write("\n")


def resolve_first_existing(root: Path, candidates: Iterable[Path]) -> Optional[Path]:
    for rel in candidates:
        path = root / rel
        if path.exists():
            return path
    return None


def load_r56_7_report(root: Path) -> Tuple[Optional[Dict[str, Any]], Optional[Path], List[str]]:
    path = resolve_first_existing(root, DEFAULT_R56_7_REPORT_CANDIDATES)
    if path is None:
        return None, None, ["SOURCE_R56_7_REPORT_MISSING"]
    try:
        return read_json(path), path, []
    except Exception as exc:  # pragma: no cover - defensive
        return None, path, [f"SOURCE_R56_7_REPORT_INVALID:{type(exc).__name__}"]


def validate_r56_7_report(report: Optional[Dict[str, Any]]) -> List[str]:
    blockers: List[str] = []
    if not report:
        return ["SOURCE_R56_7_REPORT_MISSING"]
    for key, expected in REQUIRED_R56_7_FIELDS.items():
        actual = parse_bool(report.get(key))
        if actual != expected:
            blockers.append(f"SOURCE_R56_7_FIELD_MISMATCH:{key}")
    edge_count = int(float(report.get("source_edge_count", 0) or 0))
    if edge_count < 1:
        blockers.append("SOURCE_R56_7_EDGE_COUNT_BELOW_1")
    return blockers


def load_portfolio_manifest(root: Path) -> Tuple[Optional[Dict[str, Any]], Optional[Path], List[str]]:
    path = root / DEFAULT_R56_6_MANIFEST
    if not path.exists():
        return None, path, ["SOURCE_R56_6_PORTFOLIO_MANIFEST_MISSING"]
    try:
        return read_json(path), path, []
    except Exception as exc:  # pragma: no cover - defensive
        return None, path, [f"SOURCE_R56_6_PORTFOLIO_MANIFEST_INVALID:{type(exc).__name__}"]


def normalise_edges(portfolio_manifest: Optional[Dict[str, Any]], source_r56_7: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    edges = []
    if isinstance(portfolio_manifest, dict):
        raw_edges = portfolio_manifest.get("edges")
        if isinstance(raw_edges, list):
            for edge in raw_edges:
                if isinstance(edge, dict):
                    edges.append(dict(edge))
    if edges:
        return edges
    # Fallback from r56.7 summary if manifest structure changes.
    count = int(float((source_r56_7 or {}).get("source_edge_count", 0) or 0))
    return [{"edge_id": f"UNKNOWN_EDGE_{idx+1}", "source": "r56.7_summary"} for idx in range(count)]


def write_operator_approval_template(root: Path, portfolio_manifest: Optional[Dict[str, Any]], source_r56_7: Optional[Dict[str, Any]]) -> Path:
    edge_count = int(float((source_r56_7 or {}).get("source_edge_count", 0) or 0))
    template = {
        "version": VERSION,
        "created_at_utc": utc_now(),
        "instructions": "Fill this file only when the human operator explicitly approves paper-only runtime start. Do not add real credentials.",
        "operator_approval_granted": False,
        "operator_name": "",
        "approval_note": "",
        "paper_only_confirmed": True,
        "no_real_credentials_confirmed": True,
        "no_private_endpoints_confirmed": True,
        "no_signed_requests_confirmed": True,
        "no_real_orders_confirmed": True,
        "no_live_trading_confirmed": True,
        "no_autostart_confirmed": True,
        "portfolio_review_accepted": False,
        "source_r56_6_version": (portfolio_manifest or {}).get("version", ""),
        "source_edge_count": edge_count,
        "max_concurrent_positions_acknowledged": int(float((source_r56_7 or {}).get("max_concurrent_positions", 0) or 0)),
        "portfolio_kelly_fraction_acknowledged": float((source_r56_7 or {}).get("portfolio_kelly_fraction", 0.0) or 0.0),
    }
    path = root / OUTPUT_APPROVAL_TEMPLATE
    write_json(path, template)
    return path


def validate_operator_approval(approval: Optional[Dict[str, Any]]) -> Tuple[bool, List[str]]:
    if not approval:
        return False, ["OPERATOR_APPROVAL_ARTIFACT_MISSING"]
    blockers: List[str] = []
    for key, expected in REQUIRED_APPROVAL_FLAGS.items():
        actual = parse_bool(approval.get(key))
        if actual != expected:
            blockers.append(f"OPERATOR_APPROVAL_FLAG_MISSING_OR_FALSE:{key}")
    if not str(approval.get("operator_name", "")).strip():
        blockers.append("OPERATOR_NAME_MISSING")
    return len(blockers) == 0, blockers


def load_operator_approval(root: Path, approval_file: Optional[Path] = None) -> Tuple[Optional[Dict[str, Any]], Optional[Path], List[str]]:
    rel = approval_file if approval_file is not None else DEFAULT_APPROVAL_FILE
    path = rel if rel.is_absolute() else root / rel
    if not path.exists():
        return None, path, ["OPERATOR_APPROVAL_ARTIFACT_MISSING"]
    try:
        return read_json(path), path, []
    except Exception as exc:  # pragma: no cover - defensive
        return None, path, [f"OPERATOR_APPROVAL_ARTIFACT_INVALID:{type(exc).__name__}"]


def build_operator_checklist(
    r56_7_report: Optional[Dict[str, Any]],
    portfolio_manifest: Optional[Dict[str, Any]],
    approval_valid: bool,
    approval_blockers: List[str],
) -> Dict[str, Any]:
    edge_count = int(float((r56_7_report or {}).get("source_edge_count", 0) or 0))
    return {
        "version": VERSION,
        "created_at_utc": utc_now(),
        "checklist_status": "APPROVED_FOR_PAPER_RUNTIME_START_CONTRACT" if approval_valid else "OPERATOR_APPROVAL_REQUIRED",
        "edge_count_confirmed": edge_count,
        "portfolio_kelly_fraction": float((r56_7_report or {}).get("portfolio_kelly_fraction", 0.0) or 0.0),
        "max_concurrent_positions": int(float((r56_7_report or {}).get("max_concurrent_positions", 0) or 0)),
        "standard_monitoring_edge_count": int(float((r56_7_report or {}).get("standard_monitoring_edge_count", 0) or 0)),
        "strict_monitoring_edge_count": int(float((r56_7_report or {}).get("strict_monitoring_edge_count", 0) or 0)),
        "operator_must_confirm": list(REQUIRED_APPROVAL_FLAGS.keys()) + ["operator_name"],
        "approval_valid": approval_valid,
        "approval_blockers": approval_blockers,
        "paper_only": True,
        "real_credentials_allowed": False,
        "private_endpoints_allowed": False,
        "signed_requests_allowed": False,
        "real_orders_allowed": False,
        "live_trading_allowed": False,
        "autostart_allowed": False,
    }


def build_start_contract(
    source_r56_7: Optional[Dict[str, Any]],
    portfolio_manifest: Optional[Dict[str, Any]],
    approval: Optional[Dict[str, Any]],
    approval_valid: bool,
    approval_blockers: List[str],
    source_blockers: List[str],
) -> Dict[str, Any]:
    edges = normalise_edges(portfolio_manifest, source_r56_7)
    source_ready = len(source_blockers) == 0
    start_allowed = source_ready and approval_valid
    contract_state = "APPROVED_HELD_FOR_MANUAL_PAPER_RUNTIME_START" if start_allowed else "HELD_PENDING_OPERATOR_APPROVAL"
    return {
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_at_utc": utc_now(),
        "contract_state": contract_state,
        "paper_runtime_start_allowed": start_allowed,
        "manual_start_required": True,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "operator_approval_required": True,
        "operator_approval_granted": approval_valid,
        "operator_name": str((approval or {}).get("operator_name", "")).strip(),
        "approval_blockers": approval_blockers,
        "source_blockers": source_blockers,
        "edge_count": len(edges),
        "edges": edges,
        "portfolio_kelly_fraction": float((source_r56_7 or {}).get("portfolio_kelly_fraction", (portfolio_manifest or {}).get("portfolio_kelly_fraction", 0.0)) or 0.0),
        "max_concurrent_positions": int(float((source_r56_7 or {}).get("max_concurrent_positions", (portfolio_manifest or {}).get("max_concurrent_positions", 0)) or 0)),
        "quarter_kelly_applied": parse_bool((source_r56_7 or {}).get("quarter_kelly_applied", (portfolio_manifest or {}).get("quarter_kelly_applied", False))),
        "paper_only": True,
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


def build_report(
    root: Path,
    r56_7_report: Optional[Dict[str, Any]],
    r56_7_path: Optional[Path],
    portfolio_manifest: Optional[Dict[str, Any]],
    manifest_path: Optional[Path],
    approval: Optional[Dict[str, Any]],
    approval_path: Optional[Path],
    approval_valid: bool,
    approval_blockers: List[str],
    source_blockers: List[str],
    contract: Dict[str, Any],
    checklist_path: Path,
    approval_template_path: Path,
) -> Dict[str, Any]:
    source_ready = len(source_blockers) == 0
    decision = (
        "PAPER_RUNTIME_START_CONTRACT_READY_FOR_MANUAL_START_NO_AUTO_START"
        if contract["paper_runtime_start_allowed"]
        else "OPERATOR_APPROVAL_REQUIRED_BEFORE_PAPER_RUNTIME_START"
    )
    blockers = list(source_blockers)
    if not approval_valid:
        blockers.extend(approval_blockers)
    # This step passes if the approval gate is correctly enforced and source r56.7 is usable.
    # Missing approval is a held state, not a runtime/code failure.
    r56_8_passed = source_ready and bool(contract.get("paper_runtime_contract_created", True))
    report = {
        "r56_8_status": "OPERATOR_APPROVAL_GATE_COMPLETED" if source_ready else "OPERATOR_APPROVAL_GATE_HELD_FOR_REPAIR",
        "r56_8_decision": decision if source_ready else "OPERATOR_APPROVAL_GATE_BLOCKED_SOURCE_REPAIR_REQUIRED",
        "version": VERSION,
        "source_r56_7_activation_review_loaded": r56_7_report is not None,
        "source_r56_7_report_path": str(r56_7_path.relative_to(root)) if r56_7_path and r56_7_path.is_relative_to(root) else str(r56_7_path or ""),
        "source_r56_7_passed": parse_bool((r56_7_report or {}).get("r56_7_passed")),
        "source_r56_6_portfolio_manifest_loaded": portfolio_manifest is not None,
        "source_r56_6_manifest_path": str(manifest_path.relative_to(root)) if manifest_path and manifest_path.is_relative_to(root) else str(manifest_path or ""),
        "source_edge_count": len(contract.get("edges", [])),
        "operator_approval_required": True,
        "operator_approval_artifact_loaded": approval is not None,
        "operator_approval_granted": approval_valid,
        "operator_approval_valid": approval_valid,
        "operator_approval_template_created": True,
        "operator_approval_checklist_created": True,
        "paper_runtime_start_contract_created": True,
        "paper_runtime_start_allowed": bool(contract["paper_runtime_start_allowed"]),
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "manual_start_required": True,
        "portfolio_kelly_fraction": contract.get("portfolio_kelly_fraction", 0.0),
        "max_concurrent_positions": contract.get("max_concurrent_positions", 0),
        "quarter_kelly_applied": contract.get("quarter_kelly_applied", False),
        "paper_only": True,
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
        "r56_8_passed": r56_8_passed,
        "next_step_allowed": "MANUAL_PAPER_RUNTIME_START_REVIEW_ALLOWED" if bool(contract["paper_runtime_start_allowed"]) else "AWAIT_OPERATOR_APPROVAL_ARTIFACT",
        "blocker_summary": blockers,
        "output_contract_path": str((root / OUTPUT_CONTRACT).relative_to(root)),
        "output_checklist_path": str(checklist_path.relative_to(root)),
        "output_approval_template_path": str(approval_template_path.relative_to(root)),
        "approval_file_path": str(approval_path.relative_to(root)) if approval_path and approval_path.is_relative_to(root) else str(approval_path or ""),
    }
    return report


def write_artifact_manifest(root: Path, artifacts: List[Path]) -> Path:
    manifest = {
        "version": VERSION,
        "created_at_utc": utc_now(),
        "artifact_count": len(artifacts),
        "artifacts": [str(p.relative_to(root)) if p.is_relative_to(root) else str(p) for p in artifacts],
    }
    path = root / OUTPUT_MANIFEST
    write_json(path, manifest)
    return path


def run_operator_approval_gate(
    root: Path = Path("."),
    approval_file: Optional[Path] = None,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    root = Path(root)
    out_paths = [OUTPUT_CONTRACT, OUTPUT_CHECKLIST, OUTPUT_APPROVAL_TEMPLATE, OUTPUT_REPORT, OUTPUT_MANIFEST]
    if not overwrite_output:
        existing = [str(root / p) for p in out_paths if (root / p).exists()]
        if existing:
            raise FileExistsError("Output already exists. Use --overwrite-output. Existing: " + ", ".join(existing[:3]))

    r56_7_report, r56_7_path, r56_7_load_blockers = load_r56_7_report(root)
    portfolio_manifest, manifest_path, manifest_blockers = load_portfolio_manifest(root)
    source_blockers = []
    source_blockers.extend(r56_7_load_blockers)
    source_blockers.extend(manifest_blockers)
    source_blockers.extend(validate_r56_7_report(r56_7_report))

    approval, approval_path, approval_load_blockers = load_operator_approval(root, approval_file)
    approval_valid, approval_validation_blockers = validate_operator_approval(approval)
    approval_blockers = approval_load_blockers if approval is None else approval_validation_blockers

    approval_template_path = write_operator_approval_template(root, portfolio_manifest, r56_7_report)
    checklist = build_operator_checklist(r56_7_report, portfolio_manifest, approval_valid, approval_blockers)
    checklist_path = root / OUTPUT_CHECKLIST
    write_json(checklist_path, checklist)

    contract = build_start_contract(r56_7_report, portfolio_manifest, approval, approval_valid, approval_blockers, source_blockers)
    contract["paper_runtime_contract_created"] = True
    contract_path = root / OUTPUT_CONTRACT
    write_json(contract_path, contract)

    report = build_report(
        root,
        r56_7_report,
        r56_7_path,
        portfolio_manifest,
        manifest_path,
        approval,
        approval_path,
        approval_valid,
        approval_blockers,
        source_blockers,
        contract,
        checklist_path,
        approval_template_path,
    )
    report_path = root / OUTPUT_REPORT
    write_json(report_path, report)

    artifact_manifest_path = write_artifact_manifest(root, [contract_path, checklist_path, approval_template_path, report_path])
    report["artifact_manifest_path"] = str(artifact_manifest_path.relative_to(root))
    write_json(report_path, report)

    if progress:
        print_report(report)
    return report


def print_report(report: Dict[str, Any]) -> None:
    keys = [
        "r56_8_status", "r56_8_decision", "version",
        "source_r56_7_activation_review_loaded", "source_r56_7_passed",
        "source_r56_6_portfolio_manifest_loaded", "source_edge_count",
        "operator_approval_required", "operator_approval_artifact_loaded",
        "operator_approval_granted", "operator_approval_valid",
        "operator_approval_template_created", "operator_approval_checklist_created",
        "paper_runtime_start_contract_created", "paper_runtime_start_allowed",
        "manual_start_required", "paper_runtime_started", "paper_runtime_autostart_enabled",
        "portfolio_kelly_fraction", "max_concurrent_positions", "quarter_kelly_applied",
        "paper_only", "real_credentials_loaded", "api_key_required",
        "private_endpoint_used", "signed_request_used", "order_endpoint_used",
        "paper_order_request_created", "real_order_request_created", "real_order_submitted",
        "live_trading", "network_used", "runtime_publish_allowed", "config_write_allowed",
        "r56_8_passed", "next_step_allowed", "blocker_summary",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--root", default=".")
    parser.add_argument("--approval-file", default=None)
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    approval = Path(args.approval_file) if args.approval_file else None
    return run_operator_approval_gate(
        root=Path(args.root),
        approval_file=approval,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
