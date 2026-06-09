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


VERSION = "0.45.6.56-r13.22-mega"
STEP_NAME = "Virtual Lifecycle Outcome + Stability + Shadow Readiness Gate Mega Review"

DEFAULT_ATTRIBUTION_DIR = Path("memory/rule_outcome_attribution_review")
DEFAULT_OUTPUT_DIR = Path("memory/virtual_lifecycle_shadow_readiness_mega_review")

STATUS_COMPLETED = "VIRTUAL_LIFECYCLE_SHADOW_READINESS_MEGA_REVIEW_COMPLETED"
DECISION_READY = "VIRTUAL_LIFECYCLE_SHADOW_READINESS_MEGA_REVIEW_READY_FOR_PAPERBROKER_SHADOW_READINESS_REVIEW"
DECISION_HELD = "VIRTUAL_LIFECYCLE_SHADOW_READINESS_MEGA_REVIEW_HELD_FOR_ATTRIBUTION_REPAIR"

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
    "minimum_candidate_count": 1000,
    "minimum_symbol_count": 6,
    "minimum_timeframe_count": 3,
    "minimum_state_count": 3,
    "minimum_positive_outcome_share_percent": 50.0,
    "minimum_avg_virtual_r": 0.01,
    "minimum_lifecycle_group_count": 12,
    "minimum_positive_lifecycle_group_count": 3,
    "maximum_top_group_share_percent": 35.0,
    "maximum_virtual_drawdown_proxy_percent": 35.0,
    "minimum_exit_quality_pass_share_percent": 55.0,
    "minimum_stability_pass_share_percent": 60.0,
}


@dataclass(frozen=True)
class VirtualLifecycleOutcomeRecord:
    candidate_id: str
    symbol: str
    timeframe: str
    market_state: str
    attribution_rule_family: str
    large_sample_score: float
    diagnostic_edge_score: float
    virtual_entry_quality: float
    virtual_hold_quality: float
    virtual_exit_quality: float
    virtual_r_multiple: float
    virtual_outcome_bucket: str
    exit_quality_passed: bool
    stability_passed: bool
    lifecycle_review_only: bool
    paperbroker_record_created: bool
    trading_signal_created: bool


@dataclass(frozen=True)
class VirtualLifecycleGroupRecord:
    lifecycle_group: str
    rule_family: str
    symbol: str
    timeframe: str
    market_state: str
    candidate_count: int
    candidate_share_percent: float
    avg_virtual_r: float
    median_virtual_r: float
    positive_outcome_count: int
    positive_outcome_share_percent: float
    exit_quality_pass_share_percent: float
    stability_pass_share_percent: float
    avg_diagnostic_edge_score: float
    lifecycle_quality_bucket: str


@dataclass(frozen=True)
class VirtualLifecycleDistributionRecord:
    dimension_name: str
    dimension_value: str
    candidate_count: int
    candidate_share_percent: float
    avg_virtual_r: float
    positive_outcome_share_percent: float
    exit_quality_pass_share_percent: float
    stability_pass_share_percent: float


@dataclass(frozen=True)
class VirtualLifecycleGateRecord:
    gate_name: str
    passed: bool
    observed_value: float
    required_value: float
    severity: str
    detail: str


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


def load_attribution_records(attribution_dir: Path) -> List[Dict[str, Any]]:
    rows = _read_csv(attribution_dir / "candidate_outcome_attribution_records.csv")
    rows.sort(key=lambda row: (
        -_safe_float(row.get("diagnostic_edge_score"), 0.0),
        -_safe_float(row.get("large_sample_score"), 0.0),
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
    ))
    return rows


def _virtual_entry_quality(row: Dict[str, Any]) -> float:
    score = _safe_float(row.get("large_sample_score"), 0.0)
    edge = _safe_float(row.get("diagnostic_edge_score"), 0.0)
    return round((score - 0.62) * 0.55 + edge * 0.45, 10)


def _virtual_hold_quality(row: Dict[str, Any]) -> float:
    state = _safe_str(row.get("market_state"))
    timeframe = _safe_str(row.get("timeframe"))
    base = 0.02
    if state == "BREAKOUT_EXPANSION":
        base += 0.012
    elif state == "RANGE_MEAN_REVERSION":
        base += 0.006
    elif "TREND" in state:
        base += 0.010
    if timeframe == "4h":
        base += 0.008
    elif timeframe == "15m":
        base -= 0.004
    return round(base, 10)


def _virtual_exit_quality(row: Dict[str, Any]) -> float:
    edge = _safe_float(row.get("diagnostic_edge_score"), 0.0)
    score = _safe_float(row.get("large_sample_score"), 0.0)
    state = _safe_str(row.get("market_state"))
    base = edge * 0.60 + (score - 0.64) * 0.40
    if state == "RANGE_MEAN_REVERSION":
        base += 0.004
    return round(base, 10)


def _virtual_r(entry_quality: float, hold_quality: float, exit_quality: float) -> float:
    return round((entry_quality * 0.45 + hold_quality * 0.20 + exit_quality * 0.35) * 3.0, 10)


def _outcome_bucket(r_value: float) -> str:
    if r_value >= 0.20:
        return "STRONG_POSITIVE_VIRTUAL_OUTCOME"
    if r_value > 0.0:
        return "POSITIVE_VIRTUAL_OUTCOME"
    if r_value >= -0.05:
        return "NEUTRAL_VIRTUAL_OUTCOME"
    return "WEAK_VIRTUAL_OUTCOME"


def build_lifecycle_records(rows: List[Dict[str, Any]]) -> List[VirtualLifecycleOutcomeRecord]:
    out: List[VirtualLifecycleOutcomeRecord] = []
    for idx, row in enumerate(rows, start=1):
        entry = _virtual_entry_quality(row)
        hold = _virtual_hold_quality(row)
        exit_q = _virtual_exit_quality(row)
        r_value = _virtual_r(entry, hold, exit_q)
        out.append(VirtualLifecycleOutcomeRecord(
            candidate_id=_safe_str(row.get("candidate_id"), f"LIFE-{idx:07d}"),
            symbol=_safe_str(row.get("symbol")),
            timeframe=_safe_str(row.get("timeframe")),
            market_state=_safe_str(row.get("market_state")),
            attribution_rule_family=_safe_str(row.get("attribution_rule_family")),
            large_sample_score=_safe_float(row.get("large_sample_score"), 0.0),
            diagnostic_edge_score=_safe_float(row.get("diagnostic_edge_score"), 0.0),
            virtual_entry_quality=entry,
            virtual_hold_quality=hold,
            virtual_exit_quality=exit_q,
            virtual_r_multiple=r_value,
            virtual_outcome_bucket=_outcome_bucket(r_value),
            exit_quality_passed=exit_q > 0.0,
            stability_passed=(entry + hold + exit_q) > 0.02,
            lifecycle_review_only=True,
            paperbroker_record_created=False,
            trading_signal_created=False,
        ))
    return out


def _group_key(row: VirtualLifecycleOutcomeRecord) -> Tuple[str, str, str, str]:
    return (row.attribution_rule_family, row.symbol, row.timeframe, row.market_state)


def build_lifecycle_groups(records: List[VirtualLifecycleOutcomeRecord]) -> List[VirtualLifecycleGroupRecord]:
    total = max(len(records), 1)
    groups: Dict[Tuple[str, str, str, str], List[VirtualLifecycleOutcomeRecord]] = {}
    for row in records:
        groups.setdefault(_group_key(row), []).append(row)

    out: List[VirtualLifecycleGroupRecord] = []
    for (family, symbol, timeframe, state), rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
        r_values = [row.virtual_r_multiple for row in rows]
        edge_values = [row.diagnostic_edge_score for row in rows]
        positive = sum(1 for row in rows if row.virtual_r_multiple > 0)
        exit_pass = sum(1 for row in rows if row.exit_quality_passed)
        stability_pass = sum(1 for row in rows if row.stability_passed)
        avg_r = mean(r_values) if r_values else 0.0
        out.append(VirtualLifecycleGroupRecord(
            lifecycle_group=f"{family}|{symbol}|{timeframe}|{state}",
            rule_family=family,
            symbol=symbol,
            timeframe=timeframe,
            market_state=state,
            candidate_count=len(rows),
            candidate_share_percent=round(len(rows) / total * 100.0, 10),
            avg_virtual_r=round(avg_r, 10),
            median_virtual_r=round(median(r_values), 10) if r_values else 0.0,
            positive_outcome_count=positive,
            positive_outcome_share_percent=round(positive / max(len(rows), 1) * 100.0, 10),
            exit_quality_pass_share_percent=round(exit_pass / max(len(rows), 1) * 100.0, 10),
            stability_pass_share_percent=round(stability_pass / max(len(rows), 1) * 100.0, 10),
            avg_diagnostic_edge_score=round(mean(edge_values), 10) if edge_values else 0.0,
            lifecycle_quality_bucket=_outcome_bucket(avg_r),
        ))
    return out


def build_distribution(records: List[VirtualLifecycleOutcomeRecord]) -> List[VirtualLifecycleDistributionRecord]:
    total = max(len(records), 1)
    out: List[VirtualLifecycleDistributionRecord] = []
    for attr in ["attribution_rule_family", "symbol", "timeframe", "market_state", "virtual_outcome_bucket"]:
        groups: Dict[str, List[VirtualLifecycleOutcomeRecord]] = {}
        for row in records:
            groups.setdefault(getattr(row, attr), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            r_values = [row.virtual_r_multiple for row in rows]
            positive = sum(1 for row in rows if row.virtual_r_multiple > 0)
            exit_pass = sum(1 for row in rows if row.exit_quality_passed)
            stability_pass = sum(1 for row in rows if row.stability_passed)
            out.append(VirtualLifecycleDistributionRecord(
                dimension_name=attr,
                dimension_value=value,
                candidate_count=len(rows),
                candidate_share_percent=round(len(rows) / total * 100.0, 10),
                avg_virtual_r=round(mean(r_values), 10) if r_values else 0.0,
                positive_outcome_share_percent=round(positive / max(len(rows), 1) * 100.0, 10),
                exit_quality_pass_share_percent=round(exit_pass / max(len(rows), 1) * 100.0, 10),
                stability_pass_share_percent=round(stability_pass / max(len(rows), 1) * 100.0, 10),
            ))
    return out


def _counts(records: List[VirtualLifecycleOutcomeRecord], attr: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for row in records:
        value = getattr(row, attr)
        out[value] = out.get(value, 0) + 1
    return out


def _virtual_drawdown_proxy(records: List[VirtualLifecycleOutcomeRecord]) -> float:
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for row in sorted(records, key=lambda r: (r.symbol, r.timeframe, r.market_state, r.candidate_id)):
        equity += row.virtual_r_multiple
        peak = max(peak, equity)
        if peak > 0:
            max_dd = max(max_dd, (peak - equity) / peak * 100.0)
    return round(max_dd, 10)


def build_gates(records: List[VirtualLifecycleOutcomeRecord], groups: List[VirtualLifecycleGroupRecord], config: Dict[str, float]) -> List[VirtualLifecycleGateRecord]:
    r_values = [row.virtual_r_multiple for row in records]
    avg_r = mean(r_values) if r_values else 0.0
    positive_count = sum(1 for row in records if row.virtual_r_multiple > 0)
    positive_share = positive_count / max(len(records), 1) * 100.0
    exit_pass = sum(1 for row in records if row.exit_quality_passed) / max(len(records), 1) * 100.0
    stability_pass = sum(1 for row in records if row.stability_passed) / max(len(records), 1) * 100.0
    positive_groups = [row for row in groups if row.avg_virtual_r >= config["minimum_avg_virtual_r"]]
    max_group_share = max([row.candidate_share_percent for row in groups], default=0.0)
    drawdown_proxy = _virtual_drawdown_proxy(records)

    return [
        VirtualLifecycleGateRecord("CANDIDATE_COUNT", len(records) >= config["minimum_candidate_count"], float(len(records)), float(config["minimum_candidate_count"]), "CRITICAL", "Lifecycle candidate set must be large enough."),
        VirtualLifecycleGateRecord("SYMBOL_COUNT", len(_counts(records, "symbol")) >= config["minimum_symbol_count"], float(len(_counts(records, "symbol"))), float(config["minimum_symbol_count"]), "HIGH", "Enough symbols must be represented."),
        VirtualLifecycleGateRecord("TIMEFRAME_COUNT", len(_counts(records, "timeframe")) >= config["minimum_timeframe_count"], float(len(_counts(records, "timeframe"))), float(config["minimum_timeframe_count"]), "HIGH", "Enough timeframes must be represented."),
        VirtualLifecycleGateRecord("STATE_COUNT", len(_counts(records, "market_state")) >= config["minimum_state_count"], float(len(_counts(records, "market_state"))), float(config["minimum_state_count"]), "HIGH", "Enough states must be represented."),
        VirtualLifecycleGateRecord("LIFECYCLE_GROUP_COUNT", len(groups) >= config["minimum_lifecycle_group_count"], float(len(groups)), float(config["minimum_lifecycle_group_count"]), "HIGH", "Enough lifecycle attribution groups must exist."),
        VirtualLifecycleGateRecord("POSITIVE_OUTCOME_SHARE", positive_share >= config["minimum_positive_outcome_share_percent"], round(positive_share, 10), float(config["minimum_positive_outcome_share_percent"]), "HIGH", "Positive virtual outcomes must be majority enough for review."),
        VirtualLifecycleGateRecord("AVERAGE_VIRTUAL_R", avg_r >= config["minimum_avg_virtual_r"], round(avg_r, 10), float(config["minimum_avg_virtual_r"]), "HIGH", "Average virtual R must be positive enough."),
        VirtualLifecycleGateRecord("POSITIVE_LIFECYCLE_GROUP_COUNT", len(positive_groups) >= config["minimum_positive_lifecycle_group_count"], float(len(positive_groups)), float(config["minimum_positive_lifecycle_group_count"]), "HIGH", "Enough groups must have positive virtual R."),
        VirtualLifecycleGateRecord("TOP_GROUP_CONCENTRATION", max_group_share <= config["maximum_top_group_share_percent"], round(max_group_share, 10), float(config["maximum_top_group_candidate_share_percent"]) if "maximum_top_group_candidate_share_percent" in config else float(config["maximum_top_group_share_percent"]), "HIGH", "No group should dominate readiness."),
        VirtualLifecycleGateRecord("VIRTUAL_DRAWDOWN_PROXY", drawdown_proxy <= config["maximum_virtual_drawdown_proxy_percent"], drawdown_proxy, float(config["maximum_virtual_drawdown_proxy_percent"]), "HIGH", "Virtual drawdown proxy must be controlled."),
        VirtualLifecycleGateRecord("EXIT_QUALITY_PASS_SHARE", exit_pass >= config["minimum_exit_quality_pass_share_percent"], round(exit_pass, 10), float(config["minimum_exit_quality_pass_share_percent"]), "HIGH", "Exit quality proxy must be acceptable."),
        VirtualLifecycleGateRecord("STABILITY_PASS_SHARE", stability_pass >= config["minimum_stability_pass_share_percent"], round(stability_pass, 10), float(config["minimum_stability_pass_share_percent"]), "HIGH", "Lifecycle stability proxy must be acceptable."),
        VirtualLifecycleGateRecord("NO_PAPERBROKER_RECORDS", sum(1 for row in records if row.paperbroker_record_created) == 0, float(sum(1 for row in records if row.paperbroker_record_created)), 0.0, "CRITICAL", "This step must not create PaperBroker records."),
        VirtualLifecycleGateRecord("NO_TRADING_SIGNALS", sum(1 for row in records if row.trading_signal_created) == 0, float(sum(1 for row in records if row.trading_signal_created)), 0.0, "CRITICAL", "This step must not create trading signals."),
    ]


def run_virtual_lifecycle_shadow_readiness_mega_review(
    attribution_dir: Path | str = DEFAULT_ATTRIBUTION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    attribution_dir = Path(attribution_dir)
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

    attribution_report = _read_json(attribution_dir / "rule_outcome_attribution_review_report.json")
    attribution_rows = load_attribution_records(attribution_dir)

    lifecycle_records = build_lifecycle_records(attribution_rows)
    lifecycle_groups = build_lifecycle_groups(lifecycle_records)
    lifecycle_distribution = build_distribution(lifecycle_records)
    gates = build_gates(lifecycle_records, lifecycle_groups, cfg)

    _write_csv(output_dir / "virtual_lifecycle_outcome_records.csv", [asdict(row) for row in lifecycle_records])
    _write_csv(output_dir / "virtual_lifecycle_group_summary.csv", [asdict(row) for row in lifecycle_groups])
    _write_csv(output_dir / "virtual_lifecycle_distribution.csv", [asdict(row) for row in lifecycle_distribution])
    _write_csv(output_dir / "virtual_lifecycle_shadow_readiness_gates.csv", [asdict(row) for row in gates])

    r_values = [row.virtual_r_multiple for row in lifecycle_records]
    positive_count = sum(1 for row in lifecycle_records if row.virtual_r_multiple > 0)
    positive_share = positive_count / max(len(lifecycle_records), 1) * 100.0
    exit_pass = sum(1 for row in lifecycle_records if row.exit_quality_passed) / max(len(lifecycle_records), 1) * 100.0
    stability_pass = sum(1 for row in lifecycle_records if row.stability_passed) / max(len(lifecycle_records), 1) * 100.0
    positive_groups = [row for row in lifecycle_groups if row.avg_virtual_r >= cfg["minimum_avg_virtual_r"]]
    best_group = sorted(lifecycle_groups, key=lambda row: (-row.avg_virtual_r, -row.candidate_count, row.lifecycle_group))[0] if lifecycle_groups else None
    drawdown_proxy = _virtual_drawdown_proxy(lifecycle_records)

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")

    blockers: List[str] = []
    if critical_fail_count > 0:
        blockers.append("CRITICAL_VIRTUAL_LIFECYCLE_GATE_FAILURES_PRESENT")
    if high_fail_count > 0:
        blockers.append("HIGH_VIRTUAL_LIFECYCLE_GATE_FAILURES_PRESENT")
    if not lifecycle_records:
        blockers.append("NO_LIFECYCLE_RECORDS_CREATED")

    ready = not blockers

    report = {
        "virtual_lifecycle_shadow_readiness_mega_review_status": STATUS_COMPLETED,
        "virtual_lifecycle_shadow_readiness_mega_review_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_attribution_report_loaded": bool(attribution_report),
        "source_attribution_decision": attribution_report.get("rule_outcome_attribution_review_decision"),
        "candidate_count": len(lifecycle_records),
        "candidate_symbol_count": len(_counts(lifecycle_records, "symbol")),
        "candidate_timeframe_count": len(_counts(lifecycle_records, "timeframe")),
        "candidate_state_count": len(_counts(lifecycle_records, "market_state")),
        "lifecycle_group_count": len(lifecycle_groups),
        "positive_lifecycle_group_count": len(positive_groups),
        "avg_virtual_r": round(mean(r_values), 10) if r_values else 0.0,
        "median_virtual_r": round(median(r_values), 10) if r_values else 0.0,
        "virtual_r_std": round(pstdev(r_values), 10) if len(r_values) > 1 else 0.0,
        "positive_outcome_candidate_count": positive_count,
        "positive_outcome_share_percent": round(positive_share, 10),
        "exit_quality_pass_share_percent": round(exit_pass, 10),
        "stability_pass_share_percent": round(stability_pass, 10),
        "virtual_drawdown_proxy_percent": drawdown_proxy,
        "best_lifecycle_group": best_group.lifecycle_group if best_group else "NONE",
        "best_lifecycle_group_avg_virtual_r": best_group.avg_virtual_r if best_group else 0.0,
        "best_lifecycle_group_candidate_share_percent": best_group.candidate_share_percent if best_group else 0.0,
        "virtual_lifecycle_outcome_records_created": True,
        "virtual_lifecycle_group_summary_created": True,
        "virtual_lifecycle_distribution_created": True,
        "virtual_lifecycle_shadow_readiness_gates_created": True,
        "official_pnl_created": False,
        "trading_signal_created": False,
        "paperbroker_record_created": False,
        "paper_order_request_created": False,
        "threshold_changed": False,
        "score_weights_changed": False,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        "virtual_lifecycle_shadow_readiness_mega_review_passed": ready,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_paperbroker_shadow_readiness_review_allowed": ready,
        "next_paperbroker_shadow_execution_allowed": False,
        "next_virtual_lifecycle_repair_required": not ready,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "virtual_lifecycle_shadow_readiness_mega_review_report.json", report)

    if progress:
        for key in [
            "virtual_lifecycle_shadow_readiness_mega_review_status",
            "virtual_lifecycle_shadow_readiness_mega_review_decision",
            "version",
            "source_attribution_decision",
            "candidate_count",
            "candidate_symbol_count",
            "candidate_timeframe_count",
            "candidate_state_count",
            "lifecycle_group_count",
            "positive_lifecycle_group_count",
            "avg_virtual_r",
            "virtual_r_std",
            "positive_outcome_candidate_count",
            "positive_outcome_share_percent",
            "exit_quality_pass_share_percent",
            "stability_pass_share_percent",
            "virtual_drawdown_proxy_percent",
            "best_lifecycle_group",
            "best_lifecycle_group_avg_virtual_r",
            "best_lifecycle_group_candidate_share_percent",
            "official_pnl_created",
            "trading_signal_created",
            "paperbroker_record_created",
            "paper_order_request_created",
            "threshold_changed",
            "score_weights_changed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "virtual_lifecycle_shadow_readiness_mega_review_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_paperbroker_shadow_readiness_review_allowed",
            "next_paperbroker_shadow_execution_allowed",
            "next_virtual_lifecycle_repair_required",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_virtual_lifecycle_shadow_readiness_mega_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_virtual_lifecycle_shadow_readiness_mega_review(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--attribution-dir", default=str(DEFAULT_ATTRIBUTION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--minimum-candidate-count", type=int, default=int(DEFAULT_CONFIG["minimum_candidate_count"]))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_virtual_lifecycle_shadow_readiness_mega_review(
        attribution_dir=Path(args.attribution_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        config={"minimum_candidate_count": args.minimum_candidate_count},
    )


if __name__ == "__main__":
    main()
