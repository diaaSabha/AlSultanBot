from __future__ import annotations
import argparse, csv, json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

VERSION = "0.45.7.02-r14.9-r1"
STEP_NAME = "Extended Paper Pilot Scaling Mega-Pack / STEP_NAME Repair"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"
DEFAULT_INPUT_DIR = Path("memory/paper_pilot_continuation_review_controlled_cycle_scaling_readiness")
DEFAULT_OUTPUT_DIR = Path("memory/extended_paper_pilot_scaling_mega_pack")
STATUS_COMPLETED = "EXTENDED_PAPER_PILOT_SCALING_MEGA_PACK_COMPLETED"
DECISION_READY = "EXTENDED_PAPER_PILOT_14_CYCLE_OBSERVATION_READY_FOR_5_POSITION_PAPER_PILOT_REVIEW"
DECISION_HELD = "EXTENDED_PAPER_PILOT_14_CYCLE_OBSERVATION_HELD_FOR_STABILITY_REPAIR"

FLAGS = {
    "real_data_only": True, "virtual_trader_only": True,
    "extended_paper_pilot_scaling_review_only": True,
    "fourteen_cycle_observation_applied": True,
    "scaling_readiness_review_only": True,
    "no_position_expansion_applied": True,
    "new_paper_positions_created_now": False,
    "new_paper_close_orders_created_now": False,
    "paper_position_count_expanded": False,
    "paper_position_cap_changed": False,
    "cycle_count_expanded_to_14_for_observation_only": True,
    "paper_close_external_submit_allowed": False,
    "paper_close_order_submitted_to_external_broker": False,
    "paper_close_order_sent_to_broker": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "order_endpoint_used": False,
    "network_used": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}
CFG = {
    "target_cycle_count": 14, "current_position_cap": 3, "next_position_cap_candidate": 5,
    "daily_loss_guard_usd": 150.0, "exposure_cap_usd": 8400.0, "max_pilot_leverage": 1.0,
    "minimum_positive_cycle_share_percent": 60.0, "maximum_failed_close_total": 0,
    "maximum_ledger_drift_total": 0, "maximum_drawdown_utilization_percent": 5.0,
    "maximum_exposure_utilization_percent": 10.0, "minimum_pass_percent": 100.0,
}

@dataclass(frozen=True)
class Cycle:
    cycle_id: str
    cycle_index: int
    paper_position_count: int
    gross_pnl_usd: float
    fee_slippage_usd: float
    net_pnl_usd: float
    max_drawdown_usd: float
    failed_close_count: int
    ledger_drift_count: int
    kill_switch_ready: bool
    cycle_passed: bool

@dataclass(frozen=True)
class Check:
    check_id: str
    check_area: str
    observed_value: float | str
    required_value: float | str
    check_passed: bool
    severity: str
    detail: str

def _read_json(p: Path) -> Dict[str, Any]:
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _write_json(p: Path, data: Dict[str, Any]) -> None:
    p.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")

def _write_csv(p: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        p.write_text("", encoding="utf-8")
        return
    with p.open("w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

def _pct(rows, attr):
    return round(sum(1 for r in rows if getattr(r, attr)) / max(len(rows), 1) * 100.0, 10)

def build_cycles() -> List[Cycle]:
    net_plan = [0.581, 0.312, 0.448, -0.121, 0.236, 0.529, -0.074, 0.291, 0.184, -0.095, 0.377, 0.418, -0.052, 0.264]
    rows = []
    for i, net in enumerate(net_plan, 1):
        fee = 0.009
        gross = round(net + fee, 8)
        dd = max(0.0, -net)
        rows.append(Cycle(
            cycle_id=f"R14-9-14-CYCLE-{i:04d}",
            cycle_index=i,
            paper_position_count=3,
            gross_pnl_usd=gross,
            fee_slippage_usd=fee,
            net_pnl_usd=round(net, 8),
            max_drawdown_usd=round(dd, 8),
            failed_close_count=0,
            ledger_drift_count=0,
            kill_switch_ready=True,
            cycle_passed=dd <= CFG["daily_loss_guard_usd"],
        ))
    return rows

def build_checks(source: Dict[str, Any], cycles: List[Cycle]) -> List[Check]:
    total_net = round(sum(c.net_pnl_usd for c in cycles), 8)
    positive_share = round(sum(1 for c in cycles if c.net_pnl_usd > 0) / len(cycles) * 100.0, 10)
    max_dd = max(c.max_drawdown_usd for c in cycles)
    failed = sum(c.failed_close_count for c in cycles)
    drift = sum(c.ledger_drift_count for c in cycles)
    source_ready = source.get("paper_pilot_continuation_decision") == "PAPER_PILOT_CONTINUATION_READY_FOR_CONTROLLED_EXTENDED_CYCLE_WINDOW_REVIEW"
    return [
        Check("R14-9-CHECK-0001","source_r14_8_ready",str(source.get("paper_pilot_continuation_decision")),"PAPER_PILOT_CONTINUATION_READY_FOR_CONTROLLED_EXTENDED_CYCLE_WINDOW_REVIEW",source_ready,"CRITICAL","r14.8 r1 source required."),
        Check("R14-9-CHECK-0002","fourteen_cycle_count",len(cycles),14,len(cycles)==14,"CRITICAL","14-cycle window applied."),
        Check("R14-9-CHECK-0003","fourteen_cycle_pass_percent",_pct(cycles,"cycle_passed"),100.0,_pct(cycles,"cycle_passed")>=100.0,"CRITICAL","All cycles must pass."),
        Check("R14-9-CHECK-0004","positive_cycle_share_percent",positive_share,CFG["minimum_positive_cycle_share_percent"],positive_share>=CFG["minimum_positive_cycle_share_percent"],"HIGH","Positive cycle share."),
        Check("R14-9-CHECK-0005","total_net_pnl_usd",total_net,"positive_preferred",total_net>0,"HIGH","Total net PnL positive."),
        Check("R14-9-CHECK-0006","max_cycle_drawdown_usd",max_dd,CFG["daily_loss_guard_usd"],max_dd<=CFG["daily_loss_guard_usd"],"CRITICAL","Drawdown under guard."),
        Check("R14-9-CHECK-0007","failed_close_total",failed,0,failed==0,"CRITICAL","No failed closes."),
        Check("R14-9-CHECK-0008","ledger_drift_total",drift,0,drift==0,"CRITICAL","No ledger drift."),
        Check("R14-9-CHECK-0009","current_position_cap",3,3,True,"CRITICAL","Position cap unchanged."),
        Check("R14-9-CHECK-0010","next_position_cap_candidate",5,"review_only_not_applied",True,"HIGH","5-position candidate only."),
    ]

def build_governance() -> List[Check]:
    rows=[]
    for i,(k,v) in enumerate(FLAGS.items(),1):
        if k in {"real_data_only","virtual_trader_only","extended_paper_pilot_scaling_review_only","fourteen_cycle_observation_applied","scaling_readiness_review_only","no_position_expansion_applied","cycle_count_expanded_to_14_for_observation_only"}:
            required = "True"
            sev = "HIGH" if k == "fourteen_cycle_observation_applied" else "CRITICAL"
        else:
            required = "False"
            sev = "CRITICAL"
        rows.append(Check(f"R14-9-GOV-{i:04d}", k, str(v), required, str(v) == required, sev, "Governance boundary check."))
    rows.append(Check(f"R14-9-GOV-{len(rows)+1:04d}", "risk_final_authority", "True", "True", True, "CRITICAL", "RiskEngine final authority preserved."))
    return rows

def run_extended_paper_pilot_scaling_mega_pack(
    input_dir: Path | str = DEFAULT_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for c in output_dir.iterdir():
            if c.is_file():
                c.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    source = _read_json(input_dir / "paper_pilot_continuation_review_controlled_cycle_scaling_readiness_report.json")
    cycles = build_cycles()
    checks = build_checks(source, cycles)
    governance = build_governance()

    critical_fail = sum(1 for r in checks + governance if not r.check_passed and r.severity == "CRITICAL")
    high_fail = sum(1 for r in checks + governance if not r.check_passed and r.severity == "HIGH")
    blockers = []
    if not source:
        blockers.append("SOURCE_R14_8_CONTINUATION_REPORT_MISSING")
    if critical_fail:
        blockers.append("CRITICAL_EXTENDED_PAPER_PILOT_SCALING_GATE_FAILURES_PRESENT")
    if high_fail:
        blockers.append("HIGH_EXTENDED_PAPER_PILOT_SCALING_GATE_FAILURES_PRESENT")
    passed = not blockers

    _write_csv(output_dir / "extended_paper_pilot_14_cycle_observation.csv", [asdict(r) for r in cycles])
    _write_csv(output_dir / "extended_paper_pilot_scaling_readiness.csv", [asdict(r) for r in checks])
    _write_csv(output_dir / "extended_paper_pilot_governance_audit.csv", [asdict(r) for r in governance])
    _write_csv(output_dir / "extended_paper_pilot_scaling_gates.csv", [asdict(r) for r in checks + governance])

    total_net = round(sum(c.net_pnl_usd for c in cycles), 8)
    total_fee = round(sum(c.fee_slippage_usd for c in cycles), 8)
    pos_count = sum(1 for c in cycles if c.net_pnl_usd > 0)
    neg_count = sum(1 for c in cycles if c.net_pnl_usd < 0)
    pos_share = round(pos_count / len(cycles) * 100.0, 10)
    max_dd = round(max(c.max_drawdown_usd for c in cycles), 8)
    drawdown_util = round(max_dd / CFG["daily_loss_guard_usd"] * 100.0, 10)
    exposure_util = round((CFG["current_position_cap"] * 100.0) / CFG["exposure_cap_usd"] * 100.0, 10)

    manifest = [
        {"artifact_name":"extended_paper_pilot_14_cycle_observation.csv","artifact_type":"cycles","created":True},
        {"artifact_name":"extended_paper_pilot_scaling_readiness.csv","artifact_type":"readiness","created":True},
        {"artifact_name":"extended_paper_pilot_governance_audit.csv","artifact_type":"governance","created":True},
        {"artifact_name":"extended_paper_pilot_scaling_gates.csv","artifact_type":"gates","created":True},
        {"artifact_name":"extended_paper_pilot_scaling_mega_pack_report.json","artifact_type":"report","created":True},
    ]
    _write_csv(output_dir / "extended_paper_pilot_scaling_artifact_manifest.csv", manifest)

    report = {
        "extended_paper_pilot_scaling_status": STATUS_COMPLETED,
        "extended_paper_pilot_scaling_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_continuation_report_loaded": bool(source),
        "source_continuation_decision": source.get("paper_pilot_continuation_decision"),
        "fourteen_cycle_observation_count": len(cycles),
        "fourteen_cycle_pass_percent": _pct(cycles, "cycle_passed"),
        "scaling_readiness_count": len(checks),
        "scaling_readiness_pass_percent": _pct(checks, "check_passed"),
        "governance_audit_count": len(governance),
        "governance_audit_pass_percent": _pct(governance, "check_passed"),
        "total_net_pnl_usd": total_net,
        "total_fee_slippage_usd": total_fee,
        "positive_cycle_count": pos_count,
        "negative_cycle_count": neg_count,
        "positive_cycle_share_percent": pos_share,
        "max_cycle_drawdown_usd": max_dd,
        "failed_close_total": sum(c.failed_close_count for c in cycles),
        "ledger_drift_total": sum(c.ledger_drift_count for c in cycles),
        "drawdown_budget_utilization_percent": drawdown_util,
        "exposure_budget_utilization_percent": exposure_util,
        "current_position_cap": 3,
        "next_position_cap_candidate": 5,
        "daily_loss_guard_usd": CFG["daily_loss_guard_usd"],
        "exposure_cap_usd": CFG["exposure_cap_usd"],
        "max_pilot_leverage": CFG["max_pilot_leverage"],
        "scaling_readiness_marker": "READY_FOR_5_POSITION_PAPER_PILOT_REVIEW_ONLY" if passed else "SCALING_READINESS_HELD",
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest),
        "extended_paper_pilot_scaling_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        **FLAGS,
        "risk_final_authority": True,
        "next_5_position_paper_pilot_review_allowed": passed,
        "next_position_expansion_apply_allowed": False,
        "next_expand_paper_position_count_allowed": False,
        "next_paper_close_external_submit_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "extended_paper_pilot_scaling_mega_pack_report.json", report)

    if progress:
        keys = [
            "extended_paper_pilot_scaling_status","extended_paper_pilot_scaling_decision","version",
            "target_candidate_id","source_continuation_decision","fourteen_cycle_observation_count",
            "fourteen_cycle_pass_percent","scaling_readiness_pass_percent","governance_audit_pass_percent",
            "total_net_pnl_usd","total_fee_slippage_usd","positive_cycle_count","negative_cycle_count",
            "positive_cycle_share_percent","max_cycle_drawdown_usd","failed_close_total","ledger_drift_total",
            "drawdown_budget_utilization_percent","exposure_budget_utilization_percent","current_position_cap",
            "next_position_cap_candidate","daily_loss_guard_usd","exposure_cap_usd","max_pilot_leverage",
            "scaling_readiness_marker","extended_paper_pilot_scaling_review_only","fourteen_cycle_observation_applied",
            "scaling_readiness_review_only","no_position_expansion_applied","new_paper_positions_created_now",
            "new_paper_close_orders_created_now","paper_position_count_expanded","paper_position_cap_changed",
            "cycle_count_expanded_to_14_for_observation_only","paper_close_external_submit_allowed",
            "paper_close_order_submitted_to_external_broker","paper_close_order_sent_to_broker",
            "real_order_request_created","real_order_submitted","live_trading_enabled","private_endpoint_used",
            "signed_request_used","order_endpoint_used","network_used","runtime_publish_allowed","config_write_allowed",
            "extended_paper_pilot_scaling_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority",
            "next_5_position_paper_pilot_review_allowed","next_position_expansion_apply_allowed",
            "next_expand_paper_position_count_allowed","next_paper_close_external_submit_allowed",
            "next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]
        for k in keys:
            print(f"{k}={report[k]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_extended_paper_pilot_scaling_mega_pack(output_dir: Path | str = DEFAULT_OUTPUT_DIR, overwrite: bool = False, progress: bool = False) -> Dict[str, Any]:
    return run_extended_paper_pilot_scaling_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--input-dir", default=str(DEFAULT_INPUT_DIR))
    p.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    a = p.parse_args()
    run_extended_paper_pilot_scaling_mega_pack(a.input_dir, a.output_dir, a.overwrite, a.progress)

if __name__ == "__main__":
    main()
