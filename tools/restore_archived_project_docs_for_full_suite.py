"""
AlSultanBot r60.14-FS1
Full Suite Compatibility Cleanup — Archive Docs Restore Only

Purpose:
- Restore legacy install/run docs and root-level static files expected by old audits.
- Source is _archive_project_docs.
- Copy only if destination is missing by default.
- No runtime logic change.
- No strategy/exit/entry change.
- No network.
- No orders.

Run from project root:
    python tools/restore_archived_project_docs_for_full_suite.py --dry-run
    python tools/restore_archived_project_docs_for_full_suite.py --apply

Then:
    python -m unittest discover -s tests
"""

from __future__ import annotations

import argparse
import json
import shutil
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional

VERSION = "0.45.7.60-r60.14-FS1"
STEP_NAME = "Full Suite Compatibility Cleanup - Archive Docs Restore Only"
ARCHIVE_DIR_NAME = "_archive_project_docs"
MANIFEST_PATH = Path("memory/institutional_runner_v2/r60_14_fs1_archive_docs_restore_manifest.json")

# Files observed in old audit failures or common root-level audit requirements.
# The restore tool also supports --restore-all-root-docs to copy broader root-level docs safely.
KNOWN_REQUIRED_ROOT_FILES = [
    "STEP_R10_2_INSTALL_AND_RUN.md",
    "STEP_R10_3_INSTALL_AND_RUN.md",
    "STEP_R10_4_INSTALL_AND_RUN.md",
    "STEP_R11_INSTALL_AND_RUN.md",
    "STEP_R11_1_INSTALL_AND_RUN.md",
    "STEP_R11_2_INSTALL_AND_RUN.md",
    "STEP_R13_INSTALL_AND_RUN.md",
    "STEP_R13_4_R1_INSTALL_AND_RUN.md",
    "STEP_R13_8_R2_INSTALL_AND_RUN.md",
    "STEP_R13_10_R1_INSTALL_AND_RUN.md",
    "STEP_R13_17_R3_INSTALL_AND_RUN.md",
    "STEP_R13_21_INSTALL_AND_RUN.md",
    "STEP_R13_22_MEGA_INSTALL_AND_RUN.md",
    "requirements-robust-entry-rule-redesign.txt",
    "RUN_CLEANFULL_v0.45.6.11-r3.ps1",
]


@dataclass
class SafetyFlags:
    runtime_logic_changed: bool = False
    strategy_logic_changed: bool = False
    exit_engine_changed: bool = False
    entry_engine_changed: bool = False
    config_write_allowed: bool = False
    runtime_publish_allowed: bool = False
    network_used: bool = False
    real_credentials_loaded: bool = False
    private_endpoint_used: bool = False
    signed_request_used: bool = False
    order_endpoint_used: bool = False
    paper_order_request_created: bool = False
    real_order_request_created: bool = False
    real_order_submitted: bool = False
    live_trading: bool = False


@dataclass
class RestoreRecord:
    filename: str
    source_path: Optional[str]
    destination_path: str
    status: str
    reason: str


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def project_root() -> Path:
    return Path.cwd()


def find_archive(root: Path) -> Path:
    archive = root / ARCHIVE_DIR_NAME
    if not archive.exists() or not archive.is_dir():
        raise FileNotFoundError(f"Archive folder not found: {archive}")
    return archive


def index_archive_files(archive: Path) -> Dict[str, List[Path]]:
    index: Dict[str, List[Path]] = {}
    for path in archive.rglob("*"):
        if path.is_file():
            index.setdefault(path.name, []).append(path)
    return index


def choose_source(candidates: List[Path]) -> Path:
    # Prefer the shortest archived path for deterministic restoration.
    return sorted(candidates, key=lambda p: (len(str(p)), str(p).lower()))[0]


def discover_missing_required_files(root: Path, required_files: Iterable[str]) -> List[str]:
    return [name for name in required_files if not (root / name).exists()]


def discover_all_root_doc_candidates(index: Dict[str, List[Path]]) -> List[str]:
    names = []
    for name in index:
        upper = name.upper()
        if (
            (upper.startswith("STEP_") and upper.endswith("_INSTALL_AND_RUN.MD"))
            or upper.startswith("RUN_CLEANFULL_")
            or upper.startswith("REQUIREMENTS-ROBUST-ENTRY-RULE-REDESIGN")
        ):
            names.append(name)
    return sorted(set(names))


def restore_files(
    *,
    root: Path,
    archive: Path,
    filenames: List[str],
    apply: bool,
    overwrite: bool,
) -> List[RestoreRecord]:
    index = index_archive_files(archive)
    records: List[RestoreRecord] = []

    for filename in filenames:
        destination = root / filename
        candidates = index.get(filename, [])

        if destination.exists() and not overwrite:
            records.append(RestoreRecord(
                filename=filename,
                source_path=None,
                destination_path=str(destination),
                status="SKIPPED_EXISTS",
                reason="Destination already exists",
            ))
            continue

        if not candidates:
            records.append(RestoreRecord(
                filename=filename,
                source_path=None,
                destination_path=str(destination),
                status="MISSING_IN_ARCHIVE",
                reason="No same-name file found under _archive_project_docs",
            ))
            continue

        source = choose_source(candidates)

        if apply:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)

        records.append(RestoreRecord(
            filename=filename,
            source_path=str(source),
            destination_path=str(destination),
            status="RESTORED" if apply else "DRY_RUN_RESTORE_READY",
            reason="Copied from archive" if apply else "Would copy from archive",
        ))

    return records


def build_report(records: List[RestoreRecord], apply: bool, archive: Path, requested_files: List[str]) -> dict:
    restored = [r for r in records if r.status == "RESTORED"]
    dry_ready = [r for r in records if r.status == "DRY_RUN_RESTORE_READY"]
    missing = [r for r in records if r.status == "MISSING_IN_ARCHIVE"]
    skipped = [r for r in records if r.status == "SKIPPED_EXISTS"]

    status = "PASS" if not missing else "HELD_MISSING_ARCHIVE_FILES"
    decision = (
        "R60_14_FS1_ARCHIVE_DOCS_RESTORE_COMPLETED_READY_FOR_FULL_SUITE"
        if apply and status == "PASS"
        else "R60_14_FS1_DRY_RUN_READY_FOR_APPLY"
        if not apply and status == "PASS"
        else "R60_14_FS1_HELD_ARCHIVE_SOURCE_MISSING"
    )

    return {
        "version": VERSION,
        "step_name": STEP_NAME,
        "timestamp_utc": utc_now(),
        "archive_dir": str(archive),
        "apply_mode": apply,
        "requested_file_count": len(requested_files),
        "record_count": len(records),
        "restored_count": len(restored),
        "dry_run_restore_ready_count": len(dry_ready),
        "skipped_existing_count": len(skipped),
        "missing_in_archive_count": len(missing),
        "overall_status": status,
        "decision": decision,
        "records": [asdict(r) for r in records],
        "safety": asdict(SafetyFlags()),
        "next_command": "python -m unittest discover -s tests",
    }


def write_report(report: dict) -> None:
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="Only report what would be restored")
    mode.add_argument("--apply", action="store_true", help="Copy missing files from archive")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite destination files if they exist")
    parser.add_argument(
        "--restore-all-root-docs",
        action="store_true",
        help="Restore every archived STEP_*INSTALL_AND_RUN.md, RUN_CLEANFULL_*, and selected requirements file",
    )
    return parser.parse_args()


def main() -> dict:
    args = parse_args()
    root = project_root()
    archive = find_archive(root)
    index = index_archive_files(archive)

    requested = list(KNOWN_REQUIRED_ROOT_FILES)
    if args.restore_all_root_docs:
        requested = sorted(set(requested + discover_all_root_doc_candidates(index)))

    records = restore_files(
        root=root,
        archive=archive,
        filenames=requested,
        apply=bool(args.apply),
        overwrite=bool(args.overwrite),
    )

    report = build_report(records, bool(args.apply), archive, requested)
    write_report(report)

    print(json.dumps(report, indent=2, sort_keys=True))
    print(f"manifest_path={MANIFEST_PATH}")
    return report


if __name__ == "__main__":
    main()
