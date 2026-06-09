from __future__ import annotations

import argparse
import csv
import shutil
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List


VERSION = "0.45.6.32-r13.11-r1"
DEFAULT_ARCHIVE_DIR = Path("docs/project_runbooks_archive")
DEFAULT_OUTPUT_DIR = Path("memory/root_runbook_archive_compatibility_repair")

RESTORE_PATTERNS = [
    "STEP_*.md",
    "STEP_*.txt",
    "RUN_CLEANFULL_*.ps1",
    "requirements-*.txt",
    "requirements-*.md",
]

PROTECTED_RUNTIME_DIRS = {
    "research",
    "tests",
    "tools",
    "memory",
    "config",
    "data",
    "core",
    "risk",
    "strategy",
    "execution",
    "scanner",
    "monitoring",
    "infrastructure",
    "docs",
}


@dataclass(frozen=True)
class RestoreRecord:
    source_path: str
    destination_path: str
    restored: bool
    reason: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_csv(path: Path, rows: List[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _archive_candidates(archive_dir: Path) -> List[Path]:
    candidates: List[Path] = []
    for pattern in RESTORE_PATTERNS:
        candidates.extend(archive_dir.glob(pattern))
    return sorted(set(path for path in candidates if path.is_file()), key=lambda p: p.name.lower())


def repair_project_root_archive_compatibility(
    project_root: Path | str = Path("."),
    archive_dir: Path | str = DEFAULT_ARCHIVE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite_existing: bool = False,
    progress: bool = False,
) -> dict:
    project_root = Path(project_root)
    archive_dir = Path(archive_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    records: List[RestoreRecord] = []
    if not archive_dir.exists():
        report = {
            "root_archive_compatibility_repair_status": "ROOT_ARCHIVE_COMPATIBILITY_REPAIR_COMPLETED",
            "root_archive_compatibility_repair_decision": "ROOT_ARCHIVE_COMPATIBILITY_REPAIR_HELD_ARCHIVE_NOT_FOUND",
            "version": VERSION,
            "archive_dir": str(archive_dir),
            "candidate_count": 0,
            "restored_count": 0,
            "skipped_count": 0,
            "runtime_dirs_touched": False,
            "blocker_summary": ["ARCHIVE_DIR_NOT_FOUND"],
        }
        (output_dir / "root_archive_compatibility_repair_report.json").write_text(str(report), encoding="utf-8")
        if progress:
            for k, v in report.items():
                print(f"{k}={v}")
        return report

    for source in _archive_candidates(archive_dir):
        destination = project_root / source.name
        if any(part in PROTECTED_RUNTIME_DIRS for part in destination.parts[:-1]):
            records.append(RestoreRecord(str(source), str(destination), False, "PROTECTED_RUNTIME_DIR_SKIP"))
            continue
        if destination.exists() and not overwrite_existing:
            records.append(RestoreRecord(str(source), str(destination), False, "ROOT_FILE_ALREADY_EXISTS"))
            continue
        shutil.copy2(source, destination)
        records.append(RestoreRecord(str(source), str(destination), True, "RESTORED_ROOT_COMPATIBILITY_COPY_ARCHIVE_PRESERVED"))

    restored_count = sum(1 for item in records if item.restored)
    skipped_count = len(records) - restored_count
    blocker_summary: List[str] = []
    if restored_count == 0 and records:
        blocker_summary.append("NO_FILES_RESTORED_ALL_ALREADY_EXIST")
    elif not records:
        blocker_summary.append("NO_ARCHIVED_RUNBOOK_FILES_FOUND")

    report = {
        "root_archive_compatibility_repair_status": "ROOT_ARCHIVE_COMPATIBILITY_REPAIR_COMPLETED",
        "root_archive_compatibility_repair_decision": "ROOT_ARCHIVE_COMPATIBILITY_REPAIR_READY_FOR_TEST_RERUN" if restored_count > 0 or "NO_FILES_RESTORED_ALL_ALREADY_EXIST" in blocker_summary else "ROOT_ARCHIVE_COMPATIBILITY_REPAIR_HELD",
        "version": VERSION,
        "archive_dir": str(archive_dir),
        "candidate_count": len(records),
        "restored_count": restored_count,
        "skipped_count": skipped_count,
        "archive_preserved": True,
        "root_compatibility_files_restored": restored_count > 0,
        "runtime_dirs_touched": False,
        "config_write_allowed": False,
        "runtime_publish_allowed": False,
        "paper_execution_enabled": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "blocker_summary": blocker_summary,
        "created_utc": _now(),
    }

    _write_csv(output_dir / "root_archive_compatibility_restore_manifest.csv", [asdict(item) for item in records])
    import json
    (output_dir / "root_archive_compatibility_repair_report.json").write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")

    if progress:
        for key in [
            "root_archive_compatibility_repair_status",
            "root_archive_compatibility_repair_decision",
            "version",
            "candidate_count",
            "restored_count",
            "skipped_count",
            "archive_preserved",
            "root_compatibility_files_restored",
            "runtime_dirs_touched",
            "config_write_allowed",
            "runtime_publish_allowed",
            "paper_execution_enabled",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Restore root runbook compatibility copies from docs/project_runbooks_archive.")
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--archive-dir", default=str(DEFAULT_ARCHIVE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-existing", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    repair_project_root_archive_compatibility(
        project_root=Path(args.project_root),
        archive_dir=Path(args.archive_dir),
        output_dir=Path(args.output_dir),
        overwrite_existing=args.overwrite_existing,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
