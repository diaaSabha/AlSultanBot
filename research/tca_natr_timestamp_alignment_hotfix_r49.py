"""
AlSultanBot r49.3-r2 — TCA + NATR Timestamp Source Alignment Hotfix
No Proxy Pass / No Runtime / No Orders / No Paper Start

Purpose:
- Add `tca_event_time_ms` to the existing r49 TCA cost model using real public L2/OFI source lineage.
- Add `natr_source_event_time_ms` to the existing r9 information-bar geometry candidates using real information-bar geometry rows.
- Preserve cost model, ATR/risk geometry, candidate ranking, and all strategy/sizing/runtime behavior unchanged.

Strict rules:
- No proxy timestamp generation.
- No wall-clock substitution for source timestamps.
- No fallback to file modified time.
- Missing lineage source or symbol/bar_type match blocks the hotfix.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence, Tuple

VERSION = "0.45.7.49-r49.3-r2"
STEP_NAME = "TCA + NATR Timestamp Source Alignment Hotfix"

DEFAULT_TCA_INPUT = Path("memory/institutional_tca_review/r49_tca_cost_model.csv")
DEFAULT_L2_INPUT = Path("memory/institutional_l2_ofi_review/r49_l2_ofi_liquidity_snapshot.csv")
DEFAULT_CANDIDATE_INPUT = Path(
    "memory/institutional_atr_geometry_on_extended_information_bars/"
    "r48_9_r9_r1_extended_information_bar_geometry_candidates.csv"
)
DEFAULT_GEOMETRY_ROWS_INPUT = Path(
    "memory/institutional_atr_geometry_on_extended_information_bars/"
    "r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv"
)
DEFAULT_OUTPUT_DIR = Path("memory/institutional_timestamp_alignment_r49")

SAFETY_FLAGS: Dict[str, Any] = {
    "diagnostic_only": True,
    "review_only": True,
    "public_data_only": True,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "api_key_required": False,
    "api_key_used": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "runtime_parameters_published": False,
    "runtime_publish_allowed": False,
    "order_intent_created": False,
    "dynamic_sizing_calculated": False,
    "entry_logic_changed": False,
    "exit_logic_changed": False,
    "xgb_retrained": False,
    "sizing_modified": False,
    "replay_validation_executed": False,
}

REQUIRED_TCA_COLUMNS = {
    "symbol",
    "bar_type",
    "expected_slippage_bps",
    "proxy_used",
}
REQUIRED_L2_COLUMNS = {
    "symbol",
    "event_time_ms",
    "proxy_used",
    "public_data_only",
    "websocket_delta_used",
    "rest_snapshot_used_for_initialization",
}
REQUIRED_CANDIDATE_COLUMNS = {
    "symbol",
    "bar_type",
    "median_natr_adaptive_percent",
    "information_bar_geometry_candidate_passed",
}
REQUIRED_GEOMETRY_ROW_COLUMNS = {
    "symbol",
    "bar_type",
    "end_time_ms",
    "warmup_complete",
    "natr_adaptive_percent",
}

OUTPUT_REPORT_NAME = "r49_3_r2_timestamp_alignment_report.json"
OUTPUT_AUDIT_NAME = "r49_3_r2_timestamp_alignment_contract_audit.csv"
OUTPUT_SOURCE_STATUS_NAME = "r49_3_r2_timestamp_alignment_source_status.csv"
OUTPUT_LINEAGE_NAME = "r49_3_r2_timestamp_lineage.csv"


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def _float(value: Any) -> float | None:
    try:
        if value is None or str(value).strip() == "":
            return None
        return float(value)
    except Exception:
        return None


def _int_ms(value: Any) -> int | None:
    f = _float(value)
    if f is None:
        return None
    if f <= 0:
        return None
    return int(round(f))


def _read_csv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Sequence[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        seen: List[str] = []
        used = set()
        for row in rows:
            for key in row.keys():
                if key not in used:
                    seen.append(key)
                    used.add(key)
        fieldnames = seen
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    if not path.exists():
        return ""
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _schema_status(name: str, path: Path, required_columns: Iterable[str]) -> Dict[str, Any]:
    row_count = 0
    present = path.exists()
    schema_passed = False
    failure_summary = ""
    columns: List[str] = []
    if not present:
        failure_summary = "missing required artifact"
    else:
        try:
            with path.open("r", newline="", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                columns = list(reader.fieldnames or [])
                for _ in reader:
                    row_count += 1
            missing = sorted(set(required_columns) - set(columns))
            if missing:
                failure_summary = f"missing columns: {','.join(missing)}"
            else:
                schema_passed = True
        except Exception as exc:  # pragma: no cover
            failure_summary = f"read failure: {exc}"
    return {
        "name": name,
        "path": str(path),
        "present": present,
        "row_count": row_count,
        "schema_passed": schema_passed,
        "sha256": _sha256(path) if present else "",
        "failure_summary": failure_summary,
        "columns": ",".join(columns),
    }


def _latest_l2_event_time_by_symbol(l2_rows: Sequence[Dict[str, str]]) -> Tuple[Dict[str, int], Dict[str, Dict[str, str]], List[str]]:
    latest: Dict[str, int] = {}
    latest_row: Dict[str, Dict[str, str]] = {}
    failures: List[str] = []
    for row in l2_rows:
        symbol = str(row.get("symbol", "")).strip()
        ts = _int_ms(row.get("event_time_ms"))
        if not symbol or ts is None:
            failures.append(f"INVALID_L2_TIMESTAMP_ROW:{symbol or 'UNKNOWN'}")
            continue
        if _bool(row.get("proxy_used")):
            failures.append(f"PROXY_L2_ROW_USED:{symbol}")
            continue
        if not _bool(row.get("public_data_only")):
            failures.append(f"NON_PUBLIC_L2_ROW:{symbol}")
            continue
        if not _bool(row.get("websocket_delta_used")):
            failures.append(f"L2_WEBSOCKET_DELTA_NOT_USED:{symbol}")
            continue
        if not _bool(row.get("rest_snapshot_used_for_initialization")):
            failures.append(f"L2_REST_SNAPSHOT_INIT_NOT_USED:{symbol}")
            continue
        if ts >= latest.get(symbol, -1):
            latest[symbol] = ts
            latest_row[symbol] = row
    return latest, latest_row, failures


def _latest_natr_event_time_by_symbol_bar(
    geometry_rows: Sequence[Dict[str, str]],
) -> Tuple[Dict[Tuple[str, str], int], Dict[Tuple[str, str], Dict[str, str]], List[str]]:
    latest: Dict[Tuple[str, str], int] = {}
    latest_row: Dict[Tuple[str, str], Dict[str, str]] = {}
    failures: List[str] = []
    for row in geometry_rows:
        symbol = str(row.get("symbol", "")).strip()
        bar_type = str(row.get("bar_type", "")).strip()
        ts = _int_ms(row.get("end_time_ms"))
        natr = _float(row.get("natr_adaptive_percent"))
        warm = _bool(row.get("warmup_complete"))
        if not symbol or not bar_type:
            continue
        if not warm or natr is None or ts is None:
            continue
        key = (symbol, bar_type)
        if ts >= latest.get(key, -1):
            latest[key] = ts
            latest_row[key] = row
    if not latest:
        failures.append("NO_WARMUP_GEOMETRY_ROWS_WITH_VALID_END_TIME_AND_NATR")
    return latest, latest_row, failures


def _preserve_columns_add(original_rows: Sequence[Dict[str, str]], added: Sequence[str]) -> List[str]:
    fieldnames: List[str] = []
    seen = set()
    for row in original_rows:
        for key in row.keys():
            if key not in seen:
                fieldnames.append(key)
                seen.add(key)
    for key in added:
        if key not in seen:
            fieldnames.append(key)
            seen.add(key)
    return fieldnames


def align_tca_timestamps(
    tca_rows: Sequence[Dict[str, str]],
    l2_latest_by_symbol: Dict[str, int],
    *,
    strict_existing_timestamp_validation: bool = True,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    aligned: List[Dict[str, Any]] = []
    lineage: List[Dict[str, Any]] = []
    failures: List[str] = []
    for idx, row in enumerate(tca_rows, start=1):
        symbol = str(row.get("symbol", "")).strip()
        bar_type = str(row.get("bar_type", "")).strip()
        if not symbol or not bar_type:
            failures.append(f"TCA_ROW_MISSING_SYMBOL_OR_BAR_TYPE:row={idx}")
            continue
        if _bool(row.get("proxy_used")):
            failures.append(f"TCA_ROW_PROXY_USED:{symbol}:{bar_type}")
            continue
        source_ts = l2_latest_by_symbol.get(symbol)
        if source_ts is None:
            failures.append(f"TCA_TIMESTAMP_SOURCE_MISSING_L2_SYMBOL:{symbol}:{bar_type}")
            continue
        existing = _int_ms(row.get("tca_event_time_ms")) if row.get("tca_event_time_ms") not in (None, "") else None
        if strict_existing_timestamp_validation and existing is not None and existing != source_ts:
            failures.append(f"TCA_EXISTING_TIMESTAMP_MISMATCH:{symbol}:{bar_type}:existing={existing}:source={source_ts}")
            continue
        out = dict(row)
        out["tca_event_time_ms"] = str(source_ts)
        out["tca_timestamp_source"] = "LATEST_PUBLIC_L2_OFI_EVENT_TIME_MS_USED_BY_TCA_SOURCE_LINEAGE"
        out["timestamp_alignment_hotfix_version"] = VERSION
        out["timestamp_proxy_used"] = "False"
        aligned.append(out)
        lineage.append({
            "artifact": "tca_cost_model",
            "symbol": symbol,
            "bar_type": bar_type,
            "event_time_ms": source_ts,
            "timestamp_source": "r49_l2_ofi_liquidity_snapshot.latest_event_time_ms_by_symbol",
            "proxy_used": False,
        })
    return aligned, lineage, failures


def align_candidate_natr_timestamps(
    candidate_rows: Sequence[Dict[str, str]],
    natr_latest_by_symbol_bar: Dict[Tuple[str, str], int],
    *,
    strict_existing_timestamp_validation: bool = True,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    aligned: List[Dict[str, Any]] = []
    lineage: List[Dict[str, Any]] = []
    failures: List[str] = []
    for idx, row in enumerate(candidate_rows, start=1):
        symbol = str(row.get("symbol", "")).strip()
        bar_type = str(row.get("bar_type", "")).strip()
        if not symbol or not bar_type:
            failures.append(f"CANDIDATE_ROW_MISSING_SYMBOL_OR_BAR_TYPE:row={idx}")
            continue
        if not _bool(row.get("information_bar_geometry_candidate_passed")):
            failures.append(f"CANDIDATE_NOT_PASSED_GEOMETRY_GATE:{symbol}:{bar_type}")
            continue
        source_ts = natr_latest_by_symbol_bar.get((symbol, bar_type))
        if source_ts is None:
            failures.append(f"NATR_TIMESTAMP_SOURCE_MISSING_GEOMETRY_ROW:{symbol}:{bar_type}")
            continue
        existing = _int_ms(row.get("natr_source_event_time_ms")) if row.get("natr_source_event_time_ms") not in (None, "") else None
        if strict_existing_timestamp_validation and existing is not None and existing != source_ts:
            failures.append(f"NATR_EXISTING_TIMESTAMP_MISMATCH:{symbol}:{bar_type}:existing={existing}:source={source_ts}")
            continue
        out = dict(row)
        out["natr_source_event_time_ms"] = str(source_ts)
        out["natr_timestamp_source"] = "LATEST_WARMUP_INFORMATION_BAR_END_TIME_MS_USED_BY_GEOMETRY_SOURCE_LINEAGE"
        out["timestamp_alignment_hotfix_version"] = VERSION
        out["timestamp_proxy_used"] = "False"
        aligned.append(out)
        lineage.append({
            "artifact": "r9_information_bar_geometry_candidates",
            "symbol": symbol,
            "bar_type": bar_type,
            "event_time_ms": source_ts,
            "timestamp_source": "r49_geometry_rows.latest_warmup_end_time_ms_by_symbol_bar_type",
            "proxy_used": False,
        })
    return aligned, lineage, failures


def _copy_backup_once(path: Path, suffix: str) -> str:
    if not path.exists():
        return ""
    backup = path.with_name(path.name + suffix)
    if not backup.exists():
        shutil.copy2(path, backup)
    return str(backup)


def build_audit_rows(report: Dict[str, Any]) -> List[Dict[str, Any]]:
    def row(name: str, passed: bool, failure: str = "") -> Dict[str, Any]:
        return {"check_name": name, "passed": bool(passed), "failure_summary": "" if passed else failure}
    return [
        row("required_sources_present", report["required_source_failure_count"] == 0, ";".join(report["source_blockers"])),
        row("schemas_valid", report["schema_failure_count"] == 0, ";".join(report["source_blockers"])),
        row("tca_event_time_ms_added", report["tca_event_time_ms_added"], "tca timestamp was not added"),
        row("natr_source_event_time_ms_added", report["natr_source_event_time_ms_added"], "natr timestamp was not added"),
        row("tca_timestamp_from_l2_lineage", report["tca_timestamp_from_l2_lineage"], "tca timestamp source not L2 lineage"),
        row("natr_timestamp_from_information_bar_lineage", report["natr_timestamp_from_information_bar_lineage"], "natr timestamp source not information-bar geometry lineage"),
        row("cost_model_values_unchanged", report["cost_model_values_unchanged"], "cost model values changed"),
        row("geometry_values_unchanged", report["geometry_values_unchanged"], "geometry values changed"),
        row("no_proxy_used", report["proxy_used_count"] == 0, "proxy timestamp/source used"),
        row("no_wall_clock_timestamp_substitution", report["wall_clock_timestamp_substitution_used"] is False, "wall clock timestamp substitution used"),
        row("no_runtime_publish", report["runtime_parameters_published"] is False, "runtime publish occurred"),
        row("orders_not_created", report["paper_order_created"] is False and report["real_order_created"] is False, "order created"),
        row("private_endpoint_not_used", report["private_endpoint_used"] is False and report["signed_request_used"] is False, "private/signed endpoint used"),
        row("dynamic_sizing_not_calculated", report["dynamic_sizing_calculated"] is False, "dynamic sizing calculated"),
    ]


def _stable_values_signature(rows: Sequence[Dict[str, str]], ignore_cols: Iterable[str]) -> str:
    ignore = set(ignore_cols)
    normalized: List[Dict[str, str]] = []
    for row in rows:
        normalized.append({k: str(v) for k, v in sorted(row.items()) if k not in ignore})
    payload = json.dumps(normalized, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def run_alignment_hotfix(
    *,
    tca_input: Path = DEFAULT_TCA_INPUT,
    l2_input: Path = DEFAULT_L2_INPUT,
    candidate_input: Path = DEFAULT_CANDIDATE_INPUT,
    geometry_rows_input: Path = DEFAULT_GEOMETRY_ROWS_INPUT,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    backup_originals: bool = True,
) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    source_status = [
        _schema_status("tca_cost_model", tca_input, REQUIRED_TCA_COLUMNS),
        _schema_status("l2_ofi_liquidity_snapshot", l2_input, REQUIRED_L2_COLUMNS),
        _schema_status("r9_information_bar_geometry_candidates", candidate_input, REQUIRED_CANDIDATE_COLUMNS),
        _schema_status("r9_information_bar_geometry_rows", geometry_rows_input, REQUIRED_GEOMETRY_ROW_COLUMNS),
    ]
    source_blockers: List[str] = []
    required_source_failures = 0
    schema_failures = 0
    for src in source_status:
        if not src["present"]:
            required_source_failures += 1
            source_blockers.append(f"REQUIRED_ARTIFACT_MISSING:{src['name']}:{src['path']}")
        elif not src["schema_passed"]:
            schema_failures += 1
            source_blockers.append(f"SCHEMA_FAILURE:{src['name']}:{src['failure_summary']}")

    aligned_tca_rows: List[Dict[str, Any]] = []
    aligned_candidate_rows: List[Dict[str, Any]] = []
    lineage_rows: List[Dict[str, Any]] = []
    tca_failures: List[str] = []
    natr_failures: List[str] = []
    l2_failures: List[str] = []
    geometry_source_failures: List[str] = []
    tca_signature_unchanged = False
    candidate_signature_unchanged = False

    tca_rows: List[Dict[str, str]] = []
    l2_rows: List[Dict[str, str]] = []
    candidate_rows: List[Dict[str, str]] = []
    geometry_rows: List[Dict[str, str]] = []
    if not source_blockers:
        tca_rows = _read_csv(tca_input)
        l2_rows = _read_csv(l2_input)
        candidate_rows = _read_csv(candidate_input)
        geometry_rows = _read_csv(geometry_rows_input)
        before_tca_sig = _stable_values_signature(tca_rows, {"tca_event_time_ms", "tca_timestamp_source", "timestamp_alignment_hotfix_version", "timestamp_proxy_used"})
        before_candidate_sig = _stable_values_signature(candidate_rows, {"natr_source_event_time_ms", "natr_timestamp_source", "timestamp_alignment_hotfix_version", "timestamp_proxy_used"})
        l2_latest, _l2_latest_rows, l2_failures = _latest_l2_event_time_by_symbol(l2_rows)
        natr_latest, _natr_latest_rows, geometry_source_failures = _latest_natr_event_time_by_symbol_bar(geometry_rows)
        aligned_tca_rows, tca_lineage, tca_failures = align_tca_timestamps(tca_rows, l2_latest)
        aligned_candidate_rows, natr_lineage, natr_failures = align_candidate_natr_timestamps(candidate_rows, natr_latest)
        lineage_rows = tca_lineage + natr_lineage
        if len(aligned_tca_rows) == len(tca_rows) and len(aligned_candidate_rows) == len(candidate_rows):
            after_tca_sig = _stable_values_signature(aligned_tca_rows, {"tca_event_time_ms", "tca_timestamp_source", "timestamp_alignment_hotfix_version", "timestamp_proxy_used"})
            after_candidate_sig = _stable_values_signature(aligned_candidate_rows, {"natr_source_event_time_ms", "natr_timestamp_source", "timestamp_alignment_hotfix_version", "timestamp_proxy_used"})
            tca_signature_unchanged = before_tca_sig == after_tca_sig
            candidate_signature_unchanged = before_candidate_sig == after_candidate_sig
        source_blockers.extend(l2_failures + geometry_source_failures + tca_failures + natr_failures)

    source_ready = not source_blockers
    alignment_passed = bool(source_ready and aligned_tca_rows and aligned_candidate_rows and tca_signature_unchanged and candidate_signature_unchanged)
    if alignment_passed:
        tca_fields = _preserve_columns_add(tca_rows, ["tca_event_time_ms", "tca_timestamp_source", "timestamp_alignment_hotfix_version", "timestamp_proxy_used"])
        candidate_fields = _preserve_columns_add(candidate_rows, ["natr_source_event_time_ms", "natr_timestamp_source", "timestamp_alignment_hotfix_version", "timestamp_proxy_used"])
        if backup_originals:
            _copy_backup_once(tca_input, ".pre_r49_3_r2_timestamp_alignment_backup.csv")
            _copy_backup_once(candidate_input, ".pre_r49_3_r2_timestamp_alignment_backup.csv")
        if overwrite:
            _write_csv(tca_input, aligned_tca_rows, tca_fields)
            _write_csv(candidate_input, aligned_candidate_rows, candidate_fields)
        else:
            _write_csv(output_dir / "r49_3_r2_aligned_r49_tca_cost_model.csv", aligned_tca_rows, tca_fields)
            _write_csv(output_dir / "r49_3_r2_aligned_r9_geometry_candidates.csv", aligned_candidate_rows, candidate_fields)

    _write_csv(output_dir / OUTPUT_SOURCE_STATUS_NAME, source_status, ["name", "path", "present", "row_count", "schema_passed", "sha256", "failure_summary", "columns"])
    _write_csv(output_dir / OUTPUT_LINEAGE_NAME, lineage_rows, ["artifact", "symbol", "bar_type", "event_time_ms", "timestamp_source", "proxy_used"])

    decision = "TCA_NATR_TIMESTAMP_ALIGNMENT_READY_FOR_DYNAMIC_SIZING_INPUT_CONTRACT_RETRY_NO_RUNTIME_CHANGE" if alignment_passed else "TCA_NATR_TIMESTAMP_ALIGNMENT_BLOCKED_NO_PROXY_PASS"
    report: Dict[str, Any] = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "r49_3_r2_status": "TCA_NATR_TIMESTAMP_SOURCE_ALIGNMENT_COMPLETED",
        "r49_3_r2_decision": decision,
        "r49_3_r2_passed": alignment_passed,
        "source_ready": source_ready,
        "required_source_failure_count": required_source_failures,
        "schema_failure_count": schema_failures,
        "source_blocker_count": len(source_blockers),
        "source_blockers": source_blockers,
        "tca_row_count": len(tca_rows),
        "candidate_row_count": len(candidate_rows),
        "geometry_row_count": len(geometry_rows),
        "l2_row_count": len(l2_rows),
        "tca_aligned_row_count": len(aligned_tca_rows),
        "candidate_aligned_row_count": len(aligned_candidate_rows),
        "timestamp_lineage_row_count": len(lineage_rows),
        "tca_event_time_ms_added": alignment_passed and all(_int_ms(r.get("tca_event_time_ms")) is not None for r in aligned_tca_rows),
        "natr_source_event_time_ms_added": alignment_passed and all(_int_ms(r.get("natr_source_event_time_ms")) is not None for r in aligned_candidate_rows),
        "tca_timestamp_from_l2_lineage": alignment_passed and all(r.get("timestamp_source") == "r49_l2_ofi_liquidity_snapshot.latest_event_time_ms_by_symbol" for r in lineage_rows if r.get("artifact") == "tca_cost_model"),
        "natr_timestamp_from_information_bar_lineage": alignment_passed and all(r.get("timestamp_source") == "r49_geometry_rows.latest_warmup_end_time_ms_by_symbol_bar_type" for r in lineage_rows if r.get("artifact") == "r9_information_bar_geometry_candidates"),
        "cost_model_values_unchanged": tca_signature_unchanged,
        "geometry_values_unchanged": candidate_signature_unchanged,
        "proxy_used_count": len([r for r in lineage_rows if _bool(r.get("proxy_used"))]),
        "wall_clock_timestamp_substitution_used": False,
        "file_modified_time_timestamp_substitution_used": False,
        "tca_output_path": str(tca_input if overwrite and alignment_passed else output_dir / "r49_3_r2_aligned_r49_tca_cost_model.csv"),
        "candidate_output_path": str(candidate_input if overwrite and alignment_passed else output_dir / "r49_3_r2_aligned_r9_geometry_candidates.csv"),
        "source_status_path": str(output_dir / OUTPUT_SOURCE_STATUS_NAME),
        "timestamp_lineage_path": str(output_dir / OUTPUT_LINEAGE_NAME),
        "contract_audit_path": str(output_dir / OUTPUT_AUDIT_NAME),
        "report_path": str(output_dir / OUTPUT_REPORT_NAME),
        **SAFETY_FLAGS,
    }
    audit_rows = build_audit_rows(report)
    _write_csv(output_dir / OUTPUT_AUDIT_NAME, audit_rows, ["check_name", "passed", "failure_summary"])
    report["contract_audit_failure_count"] = len([r for r in audit_rows if not _bool(r.get("passed"))])
    with (output_dir / OUTPUT_REPORT_NAME).open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
    if progress:
        print(f"r49_3_r2_status={report['r49_3_r2_status']}")
        print(f"r49_3_r2_decision={report['r49_3_r2_decision']}")
        print(f"r49_3_r2_passed={report['r49_3_r2_passed']}")
        print(f"source_ready={report['source_ready']}")
        print(f"source_blocker_count={report['source_blocker_count']}")
        print(f"tca_aligned_row_count={report['tca_aligned_row_count']}")
        print(f"candidate_aligned_row_count={report['candidate_aligned_row_count']}")
        print(f"proxy_used_count={report['proxy_used_count']}")
        print(f"report_path={report['report_path']}")
        if source_blockers:
            print(f"source_blockers={source_blockers}")
    return report


def main(argv: Sequence[str] | None = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--tca-input", default=str(DEFAULT_TCA_INPUT))
    parser.add_argument("--l2-input", default=str(DEFAULT_L2_INPUT))
    parser.add_argument("--candidate-input", default=str(DEFAULT_CANDIDATE_INPUT))
    parser.add_argument("--geometry-rows-input", default=str(DEFAULT_GEOMETRY_ROWS_INPUT))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true", help="Write aligned timestamps into the canonical r49_tca_cost_model and r9 candidate files.")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    return run_alignment_hotfix(
        tca_input=Path(args.tca_input),
        l2_input=Path(args.l2_input),
        candidate_input=Path(args.candidate_input),
        geometry_rows_input=Path(args.geometry_rows_input),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite_output,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
