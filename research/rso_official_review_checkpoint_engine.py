"""CleanFull v0.45.6.11-r9-r11
RSO Official Review Checkpoint + Artifact Freeze.

This step does not alter RSO, selected trades, CMAB fitness, symbol caps,
thresholds, parameters, or runtime behavior. It freezes the r9-r9 RSO output
and r9-r10-r1 final integrity audit into an official research checkpoint.

Real Data Only / Virtual Trader Only / No Real Money Execution.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import pandas as pd

from research.rso_official_review_checkpoint_constants import (
    ARTIFACT_MANIFEST_FILENAME,
    CHECKPOINT_REPORT_FILENAME,
    FINAL_AUDIT_REPORT_FILENAME,
    GOVERNANCE_FREEZE_REPORT_FILENAME,
    GOVERNANCE_LOCKS,
    OFFICIAL_STATUS_MARKER_FILENAME,
    OPTIONAL_RSO_FILES,
    REPLAY_INSTRUCTIONS_FILENAME,
    REQUIRED_FINAL_AUDIT_DECISION,
    REQUIRED_FINAL_AUDIT_FILES,
    REQUIRED_PASS_FIELDS,
    REQUIRED_RSO_DECISION,
    REQUIRED_RSO_FILES,
    RSO_REPORT_FILENAME,
    STEP_NAME,
    VERSION,
)


def _load_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        raise FileNotFoundError(str(path))
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _artifact_row(path: Path, group: str, required: bool) -> Dict[str, object]:
    return {
        "artifact_group": group,
        "artifact_name": path.name,
        "artifact_path": str(path),
        "required": bool(required),
        "exists": path.exists(),
        "size_bytes": path.stat().st_size if path.exists() else 0,
        "sha256": _sha256(path) if path.exists() else "",
    }


def _collect_manifest(rso_dir: Path, final_dir: Path, output_dir: Path) -> Tuple[pd.DataFrame, List[str]]:
    rows: List[Dict[str, object]] = []
    blockers: List[str] = []
    for name in REQUIRED_RSO_FILES:
        p = rso_dir / name
        rows.append(_artifact_row(p, "rso_source_required", True))
        if not p.exists():
            blockers.append(f"MISSING_RSO_REQUIRED_ARTIFACT:{name}")
    for name in OPTIONAL_RSO_FILES:
        p = rso_dir / name
        rows.append(_artifact_row(p, "rso_source_optional", False))
    for name in REQUIRED_FINAL_AUDIT_FILES:
        p = final_dir / name
        rows.append(_artifact_row(p, "final_audit_required", True))
        if not p.exists():
            blockers.append(f"MISSING_FINAL_AUDIT_REQUIRED_ARTIFACT:{name}")
    # Output artifacts are appended after writing; placeholders make the freeze intent explicit.
    for name in (CHECKPOINT_REPORT_FILENAME, GOVERNANCE_FREEZE_REPORT_FILENAME, REPLAY_INSTRUCTIONS_FILENAME, OFFICIAL_STATUS_MARKER_FILENAME):
        rows.append({
            "artifact_group": "checkpoint_output_planned",
            "artifact_name": name,
            "artifact_path": str(output_dir / name),
            "required": True,
            "exists": False,
            "size_bytes": 0,
            "sha256": "",
        })
    return pd.DataFrame(rows), blockers


def _copy_source_artifacts(rso_dir: Path, final_dir: Path, output_dir: Path) -> List[Dict[str, object]]:
    frozen_dir = output_dir / "frozen_artifacts"
    frozen_dir.mkdir(parents=True, exist_ok=True)
    copied: List[Dict[str, object]] = []
    for group, base, names in (
        ("rso", rso_dir, REQUIRED_RSO_FILES + OPTIONAL_RSO_FILES),
        ("final_audit", final_dir, REQUIRED_FINAL_AUDIT_FILES),
    ):
        dest_group = frozen_dir / group
        dest_group.mkdir(parents=True, exist_ok=True)
        for name in names:
            src = base / name
            if not src.exists():
                continue
            dst = dest_group / name
            shutil.copy2(src, dst)
            copied.append({
                "source_group": group,
                "source_path": str(src),
                "frozen_path": str(dst),
                "source_sha256": _sha256(src),
                "frozen_sha256": _sha256(dst),
                "copy_integrity_passed": _sha256(src) == _sha256(dst),
            })
    return copied


def _validate_source_reports(rso_report: Dict[str, object], final_report: Dict[str, object]) -> List[str]:
    blockers: List[str] = []
    if rso_report.get("rule_selection_objective_decision") != REQUIRED_RSO_DECISION:
        blockers.append("SOURCE_RSO_DECISION_NOT_READY_FOR_MULTI_SYMBOL_ROBUSTNESS_REVIEW")
    if final_report.get("rso_final_integrity_decision") != REQUIRED_FINAL_AUDIT_DECISION:
        blockers.append("SOURCE_FINAL_INTEGRITY_AUDIT_NOT_READY_FOR_REVIEW")
    if len(rso_report.get("blocker_summary", []) or []) != 0:
        blockers.append("SOURCE_RSO_BLOCKERS_PRESENT")
    if len(final_report.get("blocker_summary", []) or []) != 0:
        blockers.append("SOURCE_FINAL_AUDIT_BLOCKERS_PRESENT")
    for field in REQUIRED_PASS_FIELDS:
        if final_report.get(field) is not True:
            blockers.append(f"FINAL_AUDIT_REQUIRED_PASS_FIELD_FALSE:{field}")
    for key, expected in GOVERNANCE_LOCKS.items():
        # Source reports may omit some static governance keys; if present, they must match.
        for report_name, report in (("rso", rso_report), ("final_audit", final_report)):
            if key in report and report.get(key) != expected:
                blockers.append(f"GOVERNANCE_LOCK_MISMATCH:{report_name}:{key}")
    return blockers


def _write_replay_instructions(output_dir: Path) -> None:
    text = """CleanFull v0.45.6.11-r9-r11 Replay Instructions
RSO Official Review Checkpoint + Artifact Freeze
Real Data Only / Virtual Trader Only / No Real Money Execution

Run from project root after extracting the patch:

1) Validate the checkpoint package:
   python tools\\audit_rso_official_review_checkpoint.py
   python -m unittest tests.test_rso_official_review_checkpoint_static

2) Re-run the source RSO step if needed:
   python -u -m research.rule_selection_objective_cmab_engine --composite-input-dir memory\\institutional_composite_score_engine --dynamic-zone-input-dir memory\\true_dynamic_zone_entry_engine --opportunity-input-dir memory\\mfe_mae_opportunity_scorer --output-dir memory\\rule_selection_objective_cmab --overwrite --progress

3) Re-run the final integrity audit if needed:
   python -u -m research.rso_final_integrity_audit_engine --rso-input-dir memory\\rule_selection_objective_cmab --output-dir memory\\rso_final_integrity_audit --overwrite --progress

4) Create the official frozen review checkpoint:
   python -u -m research.rso_official_review_checkpoint_engine --rso-input-dir memory\\rule_selection_objective_cmab --final-audit-input-dir memory\\rso_final_integrity_audit --output-dir memory\\rso_official_review_checkpoint --overwrite --progress

This checkpoint does not enable paper trading, live trading, orders, API keys, private endpoints, signed requests, network use, runtime publish, or config writes.
"""
    (output_dir / REPLAY_INSTRUCTIONS_FILENAME).write_text(text, encoding="utf-8")


def run_rso_official_review_checkpoint(
    rso_input_dir: str,
    final_audit_input_dir: str,
    output_dir: str,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, object]:
    rso_dir = Path(rso_input_dir)
    final_dir = Path(final_audit_input_dir)
    out = Path(output_dir)
    if out.exists() and overwrite:
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)

    rso_report = _load_json(rso_dir / RSO_REPORT_FILENAME)
    final_report = _load_json(final_dir / FINAL_AUDIT_REPORT_FILENAME)

    manifest, manifest_blockers = _collect_manifest(rso_dir, final_dir, out)
    validation_blockers = _validate_source_reports(rso_report, final_report)
    copied = _copy_source_artifacts(rso_dir, final_dir, out)
    copied_integrity_passed = all(row["copy_integrity_passed"] for row in copied) and len(copied) > 0
    if not copied_integrity_passed:
        validation_blockers.append("FROZEN_ARTIFACT_COPY_INTEGRITY_FAILED")

    # Write checkpoint outputs before final manifest refresh.
    governance_report = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "governance_locks": GOVERNANCE_LOCKS,
        "rso_source_decision": rso_report.get("rule_selection_objective_decision"),
        "final_audit_source_decision": final_report.get("rso_final_integrity_decision"),
        "official_checkpoint_scope": "research_review_only_artifact_freeze",
        "no_runtime_change": True,
        "no_strategy_change": True,
        "no_parameter_change": True,
        "no_trading_activation": True,
    }
    (out / GOVERNANCE_FREEZE_REPORT_FILENAME).write_text(json.dumps(governance_report, indent=2), encoding="utf-8")
    _write_replay_instructions(out)

    blockers = manifest_blockers + validation_blockers
    decision = "RSO_OFFICIAL_REVIEW_CHECKPOINT_READY_FOR_REVIEW" if not blockers else "RSO_OFFICIAL_REVIEW_CHECKPOINT_HELD_FOR_REPAIR"

    report: Dict[str, object] = {
        "rso_official_checkpoint_status": "RSO_OFFICIAL_REVIEW_CHECKPOINT_COMPLETED",
        "rso_official_checkpoint_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "checkpoint_created_utc": datetime.now(timezone.utc).isoformat(),
        "source_rso_decision": rso_report.get("rule_selection_objective_decision"),
        "source_rso_blocker_count": len(rso_report.get("blocker_summary", []) or []),
        "source_final_audit_decision": final_report.get("rso_final_integrity_decision"),
        "source_final_audit_blocker_count": len(final_report.get("blocker_summary", []) or []),
        "selected_trade_count": rso_report.get("selected_rule_trade_count"),
        "selected_rule_net_pnl_points": rso_report.get("selected_rule_net_pnl_points"),
        "selected_rule_net_pnl_r": rso_report.get("selected_rule_net_pnl_r"),
        "symbol_adjusted_pnl_points": rso_report.get("symbol_adjusted_net_pnl_points"),
        "multi_symbol_robustness_passed": rso_report.get("multi_symbol_robustness_passed"),
        "pnl_reconciliation_passed": final_report.get("pnl_reconciliation_passed"),
        "forward_window_reconciliation_passed": final_report.get("forward_window_reconciliation_passed"),
        "time_concentration_passed": final_report.get("time_concentration_passed"),
        "top_trade_concentration_passed": final_report.get("top_trade_concentration_passed"),
        "rule_contribution_concentration_passed": final_report.get("rule_contribution_concentration_passed"),
        "leakage_column_audit_passed": final_report.get("leakage_column_audit_passed"),
        "cmab_online_order_integrity_passed": final_report.get("cmab_online_order_integrity_passed"),
        "monte_carlo_integrity_passed": final_report.get("monte_carlo_integrity_passed"),
        "symbol_adjusted_diagnostic_only_passed": final_report.get("symbol_adjusted_diagnostic_only_passed"),
        "artifact_manifest_created": True,
        "frozen_artifact_copy_count": len(copied),
        "frozen_artifact_copy_integrity_passed": copied_integrity_passed,
        "governance_freeze_report_created": True,
        "replay_instructions_created": True,
        "official_status_marker_created": False,
        **GOVERNANCE_LOCKS,
        "blocker_summary": blockers,
    }

    if not blockers:
        (out / OFFICIAL_STATUS_MARKER_FILENAME).write_text("READY_FOR_REVIEW\n", encoding="utf-8")
        report["official_status_marker_created"] = True

    (out / CHECKPOINT_REPORT_FILENAME).write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Final manifest with real checkpoint output hashes.
    output_rows = []
    for name in (CHECKPOINT_REPORT_FILENAME, GOVERNANCE_FREEZE_REPORT_FILENAME, REPLAY_INSTRUCTIONS_FILENAME, OFFICIAL_STATUS_MARKER_FILENAME):
        output_rows.append(_artifact_row(out / name, "checkpoint_output", True))
    final_manifest = pd.concat([manifest, pd.DataFrame(output_rows)], ignore_index=True)
    final_manifest.to_csv(out / ARTIFACT_MANIFEST_FILENAME, index=False)

    if progress:
        print(f"rso_checkpoint_artifact_manifest_rows={len(final_manifest)}")
        print(f"rso_checkpoint_frozen_artifact_copy_count={len(copied)}")
    for k, v in report.items():
        print(f"{k}={v}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rso-input-dir", default="memory/rule_selection_objective_cmab")
    parser.add_argument("--final-audit-input-dir", default="memory/rso_final_integrity_audit")
    parser.add_argument("--output-dir", default="memory/rso_official_review_checkpoint")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_rso_official_review_checkpoint(args.rso_input_dir, args.final_audit_input_dir, args.output_dir, overwrite=args.overwrite, progress=args.progress)


if __name__ == "__main__":
    main()
