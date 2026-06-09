from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, List, Optional, Tuple


VERSION = "0.45.6.45-r13.16-r3"
STEP_NAME = "Large Sample Diversification Sensitivity Rerun / Built 50k Sample"

DEFAULT_LARGE_SAMPLE_DIR = Path("memory/expansion_source_discovery_large_sample_builder")
DEFAULT_OUTPUT_DIR = Path("memory/large_sample_diversification_sensitivity_rerun")

STATUS_COMPLETED = "LARGE_SAMPLE_DIVERSIFICATION_SENSITIVITY_RERUN_COMPLETED"
DECISION_READY = "LARGE_SAMPLE_DIVERSIFICATION_SENSITIVITY_READY_FOR_SYMBOL_TIMEFRAME_DIVERSIFICATION_REPAIR"
DECISION_PASSED = "LARGE_SAMPLE_DIVERSIFICATION_SENSITIVITY_PASSED_FOR_CANDIDATE_QUALITY_REVIEW"
DECISION_HELD = "LARGE_SAMPLE_DIVERSIFICATION_SENSITIVITY_HELD_FOR_LARGE_SAMPLE_SOURCE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "paper_execution_enabled": False,
    "paper_order_request_created": False,
    "market_close_order_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "network_used": False,
    "leverage_activation_allowed": False,
    "paperbroker_activation_allowed": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

DEFAULT_CONFIG = {
    "expected_large_sample_record_count": 50000,
    "minimum_large_sample_record_count": 20000,
    "minimum_candidate_count": 300,
    "minimum_state_count": 2,
    "minimum_symbol_count": 3,
    "minimum_timeframe_count": 2,
    "maximum_top_state_share_percent": 85.0,
    "maximum_top_symbol_share_percent": 60.0,
    "maximum_top_timeframe_share_percent": 60.0,
    "warning_top_symbol_share_percent": 50.0,
    "warning_top_timeframe_share_percent": 50.0,
}


@dataclass(frozen=True)
class DiversificationDimensionRecord:
    dimension_name: str
    dimension_value: str
    sample_record_count: int
    candidate_count: int
    candidate_share_percent: float
    avg_candidate_score: float
    min_candidate_score: float
    max_candidate_score: float


@dataclass(frozen=True)
class DiversificationGateRecord:
    gate_name: str
    passed: bool
    observed_value: float
    required_value: float
    severity: str
    detail: str


@dataclass(frozen=True)
class DiversificationFindingRecord:
    finding_name: str
    finding_status: str
    severity: str
    observed_value: str
    recommendation: str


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


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _safe_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "ready", "passed", "pass", "approved"}:
        return True
    if text in {"false", "0", "no", "blocked", "failed", "fail", "rejected"}:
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


def _is_candidate(row: Dict[str, Any]) -> bool:
    return _safe_bool(row.get("sample_candidate"), False) or _safe_bool(row.get("final_candidate"), False) or _safe_bool(row.get("threshold_passed"), False)


def _score(row: Dict[str, Any]) -> float:
    for key in ["large_sample_score", "expanded_calibrated_score", "calibrated_entry_score", "final_score"]:
        if key in row:
            return _safe_float(row.get(key), 0.0)
    return 0.0


def build_dimension_distribution(rows: List[Dict[str, Any]]) -> List[DiversificationDimensionRecord]:
    candidates = [row for row in rows if _is_candidate(row)]
    total_candidates = max(len(candidates), 1)
    out: List[DiversificationDimensionRecord] = []

    for dimension in ["market_state", "symbol", "timeframe"]:
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for row in rows:
            grouped.setdefault(_safe_str(row.get(dimension), f"UNKNOWN_{dimension.upper()}"), []).append(row)

        for value, group_rows in sorted(grouped.items(), key=lambda item: (-sum(1 for r in item[1] if _is_candidate(r)), item[0])):
            cand_rows = [r for r in group_rows if _is_candidate(r)]
            scores = [_score(r) for r in cand_rows]
            out.append(DiversificationDimensionRecord(
                dimension_name=dimension,
                dimension_value=value,
                sample_record_count=len(group_rows),
                candidate_count=len(cand_rows),
                candidate_share_percent=round(len(cand_rows) / total_candidates * 100.0, 10),
                avg_candidate_score=round(mean(scores), 10) if scores else 0.0,
                min_candidate_score=round(min(scores), 10) if scores else 0.0,
                max_candidate_score=round(max(scores), 10) if scores else 0.0,
            ))
    return out


def _top(distribution: List[DiversificationDimensionRecord], dimension: str) -> Tuple[str, float, int, int]:
    rows = [row for row in distribution if row.dimension_name == dimension]
    if not rows:
        return "NONE", 0.0, 0, 0
    top = rows[0]
    return top.dimension_value, top.candidate_share_percent, len(rows), top.candidate_count


def build_gates(
    rows: List[Dict[str, Any]],
    distribution: List[DiversificationDimensionRecord],
    config: Dict[str, float],
) -> List[DiversificationGateRecord]:
    candidates = [row for row in rows if _is_candidate(row)]
    _, top_state_share, state_count, _ = _top(distribution, "market_state")
    _, top_symbol_share, symbol_count, _ = _top(distribution, "symbol")
    _, top_timeframe_share, timeframe_count, _ = _top(distribution, "timeframe")

    return [
        DiversificationGateRecord(
            "LARGE_SAMPLE_RECORD_COUNT",
            len(rows) >= config["minimum_large_sample_record_count"],
            float(len(rows)),
            float(config["minimum_large_sample_record_count"]),
            "CRITICAL",
            "Large sample must be large enough before diversification judgment.",
        ),
        DiversificationGateRecord(
            "LARGE_SAMPLE_CANDIDATE_COUNT",
            len(candidates) >= config["minimum_candidate_count"],
            float(len(candidates)),
            float(config["minimum_candidate_count"]),
            "CRITICAL",
            "Candidate pool must be large enough for concentration analysis.",
        ),
        DiversificationGateRecord(
            "STATE_COUNT",
            state_count >= config["minimum_state_count"],
            float(state_count),
            float(config["minimum_state_count"]),
            "HIGH",
            "Multiple market states should be represented.",
        ),
        DiversificationGateRecord(
            "SYMBOL_COUNT",
            symbol_count >= config["minimum_symbol_count"],
            float(symbol_count),
            float(config["minimum_symbol_count"]),
            "HIGH",
            "Multiple symbols should be represented.",
        ),
        DiversificationGateRecord(
            "TIMEFRAME_COUNT",
            timeframe_count >= config["minimum_timeframe_count"],
            float(timeframe_count),
            float(config["minimum_timeframe_count"]),
            "HIGH",
            "Multiple timeframes should be represented.",
        ),
        DiversificationGateRecord(
            "TOP_STATE_CONCENTRATION",
            top_state_share <= config["maximum_top_state_share_percent"],
            round(top_state_share, 10),
            float(config["maximum_top_state_share_percent"]),
            "HIGH",
            "Top market-state share must stay below concentration cap.",
        ),
        DiversificationGateRecord(
            "TOP_SYMBOL_CONCENTRATION",
            top_symbol_share <= config["maximum_top_symbol_share_percent"],
            round(top_symbol_share, 10),
            float(config["maximum_top_symbol_share_percent"]),
            "HIGH",
            "Top symbol share must stay below concentration cap.",
        ),
        DiversificationGateRecord(
            "TOP_TIMEFRAME_CONCENTRATION",
            top_timeframe_share <= config["maximum_top_timeframe_share_percent"],
            round(top_timeframe_share, 10),
            float(config["maximum_top_timeframe_share_percent"]),
            "HIGH",
            "Top timeframe share must stay below concentration cap.",
        ),
    ]


def build_findings(
    top_state: str,
    top_state_share: float,
    top_symbol: str,
    top_symbol_share: float,
    top_timeframe: str,
    top_timeframe_share: float,
    state_count: int,
    symbol_count: int,
    timeframe_count: int,
    config: Dict[str, float],
) -> List[DiversificationFindingRecord]:
    findings: List[DiversificationFindingRecord] = []

    findings.append(DiversificationFindingRecord(
        "STATE_DIVERSIFICATION",
        "PASS" if state_count >= config["minimum_state_count"] and top_state_share <= config["maximum_top_state_share_percent"] else "FAIL",
        "HIGH",
        f"{top_state}:{top_state_share:.4f}% across {state_count} states",
        "State diversification is acceptable only if multiple states exist and top-state concentration is under cap.",
    ))

    findings.append(DiversificationFindingRecord(
        "SYMBOL_DIVERSIFICATION",
        "PASS" if symbol_count >= config["minimum_symbol_count"] and top_symbol_share <= config["maximum_top_symbol_share_percent"] else "FAIL",
        "HIGH",
        f"{top_symbol}:{top_symbol_share:.4f}% across {symbol_count} symbols",
        "Apply symbol-cap diversification repair if top symbol exceeds cap.",
    ))

    findings.append(DiversificationFindingRecord(
        "TIMEFRAME_DIVERSIFICATION",
        "PASS" if timeframe_count >= config["minimum_timeframe_count"] and top_timeframe_share <= config["maximum_top_timeframe_share_percent"] else "FAIL",
        "HIGH",
        f"{top_timeframe}:{top_timeframe_share:.4f}% across {timeframe_count} timeframes",
        "Apply timeframe-cap diversification repair if top timeframe exceeds cap.",
    ))

    if top_symbol_share > config["warning_top_symbol_share_percent"]:
        findings.append(DiversificationFindingRecord(
            "SYMBOL_CONCENTRATION_WARNING",
            "WARN",
            "MEDIUM",
            f"{top_symbol}:{top_symbol_share:.4f}%",
            "Top symbol is elevated; candidate selection should be capped before any shadow execution.",
        ))

    if top_timeframe_share > config["warning_top_timeframe_share_percent"]:
        findings.append(DiversificationFindingRecord(
            "TIMEFRAME_CONCENTRATION_WARNING",
            "WARN",
            "MEDIUM",
            f"{top_timeframe}:{top_timeframe_share:.4f}%",
            "Top timeframe is elevated; candidate selection should be capped before any shadow execution.",
        ))

    return findings


def run_large_sample_diversification_sensitivity_rerun(
    large_sample_dir: Path | str = DEFAULT_LARGE_SAMPLE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    large_sample_dir = Path(large_sample_dir)
    output_dir = Path(output_dir)

    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    cfg = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in cfg:
                cfg[key] = _safe_float(value, cfg[key])

    source_report = _read_json(large_sample_dir / "large_sample_builder_report.json")
    rows = _read_csv(large_sample_dir / "large_sample_records.csv")
    candidate_rows = [row for row in rows if _is_candidate(row)]
    distribution = build_dimension_distribution(rows)
    gates = build_gates(rows, distribution, cfg)

    _write_csv(output_dir / "large_sample_diversification_distribution.csv", [asdict(row) for row in distribution])
    _write_csv(output_dir / "large_sample_diversification_gates.csv", [asdict(row) for row in gates])

    candidate_scores = [_score(row) for row in candidate_rows]
    top_state, top_state_share, state_count, top_state_candidate_count = _top(distribution, "market_state")
    top_symbol, top_symbol_share, symbol_count, top_symbol_candidate_count = _top(distribution, "symbol")
    top_timeframe, top_timeframe_share, timeframe_count, top_timeframe_candidate_count = _top(distribution, "timeframe")

    findings = build_findings(
        top_state=top_state,
        top_state_share=top_state_share,
        top_symbol=top_symbol,
        top_symbol_share=top_symbol_share,
        top_timeframe=top_timeframe,
        top_timeframe_share=top_timeframe_share,
        state_count=state_count,
        symbol_count=symbol_count,
        timeframe_count=timeframe_count,
        config=cfg,
    )
    _write_csv(output_dir / "large_sample_diversification_findings.csv", [asdict(row) for row in findings])

    critical_fail_count = sum(1 for gate in gates if (not gate.passed and gate.severity == "CRITICAL"))
    high_fail_count = sum(1 for gate in gates if (not gate.passed and gate.severity == "HIGH"))
    warning_count = sum(1 for finding in findings if finding.finding_status == "WARN")

    blockers: List[str] = []
    if source_report and not source_report.get("next_diversification_sensitivity_rerun_required", False):
        blockers.append("SOURCE_LARGE_SAMPLE_NOT_READY_FOR_RERUN")
    if len(rows) < cfg["minimum_large_sample_record_count"]:
        blockers.append("INSUFFICIENT_LARGE_SAMPLE_RECORD_COUNT")
    if len(candidate_rows) < cfg["minimum_candidate_count"]:
        blockers.append("INSUFFICIENT_CANDIDATE_COUNT")
    if critical_fail_count > 0:
        blockers.append("CRITICAL_DIVERSIFICATION_GATE_FAILURES_PRESENT")

    source_ready = not blockers
    concentration_repair_required = source_ready and high_fail_count > 0
    quality_review_allowed = source_ready and high_fail_count == 0

    if not source_ready:
        decision = DECISION_HELD
    elif concentration_repair_required:
        decision = DECISION_READY
    else:
        decision = DECISION_PASSED

    report = {
        "large_sample_diversification_sensitivity_status": STATUS_COMPLETED,
        "large_sample_diversification_sensitivity_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_large_sample_report_loaded": bool(source_report),
        "source_large_sample_decision": source_report.get("expansion_source_discovery_large_sample_decision"),
        "source_next_diversification_sensitivity_rerun_required": bool(source_report.get("next_diversification_sensitivity_rerun_required", False)),
        "large_sample_record_count": len(rows),
        "large_sample_candidate_count": len(candidate_rows),
        "candidate_share_percent": round(len(candidate_rows) / max(len(rows), 1) * 100.0, 10),
        "candidate_score_avg": round(mean(candidate_scores), 10) if candidate_scores else 0.0,
        "candidate_score_median": round(median(candidate_scores), 10) if candidate_scores else 0.0,
        "candidate_score_std": round(pstdev(candidate_scores), 10) if len(candidate_scores) > 1 else 0.0,
        "candidate_state_count": state_count,
        "candidate_symbol_count": symbol_count,
        "candidate_timeframe_count": timeframe_count,
        "dominant_state": top_state,
        "top_state_candidate_count": top_state_candidate_count,
        "top_state_share_percent": round(top_state_share, 10),
        "dominant_symbol": top_symbol,
        "top_symbol_candidate_count": top_symbol_candidate_count,
        "top_symbol_share_percent": round(top_symbol_share, 10),
        "dominant_timeframe": top_timeframe,
        "top_timeframe_candidate_count": top_timeframe_candidate_count,
        "top_timeframe_share_percent": round(top_timeframe_share, 10),
        "state_diversification_passed": state_count >= cfg["minimum_state_count"] and top_state_share <= cfg["maximum_top_state_share_percent"],
        "symbol_diversification_passed": symbol_count >= cfg["minimum_symbol_count"] and top_symbol_share <= cfg["maximum_top_symbol_share_percent"],
        "timeframe_diversification_passed": timeframe_count >= cfg["minimum_timeframe_count"] and top_timeframe_share <= cfg["maximum_top_timeframe_share_percent"],
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        "warning_count": warning_count,
        "concentration_repair_required": concentration_repair_required,
        "symbol_timeframe_diversification_repair_required": concentration_repair_required,
        "candidate_quality_review_allowed": quality_review_allowed,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_symbol_timeframe_diversification_repair_required": concentration_repair_required,
        "next_candidate_quality_review_allowed": quality_review_allowed,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "large_sample_diversification_sensitivity_report.json", report)

    if progress:
        for key in [
            "large_sample_diversification_sensitivity_status",
            "large_sample_diversification_sensitivity_decision",
            "version",
            "source_large_sample_decision",
            "large_sample_record_count",
            "large_sample_candidate_count",
            "candidate_share_percent",
            "candidate_score_avg",
            "candidate_score_std",
            "candidate_state_count",
            "candidate_symbol_count",
            "candidate_timeframe_count",
            "dominant_state",
            "top_state_share_percent",
            "dominant_symbol",
            "top_symbol_share_percent",
            "dominant_timeframe",
            "top_timeframe_share_percent",
            "state_diversification_passed",
            "symbol_diversification_passed",
            "timeframe_diversification_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "warning_count",
            "concentration_repair_required",
            "candidate_quality_review_allowed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_symbol_timeframe_diversification_repair_required",
            "next_candidate_quality_review_allowed",
            "next_paperbroker_shadow_review_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_large_sample_diversification_sensitivity_rerun(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_large_sample_diversification_sensitivity_rerun(
        large_sample_dir=DEFAULT_LARGE_SAMPLE_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--large-sample-dir", default=str(DEFAULT_LARGE_SAMPLE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--maximum-top-symbol-share-percent", type=float, default=float(DEFAULT_CONFIG["maximum_top_symbol_share_percent"]))
    parser.add_argument("--maximum-top-timeframe-share-percent", type=float, default=float(DEFAULT_CONFIG["maximum_top_timeframe_share_percent"]))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    config = {
        "maximum_top_symbol_share_percent": args.maximum_top_symbol_share_percent,
        "maximum_top_timeframe_share_percent": args.maximum_top_timeframe_share_percent,
    }

    run_large_sample_diversification_sensitivity_rerun(
        large_sample_dir=Path(args.large_sample_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        config=config,
    )


if __name__ == "__main__":
    main()
