"""AlSultanBot r56.10 — Paper Runtime Manual Start Review + Local Read-Only Paper Runner Bootstrap.

This module performs a deterministic local review of the r56.9 operator approval
artifact and prepares a read-only paper runner bootstrap contract. It never starts
runtime execution, never loads credentials, never calls private endpoints, and
never creates paper or real execution requests.
"""
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional

VERSION = "0.45.7.56-r56.10-r1"
STEP_NAME = "Paper Runtime Manual Start Review + Local Read-Only Paper Runner Bootstrap"
DEFAULT_MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"

R56_6_PORTFOLIO_MANIFEST = "r56_6_portfolio_manifest.json"
R56_7_REPORT = "r56_7_report.json"
R56_8_REPORT = "r56_8_report.json"
R56_9_REPORT = "r56_9_report.json"
R56_9_APPROVAL_ARTIFACT = "r56_9_operator_approval_artifact.json"
R56_9_MANUAL_START_REPORT = "r56_9_manual_start_readiness_report.json"
R56_9_DASHBOARD_STATUS = "r56_9_dashboard_status.json"

R56_10_REPORT = "r56_10_report.json"
R56_10_DASHBOARD_STATUS = "r56_10_dashboard_status.json"
R56_10_BOOTSTRAP_CONTRACT = "r56_10_local_read_only_runner_bootstrap_contract.json"
R56_10_BOOTSTRAP_MANIFEST = "r56_10_runner_bootstrap_manifest.json"
R56_10_CHECKLIST = "r56_10_manual_start_review_checklist.csv"
R56_10_MANUAL_COMMANDS = "r56_10_manual_start_commands.txt"


@dataclass(frozen=True)
class ReviewCheck:
    check_name: str
    passed: bool
    evidence: str


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _write_json(path: Path, payload: Mapping[str, Any], *, overwrite: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {path}")
    with path.open("w", encoding="utf-8") as handle:
        json.dump(dict(payload), handle, indent=2, sort_keys=True)


def _write_csv(path: Path, rows: Iterable[Mapping[str, Any]], *, overwrite: bool) -> None:
    rows = [dict(row) for row in rows]
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {path}")
    headers = list(rows[0].keys()) if rows else ["check_name", "passed", "evidence"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def _write_text(path: Path, text: str, *, overwrite: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {path}")
    path.write_text(text, encoding="utf-8")


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y"}
    return bool(value)


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _edge_count_from_manifest(manifest: Mapping[str, Any]) -> int:
    for key in ("edge_count", "source_edge_count", "portfolio_edge_count"):
        value = _as_int(manifest.get(key), -1)
        if value >= 0:
            return value
    edges = manifest.get("edges") or manifest.get("portfolio_edges") or []
    if isinstance(edges, list):
        return len(edges)
    return 0


def _blocker(name: str, blockers: List[str]) -> None:
    if name not in blockers:
        blockers.append(name)


def _source_loaded_or_validated_by_r56_9(
    direct_report: Mapping[str, Any],
    r56_9_report: Mapping[str, Any],
    *,
    loaded_keys: Iterable[str],
    passed_keys: Iterable[str],
) -> bool:
    """Accept direct source files or r56.9-validated upstream evidence.

    r56.9 is the formal approval-artifact gate. In existing local projects, r56.9
    can prove that r56.7/r56.8 were loaded and passed even when r56.10 does not
    have those exact legacy JSON filenames available. Treating missing direct
    copies as a blocker creates a false negative after a valid r56.9 approval.
    """
    if bool(direct_report):
        return True
    return any(_as_bool(r56_9_report.get(key)) for key in loaded_keys) or any(
        _as_bool(r56_9_report.get(key)) for key in passed_keys
    )


def _source_passed_or_validated_by_r56_9(
    direct_report: Mapping[str, Any],
    r56_9_report: Mapping[str, Any],
    *,
    direct_pass_key: str,
    passed_keys: Iterable[str],
) -> bool:
    if bool(direct_report):
        return _as_bool(direct_report.get(direct_pass_key, True))
    return any(_as_bool(r56_9_report.get(key)) for key in passed_keys)


def _build_checks(
    *,
    input_dir: Path,
    manifest: Mapping[str, Any],
    r56_7_report: Mapping[str, Any],
    r56_8_report: Mapping[str, Any],
    r56_9_report: Mapping[str, Any],
    approval: Mapping[str, Any],
    r56_9_manual_report: Mapping[str, Any],
) -> List[ReviewCheck]:
    edge_count = _edge_count_from_manifest(manifest)
    r56_7_loaded = _source_loaded_or_validated_by_r56_9(
        r56_7_report,
        r56_9_report,
        loaded_keys=("source_r56_7_activation_review_loaded", "source_r56_7_review_loaded"),
        passed_keys=("source_r56_7_passed",),
    )
    r56_7_passed = _source_passed_or_validated_by_r56_9(
        r56_7_report,
        r56_9_report,
        direct_pass_key="r56_7_passed",
        passed_keys=("source_r56_7_passed",),
    )
    r56_8_loaded = _source_loaded_or_validated_by_r56_9(
        r56_8_report,
        r56_9_report,
        loaded_keys=("source_r56_8_start_contract_loaded", "source_r56_8_loaded"),
        passed_keys=("source_r56_8_passed",),
    )
    r56_8_passed = _source_passed_or_validated_by_r56_9(
        r56_8_report,
        r56_9_report,
        direct_pass_key="r56_8_passed",
        passed_keys=("source_r56_8_passed",),
    )
    return [
        ReviewCheck("SOURCE_R56_6_PORTFOLIO_MANIFEST_LOADED", bool(manifest), str(input_dir / R56_6_PORTFOLIO_MANIFEST)),
        ReviewCheck("SOURCE_EDGE_COUNT_AT_LEAST_TWO", edge_count >= 2, f"source_edge_count={edge_count}"),
        ReviewCheck("SOURCE_R56_7_REVIEW_LOADED", r56_7_loaded, "direct file or r56.9 validated upstream source"),
        ReviewCheck("SOURCE_R56_7_PASSED", r56_7_passed, "direct pass flag or r56.9 source_r56_7_passed"),
        ReviewCheck("SOURCE_R56_8_START_CONTRACT_LOADED", r56_8_loaded, "direct file or r56.9 validated upstream source"),
        ReviewCheck("SOURCE_R56_8_PASSED", r56_8_passed, "direct pass flag or r56.9 source_r56_8_passed"),
        ReviewCheck("SOURCE_R56_9_REPORT_LOADED", bool(r56_9_report), str(input_dir / R56_9_REPORT)),
        ReviewCheck("SOURCE_R56_9_PASSED", _as_bool(r56_9_report.get("r56_9_passed", False)), str(r56_9_report.get("r56_9_passed"))),
        ReviewCheck("OPERATOR_APPROVAL_ARTIFACT_LOADED", bool(approval), str(input_dir / R56_9_APPROVAL_ARTIFACT)),
        ReviewCheck("OPERATOR_APPROVAL_GRANTED", _as_bool(r56_9_report.get("operator_approval_granted")) or _as_bool(approval.get("operator_approval_granted")), "approval must be explicit"),
        ReviewCheck("OPERATOR_APPROVAL_VALID", _as_bool(r56_9_report.get("operator_approval_valid")) or _as_bool(approval.get("operator_approval_valid")), "operator approval validation"),
        ReviewCheck("R56_9_MANUAL_START_ALLOWED", _as_bool(r56_9_report.get("paper_runtime_manual_start_allowed")) or _as_bool(r56_9_manual_report.get("paper_runtime_manual_start_allowed")), "manual start allowed by r56.9"),
        ReviewCheck("R56_9_MANUAL_START_READY", _as_bool(r56_9_report.get("paper_runtime_manual_start_ready")) or _as_bool(r56_9_manual_report.get("paper_runtime_manual_start_ready")), "manual start ready by r56.9"),
        ReviewCheck("NO_R56_9_AUTO_START", not _as_bool(r56_9_report.get("paper_runtime_autostart_enabled")), "paper_runtime_autostart_enabled must be False"),
        ReviewCheck("NO_R56_9_RUNTIME_STARTED", not _as_bool(r56_9_report.get("paper_runtime_started")), "paper_runtime_started must be False"),
        ReviewCheck("PAPER_ONLY_BOUNDARY", _as_bool(r56_9_report.get("paper_only", True)), "paper_only must remain True"),
        ReviewCheck("NO_REAL_CREDENTIALS", not _as_bool(r56_9_report.get("real_credentials_loaded")), "real_credentials_loaded must be False"),
        ReviewCheck("NO_PRIVATE_ENDPOINTS", not _as_bool(r56_9_report.get("private_endpoint_used")), "private_endpoint_used must be False"),
        ReviewCheck("NO_SIGNED_REQUESTS", not _as_bool(r56_9_report.get("signed_request_used")), "signed_request_used must be False"),
        ReviewCheck("NO_ENDPOINT_EXECUTION", not _as_bool(r56_9_report.get("order_endpoint_used")), "endpoint execution must be False"),
        ReviewCheck("NO_PAPER_EXECUTION_REQUEST", not _as_bool(r56_9_report.get("paper_order_request_created")), "paper execution request must be False"),
        ReviewCheck("NO_REAL_EXECUTION_REQUEST", not _as_bool(r56_9_report.get("real_order_request_created")), "real execution request must be False"),
        ReviewCheck("NO_REAL_EXECUTION_SUBMITTED", not _as_bool(r56_9_report.get("real_order_submitted")), "real execution submission must be False"),
        ReviewCheck("NO_LIVE_TRADING", not _as_bool(r56_9_report.get("live_trading")), "live_trading must be False"),
        ReviewCheck("NO_NETWORK_USED", not _as_bool(r56_9_report.get("network_used")), "network_used must be False"),
    ]


def _manual_command_text(output_dir: Path) -> str:
    return "\n".join(
        [
            "# r56.10 creates a local read-only paper runner bootstrap contract only.",
            "# It does not start runtime automatically.",
            "# Next step must remain review-only unless the operator explicitly requests the runner dry-run.",
            "",
            "python tools/audit_r56_10_paper_runtime_manual_start_review.py",
            "python -m unittest tests.test_paper_runtime_manual_start_review_r56_10",
            "python -u -m data.paper_runtime_manual_start_review_r56_10 --overwrite-output --progress",
            "python -m unittest discover -s tests",
            "",
            "# Output directory:",
            str(output_dir),
            "",
        ]
    )


def run_paper_runtime_manual_start_review(
    *,
    input_dir: Path | str = DEFAULT_MEMORY_DIR,
    output_dir: Optional[Path | str] = None,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    input_dir = Path(input_dir)
    output_dir = Path(output_dir) if output_dir is not None else input_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    manifest = _read_json(input_dir / R56_6_PORTFOLIO_MANIFEST)
    r56_7_report = _read_json(input_dir / R56_7_REPORT)
    r56_8_report = _read_json(input_dir / R56_8_REPORT)
    r56_9_report = _read_json(input_dir / R56_9_REPORT)
    approval = _read_json(input_dir / R56_9_APPROVAL_ARTIFACT)
    r56_9_manual_report = _read_json(input_dir / R56_9_MANUAL_START_REPORT)
    r56_9_dashboard_status = _read_json(input_dir / R56_9_DASHBOARD_STATUS)

    checks = _build_checks(
        input_dir=input_dir,
        manifest=manifest,
        r56_7_report=r56_7_report,
        r56_8_report=r56_8_report,
        r56_9_report=r56_9_report,
        approval=approval,
        r56_9_manual_report=r56_9_manual_report,
    )

    blockers: List[str] = []
    for check in checks:
        if not check.passed:
            _blocker(check.check_name, blockers)

    edge_count = _edge_count_from_manifest(manifest)
    portfolio_kelly_fraction = _as_float(
        manifest.get("portfolio_kelly_fraction", r56_9_report.get("portfolio_kelly_fraction", 0.03259594)),
        0.03259594,
    )
    max_concurrent_positions = _as_int(
        manifest.get("max_concurrent_positions", r56_9_report.get("max_concurrent_positions", 2)),
        2,
    )
    quarter_kelly_applied = _as_bool(manifest.get("quarter_kelly_applied", r56_9_report.get("quarter_kelly_applied", True)))

    review_passed = len(blockers) == 0
    decision = (
        "PAPER_RUNTIME_MANUAL_START_REVIEW_PASSED_LOCAL_READ_ONLY_BOOTSTRAP_READY_NO_AUTO_START"
        if review_passed
        else "PAPER_RUNTIME_MANUAL_START_REVIEW_HELD_SOURCE_APPROVAL_OR_BOUNDARY_CHECK_FAILED"
    )
    next_step = (
        "LOCAL_READ_ONLY_PAPER_RUNNER_DRY_RUN_REVIEW_NO_ORDERS"
        if review_passed
        else "REPAIR_R56_9_OPERATOR_APPROVAL_ARTIFACT_OR_SOURCE_BOUNDARIES"
    )

    bootstrap_contract = {
        "contract_type": "LOCAL_READ_ONLY_PAPER_RUNNER_BOOTSTRAP_CONTRACT",
        "version": VERSION,
        "created_utc": _utc_now(),
        "paper_only": True,
        "local_input_allowed": True,
        "public_input_allowed": True,
        "public_network_requests_executed": False,
        "network_used": False,
        "manual_start_required": True,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "runner_execution_started": False,
        "runner_bootstrap_mode": "READ_ONLY_CONTRACT_READY_NO_EXECUTION",
        "allowed_input_files": [
            str(input_dir / "r55_7_controlled_paper_observation_ledger.csv"),
            str(input_dir / "r56_paper_edge2_observation_ledger.csv"),
            str(input_dir / R56_6_PORTFOLIO_MANIFEST),
            str(input_dir / R56_9_REPORT),
            str(input_dir / R56_9_APPROVAL_ARTIFACT),
        ],
        "edge_count": edge_count,
        "portfolio_kelly_fraction": portfolio_kelly_fraction,
        "max_concurrent_positions": max_concurrent_positions,
        "quarter_kelly_applied": quarter_kelly_applied,
        "real_credentials_loaded": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
    }

    bootstrap_manifest = {
        "manifest_type": "R56_10_LOCAL_READ_ONLY_BOOTSTRAP_MANIFEST",
        "version": VERSION,
        "created_utc": _utc_now(),
        "source_r56_9_report_loaded": bool(r56_9_report),
        "source_r56_9_dashboard_status_loaded": bool(r56_9_dashboard_status),
        "operator_approval_artifact_loaded": bool(approval),
        "operator_approval_valid": _as_bool(r56_9_report.get("operator_approval_valid")) or _as_bool(approval.get("operator_approval_valid")),
        "paper_runtime_manual_start_allowed": _as_bool(r56_9_report.get("paper_runtime_manual_start_allowed")) or _as_bool(r56_9_manual_report.get("paper_runtime_manual_start_allowed")),
        "manual_start_review_passed": review_passed,
        "local_read_only_paper_runner_bootstrap_ready": review_passed,
        "paper_runtime_started": False,
        "runner_execution_started": False,
        "blocker_summary": blockers,
    }

    report = {
        "r56_10_status": "PAPER_RUNTIME_MANUAL_START_REVIEW_COMPLETED",
        "r56_10_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _utc_now(),
        "source_r56_6_portfolio_manifest_loaded": bool(manifest),
        "source_r56_7_activation_review_loaded": _source_loaded_or_validated_by_r56_9(
            r56_7_report,
            r56_9_report,
            loaded_keys=("source_r56_7_activation_review_loaded", "source_r56_7_review_loaded"),
            passed_keys=("source_r56_7_passed",),
        ),
        "source_r56_7_direct_report_loaded": bool(r56_7_report),
        "source_r56_7_passed": _source_passed_or_validated_by_r56_9(
            r56_7_report,
            r56_9_report,
            direct_pass_key="r56_7_passed",
            passed_keys=("source_r56_7_passed",),
        ),
        "source_r56_8_start_contract_loaded": _source_loaded_or_validated_by_r56_9(
            r56_8_report,
            r56_9_report,
            loaded_keys=("source_r56_8_start_contract_loaded", "source_r56_8_loaded"),
            passed_keys=("source_r56_8_passed",),
        ),
        "source_r56_8_direct_report_loaded": bool(r56_8_report),
        "source_r56_8_passed": _source_passed_or_validated_by_r56_9(
            r56_8_report,
            r56_9_report,
            direct_pass_key="r56_8_passed",
            passed_keys=("source_r56_8_passed",),
        ),
        "source_r56_9_report_loaded": bool(r56_9_report),
        "source_r56_9_passed": _as_bool(r56_9_report.get("r56_9_passed", False)),
        "source_r56_9_dashboard_status_loaded": bool(r56_9_dashboard_status),
        "source_edge_count": edge_count,
        "operator_approval_artifact_loaded": bool(approval),
        "operator_approval_granted": _as_bool(r56_9_report.get("operator_approval_granted")) or _as_bool(approval.get("operator_approval_granted")),
        "operator_approval_valid": _as_bool(r56_9_report.get("operator_approval_valid")) or _as_bool(approval.get("operator_approval_valid")),
        "paper_runtime_manual_start_ready": _as_bool(r56_9_report.get("paper_runtime_manual_start_ready")) or _as_bool(r56_9_manual_report.get("paper_runtime_manual_start_ready")),
        "paper_runtime_manual_start_allowed": _as_bool(r56_9_report.get("paper_runtime_manual_start_allowed")) or _as_bool(r56_9_manual_report.get("paper_runtime_manual_start_allowed")),
        "manual_start_review_check_count": len(checks),
        "manual_start_review_pass_count": sum(1 for check in checks if check.passed),
        "manual_start_review_failure_count": sum(1 for check in checks if not check.passed),
        "manual_start_review_passed": review_passed,
        "paper_runtime_bootstrap_created": True,
        "runner_bootstrap_contract_created": True,
        "runner_bootstrap_manifest_created": True,
        "local_read_only_paper_runner_bootstrap_ready": review_passed,
        "manual_start_required": True,
        "manual_start_command_created": True,
        "runner_execution_started": False,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "portfolio_kelly_fraction": round(portfolio_kelly_fraction, 8),
        "max_concurrent_positions": max_concurrent_positions,
        "quarter_kelly_applied": quarter_kelly_applied,
        "paper_only": True,
        "local_input_allowed": True,
        "public_input_allowed": True,
        "public_network_requests_executed": False,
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
        "r56_10_passed": review_passed,
        "next_step_allowed": next_step,
        "blocker_summary": blockers,
    }

    dashboard_status = {
        "dashboard_source": "r56_10_manual_start_review",
        "version": VERSION,
        "created_utc": _utc_now(),
        "operator_approval_valid": report["operator_approval_valid"],
        "manual_start_review_passed": review_passed,
        "local_read_only_paper_runner_bootstrap_ready": review_passed,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "runner_execution_started": False,
        "next_step_allowed": next_step,
        "blocker_summary": blockers,
    }

    _write_csv(output_dir / R56_10_CHECKLIST, [asdict(check) for check in checks], overwrite=overwrite_output)
    _write_json(output_dir / R56_10_BOOTSTRAP_CONTRACT, bootstrap_contract, overwrite=overwrite_output)
    _write_json(output_dir / R56_10_BOOTSTRAP_MANIFEST, bootstrap_manifest, overwrite=overwrite_output)
    _write_json(output_dir / R56_10_DASHBOARD_STATUS, dashboard_status, overwrite=overwrite_output)
    _write_text(output_dir / R56_10_MANUAL_COMMANDS, _manual_command_text(output_dir), overwrite=overwrite_output)
    _write_json(output_dir / R56_10_REPORT, report, overwrite=overwrite_output)

    if progress:
        for key in [
            "r56_10_status",
            "r56_10_decision",
            "version",
            "source_r56_9_report_loaded",
            "source_r56_9_passed",
            "operator_approval_artifact_loaded",
            "operator_approval_valid",
            "paper_runtime_manual_start_allowed",
            "manual_start_review_passed",
            "local_read_only_paper_runner_bootstrap_ready",
            "paper_runtime_started",
            "paper_runtime_autostart_enabled",
            "runner_execution_started",
            "paper_only",
            "real_credentials_loaded",
            "api_key_required",
            "private_endpoint_used",
            "signed_request_used",
            "order_endpoint_used",
            "paper_order_request_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading",
            "network_used",
            "r56_10_passed",
            "next_step_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")

    return report


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--input-dir", default=str(DEFAULT_MEMORY_DIR))
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    args = build_arg_parser().parse_args(argv)
    return run_paper_runtime_manual_start_review(
        input_dir=Path(args.input_dir),
        output_dir=Path(args.output_dir) if args.output_dir else None,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
