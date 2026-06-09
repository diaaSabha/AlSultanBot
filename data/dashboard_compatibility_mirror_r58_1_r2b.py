"""
AlSultanBot r58.1-r2b — Dashboard Compatibility Hotfix
Dashboard only / No runner logic change / No network / No orders

Purpose:
- Make the existing dashboard see the restored r58.1-r2 clean 24h public-paper outputs.
- Mirror r58.1-r2 canonical files to legacy r58.1 dashboard-compatible names/paths.
- Produce a latest-dashboard directory and optional static HTML snapshot.
- Never touch trading/runtime logic and never create paper or real orders.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.58-r58.1-r2b"
STEP_NAME = "Dashboard Compatibility Hotfix"
DEFAULT_SOURCE_DIR = Path(
    "memory/auto_edge_discovery_engine_r56/r58_1_r2_clean_24h_public_paper_runner_restoration"
)
DEFAULT_LEGACY_DIR = Path(
    "memory/auto_edge_discovery_engine_r56/r58_1_realtime_24h_public_paper_runner_ttl5"
)
DEFAULT_LATEST_DIR = Path(
    "memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest"
)
BACKUP_ROOT = Path("memory/auto_edge_discovery_engine_r56/_dashboard_compat_backups")

SOURCE_FILES = {
    "open_positions": "r58_1_r2_open_paper_positions.csv",
    "closed_positions": "r58_1_r2_closed_paper_positions.csv",
    "pnl_timeseries": "r58_1_r2_portfolio_pnl_timeseries.csv",
    "public_fetch_manifest": "r58_1_r2_public_fetch_manifest.csv",
    "runner_report": "r58_1_r2_clean_24h_runner_report.json",
    "runtime_contract": "r58_1_r2_runtime_contract.json",
}

LEGACY_FILES = {
    "open_positions": "r58_1_open_paper_positions.csv",
    "closed_positions": "r58_1_closed_paper_positions.csv",
    "pnl_timeseries": "r58_1_portfolio_pnl_timeseries.csv",
    "public_fetch_manifest": "r58_1_public_fetch_manifest.csv",
    "runner_report": "r58_1_realtime_24h_public_paper_runner_report.json",
    "runtime_contract": "r58_1_runtime_contract.json",
}

LATEST_FILES = {
    "open_positions": "latest_open_paper_positions.csv",
    "closed_positions": "latest_closed_paper_positions.csv",
    "pnl_timeseries": "latest_portfolio_pnl_timeseries.csv",
    "public_fetch_manifest": "latest_public_fetch_manifest.csv",
    "runner_report": "latest_runner_report.json",
    "runtime_contract": "latest_runtime_contract.json",
}

FORBIDDEN_WRITE_MARKERS = (
    "order",
    "private",
    "signed",
    "api_key",
    "secret",
)


@dataclass(frozen=True)
class DashboardHotfixConfig:
    source_dir: Path
    legacy_dir: Path
    latest_dir: Path
    backup_existing_legacy: bool
    mirror_to_legacy: bool
    overwrite: bool
    write_html_snapshot: bool
    progress: bool


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return payload


def read_csv_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_json(path: Path, payload: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def write_csv_rows(path: Path, rows: Sequence[Dict[str, object]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def copy_file(src: Path, dst: Path, overwrite: bool) -> bool:
    if not src.exists():
        return False
    if dst.exists() and not overwrite:
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


def backup_directory(path: Path, backup_root: Path) -> Optional[Path]:
    if not path.exists():
        return None
    backup_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_path = backup_root / f"{path.name}_backup_{stamp}"
    shutil.copytree(path, backup_path, dirs_exist_ok=False)
    return backup_path


def require_source_files(source_dir: Path) -> Tuple[bool, List[str]]:
    missing: List[str] = []
    for logical_name, filename in SOURCE_FILES.items():
        if not (source_dir / filename).exists():
            missing.append(filename)
    return len(missing) == 0, missing


def normalize_pnl_timeseries_rows(rows: Sequence[Dict[str, str]]) -> List[Dict[str, object]]:
    """Keep old dashboard columns stable and add aliases often used by dashboards."""
    normalized: List[Dict[str, object]] = []
    for row in rows:
        out: Dict[str, object] = dict(row)
        # Preserve exact old names while adding safe aliases.
        if "total_public_price_pnl_usd" in row:
            out.setdefault("total_pnl_usd", row.get("total_public_price_pnl_usd", ""))
        if "return_on_allocated_percent" in row:
            out.setdefault("portfolio_return_percent", row.get("return_on_allocated_percent", ""))
        if "cycle_id" in row:
            out.setdefault("cycle", row.get("cycle_id", ""))
        normalized.append(out)
    return normalized


def normalize_position_rows(rows: Sequence[Dict[str, str]]) -> List[Dict[str, object]]:
    normalized: List[Dict[str, object]] = []
    for row in rows:
        out: Dict[str, object] = dict(row)
        out.setdefault("paper_order_request_created", row.get("paper_order_request_created", "False"))
        out.setdefault("real_order_request_created", row.get("real_order_request_created", "False"))
        normalized.append(out)
    return normalized


def union_fieldnames(rows: Sequence[Dict[str, object]], preferred: Sequence[str]) -> List[str]:
    fields: List[str] = []
    for name in preferred:
        if name not in fields:
            fields.append(name)
    for row in rows:
        for name in row.keys():
            if name not in fields:
                fields.append(name)
    return fields


def build_dashboard_status(
    config: DashboardHotfixConfig,
    runner_report: Dict[str, object],
    open_rows: Sequence[Dict[str, object]],
    closed_rows: Sequence[Dict[str, object]],
    pnl_rows: Sequence[Dict[str, object]],
    copied_files: Sequence[str],
    backup_path: Optional[Path],
    missing_source_files: Sequence[str],
) -> Dict[str, object]:
    final_row = pnl_rows[-1] if pnl_rows else {}
    status = {
        "r58_1_r2b_status": "R58_1_R2B_DASHBOARD_COMPATIBILITY_HOTFIX_COMPLETED",
        "r58_1_r2b_decision": "DASHBOARD_COMPATIBILITY_READY" if not missing_source_files else "DASHBOARD_COMPATIBILITY_HELD_MISSING_SOURCE_OUTPUTS",
        "version": VERSION,
        "step_name": STEP_NAME,
        "source_dir": str(config.source_dir),
        "legacy_dir": str(config.legacy_dir),
        "latest_dir": str(config.latest_dir),
        "mirror_to_legacy": config.mirror_to_legacy,
        "backup_existing_legacy": config.backup_existing_legacy,
        "legacy_backup_path": str(backup_path) if backup_path else "",
        "missing_source_file_count": len(missing_source_files),
        "missing_source_files": list(missing_source_files),
        "copied_file_count": len(copied_files),
        "copied_files": list(copied_files),
        "open_position_count_for_dashboard": len(open_rows),
        "closed_position_count_for_dashboard": len(closed_rows),
        "pnl_row_count_for_dashboard": len(pnl_rows),
        "dashboard_total_public_price_pnl_usd": final_row.get("total_public_price_pnl_usd", runner_report.get("total_public_price_pnl_usd", 0.0)),
        "dashboard_return_on_allocated_percent": final_row.get("return_on_allocated_percent", runner_report.get("return_on_allocated_percent", 0.0)),
        "dashboard_accounting_invariant_passed": runner_report.get("accounting_invariant_passed", False),
        "source_r58_1_r2_passed": runner_report.get("r58_1_r2_passed", False),
        "source_approval_ready": runner_report.get("approval_ready", False),
        "paper_only": True,
        "public_data_only": True,
        "no_runner_logic_change": True,
        "no_strategy_logic_change": True,
        "no_runtime_change": True,
        "network_used_by_hotfix": False,
        "api_key_required": False,
        "api_key_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "r58_1_r2b_passed": len(missing_source_files) == 0,
        "blocker_summary": [] if not missing_source_files else ["MISSING_R58_1_R2_SOURCE_OUTPUTS"],
        "created_at_utc": utc_now_iso(),
    }
    return status


def render_html_snapshot(status: Dict[str, object], open_rows: Sequence[Dict[str, object]], closed_rows: Sequence[Dict[str, object]], pnl_rows: Sequence[Dict[str, object]]) -> str:
    def esc(value: object) -> str:
        return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    final_row = pnl_rows[-1] if pnl_rows else {}
    cards = [
        ("Total PnL USD", final_row.get("total_public_price_pnl_usd", status.get("dashboard_total_public_price_pnl_usd", 0))),
        ("Return %", final_row.get("return_on_allocated_percent", status.get("dashboard_return_on_allocated_percent", 0))),
        ("Open", len(open_rows)),
        ("Closed", len(closed_rows)),
        ("Accounting", status.get("dashboard_accounting_invariant_passed", False)),
        ("Source Passed", status.get("source_r58_1_r2_passed", False)),
    ]
    html = [
        "<!doctype html>",
        "<html><head><meta charset='utf-8'><title>AlSultanBot r58.1 Dashboard</title>",
        "<style>body{font-family:Arial,sans-serif;margin:24px;background:#111;color:#eee} .grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px} .card{background:#1f1f1f;padding:16px;border-radius:10px;border:1px solid #333} table{border-collapse:collapse;width:100%;margin-top:12px} th,td{border:1px solid #333;padding:6px;text-align:left;font-size:12px} th{background:#222} .ok{color:#8ef58e}.bad{color:#ff9a9a}</style>",
        "</head><body>",
        "<h1>AlSultanBot r58.1-r2 Public-Paper Dashboard Snapshot</h1>",
        "<div class='grid'>",
    ]
    for label, value in cards:
        html.append(f"<div class='card'><b>{esc(label)}</b><br><span>{esc(value)}</span></div>")
    html.append("</div>")
    html.append("<h2>Status</h2><table><tbody>")
    for key in ["r58_1_r2b_decision", "source_dir", "latest_dir", "legacy_dir", "paper_only", "public_data_only", "no_runner_logic_change", "network_used_by_hotfix", "private_endpoint_used", "order_endpoint_used", "real_order_submitted", "live_trading", "blocker_summary"]:
        html.append(f"<tr><th>{esc(key)}</th><td>{esc(status.get(key, ''))}</td></tr>")
    html.append("</tbody></table>")

    def add_table(title: str, rows: Sequence[Dict[str, object]], limit: int = 10) -> None:
        html.append(f"<h2>{esc(title)}</h2>")
        if not rows:
            html.append("<p>No rows.</p>")
            return
        headers = list(rows[0].keys())
        html.append("<table><thead><tr>" + "".join(f"<th>{esc(h)}</th>" for h in headers) + "</tr></thead><tbody>")
        for row in rows[-limit:]:
            html.append("<tr>" + "".join(f"<td>{esc(row.get(h, ''))}</td>" for h in headers) + "</tr>")
        html.append("</tbody></table>")

    add_table("Latest PnL Rows", pnl_rows, 20)
    add_table("Open Positions", open_rows, 20)
    add_table("Closed Positions", closed_rows, 20)
    html.append("</body></html>")
    return "\n".join(html)


def run_dashboard_hotfix(config: DashboardHotfixConfig) -> Dict[str, object]:
    source_ok, missing = require_source_files(config.source_dir)
    backup_path: Optional[Path] = None
    copied: List[str] = []

    if not source_ok:
        status = build_dashboard_status(config, {}, [], [], [], copied, backup_path, missing)
        config.latest_dir.mkdir(parents=True, exist_ok=True)
        write_json(config.latest_dir / "dashboard_compatibility_status.json", status)
        return status

    if config.mirror_to_legacy and config.backup_existing_legacy and config.legacy_dir.exists():
        backup_path = backup_directory(config.legacy_dir, BACKUP_ROOT)

    runner_report = read_json(config.source_dir / SOURCE_FILES["runner_report"])
    runtime_contract = read_json(config.source_dir / SOURCE_FILES["runtime_contract"])

    raw_open_rows = read_csv_rows(config.source_dir / SOURCE_FILES["open_positions"])
    raw_closed_rows = read_csv_rows(config.source_dir / SOURCE_FILES["closed_positions"])
    raw_pnl_rows = read_csv_rows(config.source_dir / SOURCE_FILES["pnl_timeseries"])

    open_rows = normalize_position_rows(raw_open_rows)
    closed_rows = normalize_position_rows(raw_closed_rows)
    pnl_rows = normalize_pnl_timeseries_rows(raw_pnl_rows)

    config.latest_dir.mkdir(parents=True, exist_ok=True)

    # Copy source files to latest canonical dashboard names.
    for logical_name, source_filename in SOURCE_FILES.items():
        src = config.source_dir / source_filename
        dst = config.latest_dir / LATEST_FILES[logical_name]
        if copy_file(src, dst, config.overwrite):
            copied.append(str(dst))

    # Rewrite normalized CSV aliases into latest and legacy names for dashboard compatibility.
    position_preferred = [
        "paper_position_id", "symbol", "direction", "entry_cycle", "exit_cycle", "entry_price", "exit_price",
        "applied_budget_usd", "closed_paper_pnl_usd", "close_reason", "paper_order_request_created", "real_order_request_created",
    ]
    pnl_preferred = [
        "cycle_id", "cycle", "timestamp_utc", "monitoring_window_hours", "cycle_interval_seconds",
        "open_position_count", "closed_position_count", "valid_pnl_position_count", "total_allocated_budget_usd",
        "open_paper_pnl_usd", "closed_paper_pnl_usd", "total_public_price_pnl_usd", "total_pnl_usd",
        "return_on_allocated_percent", "portfolio_return_percent", "positive_position_count", "negative_position_count",
        "flat_position_count", "session_hwm_usd", "drawdown_from_hwm_usd", "circuit_breaker_triggered",
        "paper_order_request_created", "real_order_request_created",
    ]
    write_csv_rows(config.latest_dir / LATEST_FILES["open_positions"], open_rows, union_fieldnames(open_rows, position_preferred))
    write_csv_rows(config.latest_dir / LATEST_FILES["closed_positions"], closed_rows, union_fieldnames(closed_rows, position_preferred))
    write_csv_rows(config.latest_dir / LATEST_FILES["pnl_timeseries"], pnl_rows, union_fieldnames(pnl_rows, pnl_preferred))

    status = build_dashboard_status(config, runner_report, open_rows, closed_rows, pnl_rows, copied, backup_path, missing)
    write_json(config.latest_dir / "dashboard_compatibility_status.json", status)
    write_json(config.latest_dir / "dashboard_source_runner_report.json", runner_report)
    write_json(config.latest_dir / "dashboard_source_runtime_contract.json", runtime_contract)

    if config.write_html_snapshot:
        (config.latest_dir / "dashboard_snapshot.html").write_text(
            render_html_snapshot(status, open_rows, closed_rows, pnl_rows), encoding="utf-8"
        )
        copied.append(str(config.latest_dir / "dashboard_snapshot.html"))

    if config.mirror_to_legacy:
        config.legacy_dir.mkdir(parents=True, exist_ok=True)
        for logical_name, source_filename in SOURCE_FILES.items():
            src = config.source_dir / source_filename
            dst = config.legacy_dir / LEGACY_FILES[logical_name]
            if copy_file(src, dst, config.overwrite):
                copied.append(str(dst))
        write_csv_rows(config.legacy_dir / LEGACY_FILES["open_positions"], open_rows, union_fieldnames(open_rows, position_preferred))
        write_csv_rows(config.legacy_dir / LEGACY_FILES["closed_positions"], closed_rows, union_fieldnames(closed_rows, position_preferred))
        write_csv_rows(config.legacy_dir / LEGACY_FILES["pnl_timeseries"], pnl_rows, union_fieldnames(pnl_rows, pnl_preferred))
        write_json(config.legacy_dir / "dashboard_compatibility_status.json", status)
        if config.write_html_snapshot:
            (config.legacy_dir / "dashboard_snapshot.html").write_text(
                render_html_snapshot(status, open_rows, closed_rows, pnl_rows), encoding="utf-8"
            )

    # Rebuild status after copied list is complete.
    status = build_dashboard_status(config, runner_report, open_rows, closed_rows, pnl_rows, copied, backup_path, missing)
    write_json(config.latest_dir / "dashboard_compatibility_status.json", status)
    if config.mirror_to_legacy:
        write_json(config.legacy_dir / "dashboard_compatibility_status.json", status)

    if config.progress:
        print(f"r58.1-r2b dashboard hotfix copied_file_count={len(copied)} latest_dir={config.latest_dir}")
        print(f"r58.1-r2b dashboard hotfix mirror_to_legacy={config.mirror_to_legacy} legacy_dir={config.legacy_dir}")
        print(f"r58.1-r2b dashboard hotfix passed={status['r58_1_r2b_passed']}")
    return status


def build_config_from_args(argv: Optional[Sequence[str]] = None) -> DashboardHotfixConfig:
    parser = argparse.ArgumentParser(description="r58.1-r2b Dashboard Compatibility Hotfix")
    parser.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE_DIR)
    parser.add_argument("--legacy-dir", type=Path, default=DEFAULT_LEGACY_DIR)
    parser.add_argument("--latest-dir", type=Path, default=DEFAULT_LATEST_DIR)
    parser.add_argument("--no-backup-existing-legacy", action="store_true")
    parser.add_argument("--no-mirror-to-legacy", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--write-html-snapshot", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    return DashboardHotfixConfig(
        source_dir=args.source_dir,
        legacy_dir=args.legacy_dir,
        latest_dir=args.latest_dir,
        backup_existing_legacy=not bool(args.no_backup_existing_legacy),
        mirror_to_legacy=not bool(args.no_mirror_to_legacy),
        overwrite=bool(args.overwrite),
        write_html_snapshot=bool(args.write_html_snapshot),
        progress=bool(args.progress),
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    config = build_config_from_args(argv)
    status = run_dashboard_hotfix(config)
    for key in [
        "r58_1_r2b_status",
        "r58_1_r2b_decision",
        "version",
        "source_dir",
        "latest_dir",
        "legacy_dir",
        "copied_file_count",
        "open_position_count_for_dashboard",
        "closed_position_count_for_dashboard",
        "pnl_row_count_for_dashboard",
        "dashboard_total_public_price_pnl_usd",
        "dashboard_accounting_invariant_passed",
        "source_r58_1_r2_passed",
        "network_used_by_hotfix",
        "private_endpoint_used",
        "order_endpoint_used",
        "real_order_submitted",
        "live_trading",
        "r58_1_r2b_passed",
        "blocker_summary",
    ]:
        print(f"{key}={status.get(key)}")
    return 0 if status.get("r58_1_r2b_passed") else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
