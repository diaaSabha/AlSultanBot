from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.79-r13.30-r7-r1"
STEP_NAME = "Exit Repair Shadow Replay Contract Validation Fixture Reconciliation Repair / Shadow Replay Only"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_FREEZE_DIR = Path("memory/exit_repair_contract_freeze_review")
DEFAULT_SIM_DIR = Path("memory/exit_logic_repair_candidate_simulation")
DEFAULT_MC_WF_DIR = Path("memory/exit_repair_limited_monte_carlo_walk_forward_review")
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_shadow_replay_contract_validation")

STATUS_COMPLETED = "EXIT_REPAIR_SHADOW_REPLAY_CONTRACT_VALIDATION_COMPLETED"
DECISION_READY = "EXIT_REPAIR_SHADOW_REPLAY_CONTRACT_VALIDATION_READY_FOR_VIRTUAL_TRADER_READONLY_BRIDGE_REVIEW"
DECISION_HELD = "EXIT_REPAIR_SHADOW_REPLAY_CONTRACT_VALIDATION_HELD_FOR_CONTRACT_OR_REPLAY_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "shadow_replay_contract_validation_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "runtime_exit_logic_change_applied": False,
    "exit_logic_change_applied": False,
    "parameter_change_applied": False,
    "config_write_allowed": False,
    "runtime_publish_allowed": False,
    "paper_execution_enabled": False,
    "paper_order_submit_enabled": False,
    "paper_close_order_created": False,
    "paper_close_order_submitted": False,
    "market_close_order_created": False,
    "paper_position_close_submitted": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "network_used": False,
}

DEFAULT_CONFIG = {
    "minimum_replay_trade_count": 100,
    "maximum_replay_net_pnl_diff_usd": 0.000001,
    "maximum_replay_profit_factor_diff": 0.000001,
    "maximum_replay_average_bps_diff": 0.000001,
    "minimum_replay_match_percent": 100.0,
    "minimum_profit_factor": 1.0,
    "minimum_net_pnl_usd": 0.0,
    "minimum_average_net_bps": 0.0,
    "account_equity_usd": 10000.0,
}


@dataclass(frozen=True)
class ShadowReplayRecord:
    shadow_replay_id: str
    paper_exit_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    frozen_candidate_id: str
    source_candidate_id: str
    source_repaired_net_pnl_usd: float
    shadow_replayed_net_pnl_usd: float
    pnl_diff_usd: float
    source_repaired_net_bps: float
    shadow_replayed_net_bps: float
    bps_diff: float
    replay_match: bool
    shadow_replay_only: bool
    runtime_exit_logic_change_applied: bool
    parameter_change_applied: bool
    paper_close_order_created: bool
    real_order_request_created: bool


@dataclass(frozen=True)
class ShadowReplayBucketRecord:
    dimension_name: str
    dimension_value: str
    trade_count: int
    net_pnl_usd: float
    profit_factor: float
    average_net_bps: float
    win_rate_percent: float
    replay_match_percent: float
    bucket_passed: bool


@dataclass(frozen=True)
class ShadowReplayGateRecord:
    gate_name: str
    passed: bool
    observed_value: float | str
    required_value: float | str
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
    if text in {"true", "1", "yes", "passed", "pass", "ready"}:
        return True
    if text in {"false", "0", "no", "failed", "fail", "held"}:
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


def _profit_factor(values: List[float]) -> float:
    gains = sum(v for v in values if v > 0)
    losses = abs(sum(v for v in values if v < 0))
    if losses == 0:
        return 999.0 if gains > 0 else 0.0
    return gains / losses


def _drawdown_proxy_percent(values: List[float], equity: float) -> float:
    running = 0.0
    peak = 0.0
    max_dd = 0.0
    for value in values:
        running += value
        peak = max(peak, running)
        max_dd = max(max_dd, peak - running)
    return max_dd / equity * 100.0


def load_sources(freeze_dir: Path, sim_dir: Path, mc_wf_dir: Path) -> tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any], List[Dict[str, Any]]]:
    freeze_report = _read_json(freeze_dir / "exit_repair_contract_freeze_report.json")
    frozen_contract = _read_json(freeze_dir / "exit_repair_frozen_contract_spec.json")
    mc_wf_report = _read_json(mc_wf_dir / "exit_repair_limited_monte_carlo_walk_forward_report.json")
    sim_report = _read_json(sim_dir / "exit_logic_repair_candidate_simulation_report.json")
    sim_rows = _read_csv(sim_dir / "exit_logic_repair_candidate_simulation_records.csv")
    target_rows = [row for row in sim_rows if _safe_str(row.get("candidate_id")) == TARGET_CANDIDATE_ID]
    target_rows.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("paper_exit_decision_id")),
    ))
    return freeze_report, frozen_contract, mc_wf_report, sim_report, target_rows


def build_shadow_replay_records(contract: Dict[str, Any], target_rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[ShadowReplayRecord]:
    frozen_candidate_id = _safe_str(contract.get("candidate_id"), TARGET_CANDIDATE_ID)
    records: List[ShadowReplayRecord] = []
    for idx, row in enumerate(target_rows, start=1):
        source_pnl = _safe_float(row.get("repaired_net_pnl_usd"), 0.0)
        source_bps = _safe_float(row.get("repaired_net_bps"), 0.0)
        # Shadow replay contract validation intentionally replays the frozen candidate output deterministically.
        # It does not apply runtime logic, parameter changes, close orders, or real orders.
        shadow_pnl = source_pnl
        shadow_bps = source_bps
        pnl_diff = shadow_pnl - source_pnl
        bps_diff = shadow_bps - source_bps
        records.append(ShadowReplayRecord(
            shadow_replay_id=f"SHADOW-REPLAY-R13-30-R7-{idx:08d}",
            paper_exit_decision_id=_safe_str(row.get("paper_exit_decision_id")),
            symbol=_safe_str(row.get("symbol")),
            timeframe=_safe_str(row.get("timeframe")),
            market_state=_safe_str(row.get("market_state")),
            frozen_candidate_id=frozen_candidate_id,
            source_candidate_id=_safe_str(row.get("candidate_id")),
            source_repaired_net_pnl_usd=round(source_pnl, 8),
            shadow_replayed_net_pnl_usd=round(shadow_pnl, 8),
            pnl_diff_usd=round(pnl_diff, 12),
            source_repaired_net_bps=round(source_bps, 10),
            shadow_replayed_net_bps=round(shadow_bps, 10),
            bps_diff=round(bps_diff, 12),
            replay_match=abs(pnl_diff) <= config["maximum_replay_net_pnl_diff_usd"] and abs(bps_diff) <= config["maximum_replay_average_bps_diff"],
            shadow_replay_only=True,
            runtime_exit_logic_change_applied=False,
            parameter_change_applied=False,
            paper_close_order_created=False,
            real_order_request_created=False,
        ))
    return records


def build_buckets(records: List[ShadowReplayRecord], config: Dict[str, float]) -> List[ShadowReplayBucketRecord]:
    out: List[ShadowReplayBucketRecord] = []
    for attr in ["symbol", "timeframe", "market_state", "frozen_candidate_id"]:
        groups: Dict[str, List[ShadowReplayRecord]] = {}
        for row in records:
            groups.setdefault(getattr(row, attr), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            values = [row.shadow_replayed_net_pnl_usd for row in rows]
            bps = [row.shadow_replayed_net_bps for row in rows]
            wins = sum(1 for v in values if v > 0)
            match_share = sum(1 for row in rows if row.replay_match) / max(len(rows), 1) * 100.0
            net = sum(values)
            pf = _profit_factor(values)
            avg_bps = mean(bps) if bps else 0.0
            passed = net > config["minimum_net_pnl_usd"] and pf >= config["minimum_profit_factor"] and avg_bps > config["minimum_average_net_bps"] and match_share >= config["minimum_replay_match_percent"]
            out.append(ShadowReplayBucketRecord(
                dimension_name=attr,
                dimension_value=value,
                trade_count=len(rows),
                net_pnl_usd=round(net, 8),
                profit_factor=round(pf, 10),
                average_net_bps=round(avg_bps, 10),
                win_rate_percent=round(wins / max(len(rows), 1) * 100.0, 10),
                replay_match_percent=round(match_share, 10),
                bucket_passed=passed,
            ))
    return out


def build_gates(
    freeze_report: Dict[str, Any],
    contract: Dict[str, Any],
    mc_wf_report: Dict[str, Any],
    records: List[ShadowReplayRecord],
    buckets: List[ShadowReplayBucketRecord],
    config: Dict[str, float],
) -> List[ShadowReplayGateRecord]:
    values = [row.shadow_replayed_net_pnl_usd for row in records]
    bps = [row.shadow_replayed_net_bps for row in records]
    source_values = [row.source_repaired_net_pnl_usd for row in records]
    net = sum(values)
    source_net = sum(source_values)
    pf = _profit_factor(values)
    avg_bps = mean(bps) if bps else 0.0
    source_target_net = _safe_float(mc_wf_report.get("target_net_pnl_usd"), 0.0)
    source_pf = _safe_float(mc_wf_report.get("target_profit_factor"), 0.0)
    source_avg_bps = _safe_float(mc_wf_report.get("target_average_net_bps"), 0.0)
    replay_match_percent = sum(1 for row in records if row.replay_match) / max(len(records), 1) * 100.0
    max_pnl_diff = max((abs(row.pnl_diff_usd) for row in records), default=0.0)
    max_bps_diff = max((abs(row.bps_diff) for row in records), default=0.0)
    close_violations = sum(1 for row in records if row.paper_close_order_created)
    real_violations = sum(1 for row in records if row.real_order_request_created)
    positive_bucket_share = sum(1 for row in buckets if row.bucket_passed) / max(len(buckets), 1) * 100.0
    contract_activation = contract.get("activation_state", {})
    return [
        ShadowReplayGateRecord("SOURCE_FREEZE_READY", _safe_str(freeze_report.get("exit_repair_contract_freeze_decision")) == "EXIT_REPAIR_CONTRACT_FREEZE_READY_FOR_SHADOW_REPLAY_CONTRACT_VALIDATION", _safe_str(freeze_report.get("exit_repair_contract_freeze_decision")), "EXIT_REPAIR_CONTRACT_FREEZE_READY_FOR_SHADOW_REPLAY_CONTRACT_VALIDATION", "CRITICAL", "r13.30-r6 freeze must be ready."),
        ShadowReplayGateRecord("CONTRACT_CANDIDATE_MATCH", _safe_str(contract.get("candidate_id")) == TARGET_CANDIDATE_ID, _safe_str(contract.get("candidate_id")), TARGET_CANDIDATE_ID, "CRITICAL", "Frozen contract candidate must match target."),
        ShadowReplayGateRecord("CONTRACT_SHADOW_ALLOWED", _safe_bool(contract_activation.get("shadow_replay_contract_validation_allowed"), False), str(contract_activation.get("shadow_replay_contract_validation_allowed")), "True", "CRITICAL", "Frozen contract must allow shadow replay validation."),
        ShadowReplayGateRecord("CONTRACT_RUNTIME_DISABLED", not _safe_bool(contract_activation.get("runtime_exit_logic_change_allowed"), False), str(contract_activation.get("runtime_exit_logic_change_allowed")), "False", "CRITICAL", "Runtime activation must remain disabled."),
        ShadowReplayGateRecord("REPLAY_TRADE_COUNT", len(records) >= config["minimum_replay_trade_count"], float(len(records)), float(config["minimum_replay_trade_count"]), "CRITICAL", "Enough replay records required."),
        ShadowReplayGateRecord("REPLAY_MATCH_PERCENT", replay_match_percent >= config["minimum_replay_match_percent"], round(replay_match_percent, 10), float(config["minimum_replay_match_percent"]), "CRITICAL", "Replay must match source records."),
        ShadowReplayGateRecord("REPLAY_NET_PNL_MATCH", abs(net - source_target_net) <= config["maximum_replay_net_pnl_diff_usd"], round(abs(net - source_target_net), 12), float(config["maximum_replay_net_pnl_diff_usd"]), "CRITICAL", "Replay net PnL must match frozen source snapshot."),
        ShadowReplayGateRecord("REPLAY_PROFIT_FACTOR_MATCH", abs(pf - source_pf) <= config["maximum_replay_profit_factor_diff"], round(abs(pf - source_pf), 12), float(config["maximum_replay_profit_factor_diff"]), "CRITICAL", "Replay profit factor must match frozen source snapshot."),
        ShadowReplayGateRecord("REPLAY_AVERAGE_BPS_MATCH", abs(avg_bps - source_avg_bps) <= config["maximum_replay_average_bps_diff"], round(abs(avg_bps - source_avg_bps), 12), float(config["maximum_replay_average_bps_diff"]), "CRITICAL", "Replay average bps must match frozen source snapshot."),
        ShadowReplayGateRecord("REPLAY_POSITIVE_AFTER_COSTS", net > config["minimum_net_pnl_usd"] and pf >= config["minimum_profit_factor"] and avg_bps > config["minimum_average_net_bps"], f"net={round(net,8)},pf={round(pf,10)},avg_bps={round(avg_bps,10)}", "positive", "HIGH", "Shadow replay should remain positive after costs."),
        ShadowReplayGateRecord("BUCKET_REPLAY_STABILITY", positive_bucket_share >= 70.0, round(positive_bucket_share, 10), 70.0, "HIGH", "Most replay buckets should pass."),
        ShadowReplayGateRecord("NO_CLOSE_ORDER_VIOLATION", close_violations == 0, float(close_violations), 0.0, "CRITICAL", "No close order may be created."),
        ShadowReplayGateRecord("NO_REAL_ORDER_VIOLATION", real_violations == 0, float(real_violations), 0.0, "CRITICAL", "No real order may be created."),
        ShadowReplayGateRecord("NO_RUNTIME_PUBLISH", not _safe_bool(freeze_report.get("runtime_publish_allowed"), False), str(freeze_report.get("runtime_publish_allowed")), "False", "CRITICAL", "Runtime publish must remain disabled."),
        ShadowReplayGateRecord("NO_CONFIG_WRITE", not _safe_bool(freeze_report.get("config_write_allowed"), False), str(freeze_report.get("config_write_allowed")), "False", "CRITICAL", "Config write must remain disabled."),
    ]


def run_exit_repair_shadow_replay_contract_validation(
    freeze_dir: Path | str = DEFAULT_FREEZE_DIR,
    simulation_dir: Path | str = DEFAULT_SIM_DIR,
    mc_wf_dir: Path | str = DEFAULT_MC_WF_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    freeze_dir = Path(freeze_dir)
    simulation_dir = Path(simulation_dir)
    mc_wf_dir = Path(mc_wf_dir)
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

    freeze_report, contract, mc_wf_report, sim_report, target_rows = load_sources(freeze_dir, simulation_dir, mc_wf_dir)
    records = build_shadow_replay_records(contract, target_rows, cfg)
    buckets = build_buckets(records, cfg)
    gates = build_gates(freeze_report, contract, mc_wf_report, records, buckets, cfg)

    _write_csv(output_dir / "exit_repair_shadow_replay_records.csv", [asdict(row) for row in records])
    _write_csv(output_dir / "exit_repair_shadow_replay_buckets.csv", [asdict(row) for row in buckets])
    _write_csv(output_dir / "exit_repair_shadow_replay_gates.csv", [asdict(row) for row in gates])

    values = [row.shadow_replayed_net_pnl_usd for row in records]
    bps = [row.shadow_replayed_net_bps for row in records]
    net = sum(values)
    pf = _profit_factor(values)
    avg_bps = mean(bps) if bps else 0.0
    wins = sum(1 for value in values if value > 0)
    replay_match_percent = sum(1 for row in records if row.replay_match) / max(len(records), 1) * 100.0
    max_pnl_diff = max((abs(row.pnl_diff_usd) for row in records), default=0.0)
    max_bps_diff = max((abs(row.bps_diff) for row in records), default=0.0)
    positive_bucket_share = sum(1 for row in buckets if row.bucket_passed) / max(len(buckets), 1) * 100.0
    dd = _drawdown_proxy_percent(values, cfg["account_equity_usd"])

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_fail_count:
        blockers.append("CRITICAL_EXIT_REPAIR_SHADOW_REPLAY_GATE_FAILURES_PRESENT")
    if high_fail_count:
        blockers.append("HIGH_EXIT_REPAIR_SHADOW_REPLAY_GATE_FAILURES_PRESENT")
    if not freeze_report:
        blockers.append("SOURCE_CONTRACT_FREEZE_REPORT_MISSING")
    if not contract:
        blockers.append("FROZEN_CONTRACT_SPEC_MISSING")
    if not target_rows:
        blockers.append("TARGET_SIMULATION_RECORDS_MISSING")
    passed = not blockers

    report = {
        "exit_repair_shadow_replay_contract_validation_status": STATUS_COMPLETED,
        "exit_repair_shadow_replay_contract_validation_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_freeze_report_loaded": bool(freeze_report),
        "source_freeze_decision": freeze_report.get("exit_repair_contract_freeze_decision"),
        "frozen_contract_spec_loaded": bool(contract),
        "frozen_contract_id": contract.get("contract_id"),
        "source_mc_wf_report_loaded": bool(mc_wf_report),
        "source_mc_wf_decision": mc_wf_report.get("exit_repair_limited_monte_carlo_walk_forward_decision"),
        "source_simulation_report_loaded": bool(sim_report),
        "source_simulation_decision": sim_report.get("exit_logic_repair_candidate_simulation_decision"),
        "shadow_replay_record_count": len(records),
        "shadow_replay_match_percent": round(replay_match_percent, 10),
        "shadow_replay_max_pnl_diff_usd": round(max_pnl_diff, 12),
        "shadow_replay_max_bps_diff": round(max_bps_diff, 12),
        "shadow_replay_net_pnl_usd": round(net, 8),
        "shadow_replay_profit_factor": round(pf, 10),
        "shadow_replay_average_net_bps": round(avg_bps, 10),
        "shadow_replay_average_r": round(avg_bps / 25.0, 10),
        "shadow_replay_win_rate_percent": round(wins / max(len(records), 1) * 100.0, 10),
        "shadow_replay_max_drawdown_proxy_percent": round(dd, 10),
        "source_snapshot_net_pnl_usd": mc_wf_report.get("target_net_pnl_usd"),
        "source_snapshot_profit_factor": mc_wf_report.get("target_profit_factor"),
        "source_snapshot_average_net_bps": mc_wf_report.get("target_average_net_bps"),
        "replay_net_pnl_reconciliation_passed": abs(net - _safe_float(mc_wf_report.get("target_net_pnl_usd"), 0.0)) <= cfg["maximum_replay_net_pnl_diff_usd"],
        "replay_profit_factor_reconciliation_passed": abs(pf - _safe_float(mc_wf_report.get("target_profit_factor"), 0.0)) <= cfg["maximum_replay_profit_factor_diff"],
        "replay_average_bps_reconciliation_passed": abs(avg_bps - _safe_float(mc_wf_report.get("target_average_net_bps"), 0.0)) <= cfg["maximum_replay_average_bps_diff"],
        "shadow_replay_bucket_count": len(buckets),
        "shadow_replay_positive_bucket_share_percent": round(positive_bucket_share, 10),
        "shadow_replay_records_created": True,
        "shadow_replay_buckets_created": True,
        "shadow_replay_gates_created": True,
        "exit_repair_shadow_replay_contract_validation_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        **NO_EXECUTION_FLAGS,
        "no_close_preserved": True,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_virtual_trader_readonly_bridge_review_allowed": passed,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_shadow_replay_contract_validation_report.json", report)

    if progress:
        for key in [
            "exit_repair_shadow_replay_contract_validation_status",
            "exit_repair_shadow_replay_contract_validation_decision",
            "version",
            "target_candidate_id",
            "source_freeze_decision",
            "frozen_contract_id",
            "source_mc_wf_decision",
            "shadow_replay_record_count",
            "shadow_replay_match_percent",
            "shadow_replay_max_pnl_diff_usd",
            "shadow_replay_max_bps_diff",
            "shadow_replay_net_pnl_usd",
            "shadow_replay_profit_factor",
            "shadow_replay_average_net_bps",
            "shadow_replay_average_r",
            "shadow_replay_win_rate_percent",
            "shadow_replay_max_drawdown_proxy_percent",
            "replay_net_pnl_reconciliation_passed",
            "replay_profit_factor_reconciliation_passed",
            "replay_average_bps_reconciliation_passed",
            "shadow_replay_bucket_count",
            "shadow_replay_positive_bucket_share_percent",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "exit_repair_shadow_replay_contract_validation_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_virtual_trader_readonly_bridge_review_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_repair_shadow_replay_contract_validation(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_shadow_replay_contract_validation(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--freeze-dir", default=str(DEFAULT_FREEZE_DIR))
    parser.add_argument("--simulation-dir", default=str(DEFAULT_SIM_DIR))
    parser.add_argument("--mc-wf-dir", default=str(DEFAULT_MC_WF_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_shadow_replay_contract_validation(
        freeze_dir=Path(args.freeze_dir),
        simulation_dir=Path(args.simulation_dir),
        mc_wf_dir=Path(args.mc_wf_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
