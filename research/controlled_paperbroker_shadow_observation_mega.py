from __future__ import annotations
import argparse, csv, json, math, hashlib
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, List

VERSION = "0.45.6.60-r13.25-mega"
STEP_NAME = "Controlled PaperBroker Shadow Observation + Outcome Monitor + No-Order Safety Reconciliation"
DEFAULT_DRY_RUN_DIR = Path("memory/paperbroker_shadow_dry_run_readback_reconciliation_mega")
DEFAULT_OUTPUT_DIR = Path("memory/controlled_paperbroker_shadow_observation_mega")
STATUS_COMPLETED = "CONTROLLED_PAPERBROKER_SHADOW_OBSERVATION_MEGA_COMPLETED"
DECISION_READY = "CONTROLLED_PAPERBROKER_SHADOW_OBSERVATION_MEGA_READY_FOR_PAPERBROKER_CONTROLLED_PAPER_ORDER_CONTRACT_REVIEW"
DECISION_HELD = "CONTROLLED_PAPERBROKER_SHADOW_OBSERVATION_MEGA_HELD_FOR_DRY_RUN_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True, "virtual_trader_only": True, "shadow_records_only": True,
    "paper_execution_enabled": False, "paperbroker_shadow_execution_enabled": False,
    "paperbroker_controlled_paper_order_enabled": False, "paper_order_request_created": False,
    "paper_order_fill_created": False, "market_close_order_created": False,
    "real_order_request_created": False, "real_order_submitted": False, "live_trading_enabled": False,
    "api_key_required": False, "api_key_input_allowed": False, "private_endpoint_used": False,
    "private_endpoints_allowed": False, "signed_request_used": False, "signed_requests_allowed": False,
    "order_endpoint_used": False, "network_used": False, "leverage_activation_allowed": False,
    "paperbroker_activation_allowed": False, "runtime_publish_allowed": False, "config_write_allowed": False,
}
DEFAULT_CONFIG = {
    "minimum_shadow_dry_record_count": 500, "minimum_observation_count": 500,
    "minimum_symbol_count": 6, "minimum_timeframe_count": 3, "minimum_state_count": 3,
    "minimum_positive_observation_share_percent": 50.0, "minimum_exit_quality_pass_share_percent": 55.0,
    "minimum_stability_pass_share_percent": 60.0, "minimum_observation_readback_match_percent": 100.0,
    "maximum_observation_reconciliation_diff_count": 0, "maximum_order_violation_count": 0,
    "minimum_shadow_action_diversity_count": 1,
}

@dataclass(frozen=True)
class ShadowObservationRecord:
    observation_id: str
    shadow_dry_run_id: str
    source_candidate_id: str
    symbol: str
    timeframe: str
    market_state: str
    rule_family: str
    shadow_action: str
    shadow_decision: str
    virtual_r_multiple: float
    virtual_entry_quality: float
    virtual_hold_quality: float
    virtual_exit_quality: float
    exit_quality_passed: bool
    stability_passed: bool
    observation_outcome_score: float
    observation_quality_bucket: str
    no_order_safety_status: str
    observation_only: bool
    shadow_record_only: bool
    paper_order_request_created: bool
    paper_order_fill_created: bool
    real_order_request_created: bool
    checksum: str

@dataclass(frozen=True)
class ShadowObservationReadbackRecord:
    observation_id: str
    shadow_dry_run_id: str
    checksum_written: str
    checksum_readback: str
    readback_matched: bool
    no_order_flags_clean: bool
    reconciliation_status: str

@dataclass(frozen=True)
class ShadowObservationDistributionRecord:
    dimension_name: str
    dimension_value: str
    observation_count: int
    observation_share_percent: float
    avg_observation_outcome_score: float
    positive_observation_share_percent: float
    exit_quality_pass_share_percent: float
    stability_pass_share_percent: float

@dataclass(frozen=True)
class ShadowObservationGateRecord:
    gate_name: str
    passed: bool
    observed_value: float
    required_value: float
    severity: str
    detail: str

def _now(): return datetime.now(timezone.utc).isoformat()
def _safe_float(v, d=0.0):
    try:
        if v is None: return d
        x=float(v)
        return d if math.isnan(x) or math.isinf(x) else x
    except Exception: return d
def _safe_int(v, d=0):
    try: return int(float(v))
    except Exception: return d
def _safe_str(v, d="UNKNOWN"):
    s = "" if v is None else str(v).strip()
    return s if s else d
def _safe_bool(v, d=False):
    t=str(v).strip().lower()
    if t in {"true","1","yes","ready","passed","pass","approved"}: return True
    if t in {"false","0","no","blocked","failed","fail","rejected"}: return False
    return d
def _read_csv(path: Path):
    if not path.exists(): return []
    with path.open("r", encoding="utf-8", newline="", errors="ignore") as h:
        return list(csv.DictReader(h))
def _read_json(path: Path):
    if not path.exists(): return {}
    try: return json.loads(path.read_text(encoding="utf-8"))
    except Exception: return {}
def _write_csv(path: Path, rows):
    if not rows:
        path.write_text("", encoding="utf-8"); return
    with path.open("w", encoding="utf-8", newline="") as h:
        w=csv.DictWriter(h, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
def _write_json(path: Path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
def _checksum(parts):
    return hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()

def load_shadow_dry_records(dry_run_dir: Path):
    rows = _read_csv(dry_run_dir / "paperbroker_shadow_dry_run_records.csv")
    rows.sort(key=lambda r: (_safe_str(r.get("symbol")), _safe_str(r.get("timeframe")), _safe_str(r.get("market_state")), -_safe_float(r.get("virtual_r_multiple")), _safe_str(r.get("shadow_dry_run_id"))))
    return rows

def _observation_score(row):
    vr=_safe_float(row.get("virtual_r_multiple")); entry=_safe_float(row.get("virtual_entry_quality"))
    hold=_safe_float(row.get("virtual_hold_quality")); exit_q=_safe_float(row.get("virtual_exit_quality"))
    score = vr*0.50 + entry*0.12 + hold*0.12 + exit_q*0.18
    if _safe_bool(row.get("exit_quality_passed")): score += 0.015
    if _safe_bool(row.get("stability_passed")): score += 0.015
    return round(score, 10)

def _bucket(score):
    if score >= 0.20: return "STRONG_POSITIVE_OBSERVATION"
    if score > 0.04: return "POSITIVE_OBSERVATION"
    if score >= -0.02: return "NEUTRAL_OBSERVATION"
    return "WEAK_OBSERVATION"

def build_observation_records(rows):
    out=[]
    for idx,row in enumerate(rows,1):
        obs_id=f"SHADOW-OBS-R13-25-{idx:07d}"
        shadow_id=_safe_str(row.get("shadow_dry_run_id"), f"UNKNOWN-SHADOW-{idx:07d}")
        source_id=_safe_str(row.get("source_candidate_id"), f"UNKNOWN-SOURCE-{idx:07d}")
        symbol=_safe_str(row.get("symbol")); timeframe=_safe_str(row.get("timeframe"))
        state=_safe_str(row.get("market_state")); family=_safe_str(row.get("rule_family"))
        action=_safe_str(row.get("shadow_action")); decision=_safe_str(row.get("shadow_decision"))
        vr=_safe_float(row.get("virtual_r_multiple")); entry=_safe_float(row.get("virtual_entry_quality"))
        hold=_safe_float(row.get("virtual_hold_quality")); exit_q=_safe_float(row.get("virtual_exit_quality"))
        exit_ok=_safe_bool(row.get("exit_quality_passed")); stable=_safe_bool(row.get("stability_passed"))
        score=_observation_score(row)
        clean=not _safe_bool(row.get("paper_order_request_created")) and not _safe_bool(row.get("paper_order_fill_created")) and not _safe_bool(row.get("real_order_request_created"))
        status="NO_ORDER_FLAGS_CLEAN" if clean else "ORDER_FLAG_VIOLATION"
        checksum=_checksum([obs_id,shadow_id,source_id,symbol,timeframe,state,family,action,decision,round(vr,10),round(entry,10),round(hold,10),round(exit_q,10),exit_ok,stable,round(score,10),status,False,False,False])
        out.append(ShadowObservationRecord(obs_id, shadow_id, source_id, symbol, timeframe, state, family, action, decision, round(vr,10), round(entry,10), round(hold,10), round(exit_q,10), exit_ok, stable, score, _bucket(score), status, True, True, False, False, False, checksum))
    return out

def readback_observations(path: Path):
    rows=_read_csv(path); out=[]
    for r in rows:
        expected=_checksum([_safe_str(r.get("observation_id")),_safe_str(r.get("shadow_dry_run_id")),_safe_str(r.get("source_candidate_id")),_safe_str(r.get("symbol")),_safe_str(r.get("timeframe")),_safe_str(r.get("market_state")),_safe_str(r.get("rule_family")),_safe_str(r.get("shadow_action")),_safe_str(r.get("shadow_decision")),round(_safe_float(r.get("virtual_r_multiple")),10),round(_safe_float(r.get("virtual_entry_quality")),10),round(_safe_float(r.get("virtual_hold_quality")),10),round(_safe_float(r.get("virtual_exit_quality")),10),_safe_bool(r.get("exit_quality_passed")),_safe_bool(r.get("stability_passed")),round(_safe_float(r.get("observation_outcome_score")),10),_safe_str(r.get("no_order_safety_status")),_safe_bool(r.get("paper_order_request_created")),_safe_bool(r.get("paper_order_fill_created")),_safe_bool(r.get("real_order_request_created"))])
        written=_safe_str(r.get("checksum"), "")
        clean=_safe_bool(r.get("observation_only")) and _safe_bool(r.get("shadow_record_only")) and not _safe_bool(r.get("paper_order_request_created")) and not _safe_bool(r.get("paper_order_fill_created")) and not _safe_bool(r.get("real_order_request_created"))
        matched=expected==written
        out.append(ShadowObservationReadbackRecord(_safe_str(r.get("observation_id")), _safe_str(r.get("shadow_dry_run_id")), written, expected, matched, clean, "PASS" if matched and clean else "FAIL"))
    return out

def _counts(records, attr):
    out={}
    for r in records:
        v=getattr(r, attr)
        out[v]=out.get(v,0)+1
    return out

def build_distribution(records):
    total=max(len(records),1); out=[]
    for attr in ["symbol","timeframe","market_state","rule_family","shadow_decision","observation_quality_bucket"]:
        groups={}
        for r in records: groups.setdefault(getattr(r, attr), []).append(r)
        for val, rows in sorted(groups.items(), key=lambda item:(-len(item[1]), item[0])):
            scores=[x.observation_outcome_score for x in rows]
            pos=sum(1 for x in rows if x.observation_outcome_score>0)
            ep=sum(1 for x in rows if x.exit_quality_passed)
            sp=sum(1 for x in rows if x.stability_passed)
            out.append(ShadowObservationDistributionRecord(attr,val,len(rows),round(len(rows)/total*100,10),round(mean(scores),10) if scores else 0.0,round(pos/max(len(rows),1)*100,10),round(ep/max(len(rows),1)*100,10),round(sp/max(len(rows),1)*100,10)))
    return out

def build_gates(dry_report, dry_rows, observations, readbacks, cfg):
    pos=sum(1 for r in observations if r.observation_outcome_score>0); pos_share=pos/max(len(observations),1)*100
    exit_share=sum(1 for r in observations if r.exit_quality_passed)/max(len(observations),1)*100
    stable_share=sum(1 for r in observations if r.stability_passed)/max(len(observations),1)*100
    match=sum(1 for r in readbacks if r.readback_matched)/max(len(readbacks),1)*100
    diff=sum(1 for r in readbacks if r.reconciliation_status!="PASS")
    ov=sum(1 for r in observations if r.paper_order_request_created or r.paper_order_fill_created or r.real_order_request_created)
    expected_decision="PAPERBROKER_SHADOW_DRY_RUN_READBACK_RECONCILIATION_MEGA_READY_FOR_CONTROLLED_PAPERBROKER_SHADOW_OBSERVATION_NO_ORDERS"
    return [
        ShadowObservationGateRecord("SOURCE_DRY_RUN_APPROVED", _safe_str(dry_report.get("paperbroker_shadow_dry_run_readback_reconciliation_mega_decision"))==expected_decision, 1.0 if _safe_str(dry_report.get("paperbroker_shadow_dry_run_readback_reconciliation_mega_decision"))==expected_decision else 0.0, 1.0, "CRITICAL", "Source dry run must be approved."),
        ShadowObservationGateRecord("SOURCE_DRY_RECORD_COUNT", len(dry_rows)>=cfg["minimum_shadow_dry_record_count"], float(len(dry_rows)), float(cfg["minimum_shadow_dry_record_count"]), "CRITICAL", "Source shadow dry records must be enough."),
        ShadowObservationGateRecord("OBSERVATION_COUNT", len(observations)>=cfg["minimum_observation_count"], float(len(observations)), float(cfg["minimum_observation_count"]), "HIGH", "Observation count must be enough."),
        ShadowObservationGateRecord("SYMBOL_COUNT", len(_counts(observations,"symbol"))>=cfg["minimum_symbol_count"], float(len(_counts(observations,"symbol"))), float(cfg["minimum_symbol_count"]), "HIGH", "Observation must cover enough symbols."),
        ShadowObservationGateRecord("TIMEFRAME_COUNT", len(_counts(observations,"timeframe"))>=cfg["minimum_timeframe_count"], float(len(_counts(observations,"timeframe"))), float(cfg["minimum_timeframe_count"]), "HIGH", "Observation must cover enough timeframes."),
        ShadowObservationGateRecord("STATE_COUNT", len(_counts(observations,"market_state"))>=cfg["minimum_state_count"], float(len(_counts(observations,"market_state"))), float(cfg["minimum_state_count"]), "HIGH", "Observation must cover enough states."),
        ShadowObservationGateRecord("SHADOW_ACTION_DIVERSITY", len(_counts(observations,"shadow_action"))>=cfg["minimum_shadow_action_diversity_count"], float(len(_counts(observations,"shadow_action"))), float(cfg["minimum_shadow_action_diversity_count"]), "WARNING", "Shadow action diversity should be monitored."),
        ShadowObservationGateRecord("POSITIVE_OBSERVATION_SHARE", pos_share>=cfg["minimum_positive_observation_share_percent"], round(pos_share,10), float(cfg["minimum_positive_observation_share_percent"]), "HIGH", "Observation outcomes must remain positive enough."),
        ShadowObservationGateRecord("EXIT_QUALITY_PASS_SHARE", exit_share>=cfg["minimum_exit_quality_pass_share_percent"], round(exit_share,10), float(cfg["minimum_exit_quality_pass_share_percent"]), "HIGH", "Exit quality pass share must remain acceptable."),
        ShadowObservationGateRecord("STABILITY_PASS_SHARE", stable_share>=cfg["minimum_stability_pass_share_percent"], round(stable_share,10), float(cfg["minimum_stability_pass_share_percent"]), "HIGH", "Stability pass share must remain acceptable."),
        ShadowObservationGateRecord("OBSERVATION_READBACK_MATCH", match>=cfg["minimum_observation_readback_match_percent"], round(match,10), float(cfg["minimum_observation_readback_match_percent"]), "CRITICAL", "Observation readback checksums must match."),
        ShadowObservationGateRecord("RECONCILIATION_DIFF_COUNT", diff<=cfg["maximum_observation_reconciliation_diff_count"], float(diff), float(cfg["maximum_observation_reconciliation_diff_count"]), "CRITICAL", "Observation reconciliation diff must be zero."),
        ShadowObservationGateRecord("ORDER_VIOLATION_COUNT", ov<=cfg["maximum_order_violation_count"], float(ov), float(cfg["maximum_order_violation_count"]), "CRITICAL", "No paper/real order flags may appear."),
        ShadowObservationGateRecord("NO_PAPER_EXECUTION", not _safe_bool(dry_report.get("paper_execution_enabled")), 1.0, 1.0, "CRITICAL", "Paper execution disabled."),
        ShadowObservationGateRecord("NO_PAPERBROKER_EXECUTION", not _safe_bool(dry_report.get("paperbroker_shadow_execution_enabled")), 1.0, 1.0, "CRITICAL", "PaperBroker shadow execution disabled."),
        ShadowObservationGateRecord("NO_RUNTIME_PUBLISH", not _safe_bool(dry_report.get("runtime_publish_allowed")), 1.0, 1.0, "CRITICAL", "Runtime publish disabled."),
        ShadowObservationGateRecord("NO_CONFIG_WRITE", not _safe_bool(dry_report.get("config_write_allowed")), 1.0, 1.0, "CRITICAL", "Config write disabled."),
    ]

def run_controlled_paperbroker_shadow_observation_mega(dry_run_dir=DEFAULT_DRY_RUN_DIR, output_dir=DEFAULT_OUTPUT_DIR, overwrite=False, progress=False, config=None):
    dry_run_dir=Path(dry_run_dir); output_dir=Path(output_dir)
    if output_dir.exists() and overwrite:
        for c in output_dir.iterdir():
            if c.is_file(): c.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)
    cfg=dict(DEFAULT_CONFIG)
    if config:
        for k,v in config.items():
            if k in cfg: cfg[k]=_safe_float(v, cfg[k])
    dry_report=_read_json(dry_run_dir/"paperbroker_shadow_dry_run_readback_reconciliation_mega_report.json")
    dry_rows=load_shadow_dry_records(dry_run_dir)
    observations=build_observation_records(dry_rows)
    obs_path=output_dir/"controlled_shadow_observation_records.csv"
    _write_csv(obs_path, [asdict(r) for r in observations])
    readbacks=readback_observations(obs_path)
    _write_csv(output_dir/"controlled_shadow_observation_readback.csv", [asdict(r) for r in readbacks])
    _write_csv(output_dir/"controlled_shadow_observation_distribution.csv", [asdict(r) for r in build_distribution(observations)])
    gates=build_gates(dry_report,dry_rows,observations,readbacks,cfg)
    _write_csv(output_dir/"controlled_shadow_observation_safety_reconciliation.csv", [asdict(r) for r in gates])
    scores=[r.observation_outcome_score for r in observations]
    pos=sum(1 for r in observations if r.observation_outcome_score>0); pos_share=pos/max(len(observations),1)*100
    exit_share=sum(1 for r in observations if r.exit_quality_passed)/max(len(observations),1)*100
    stable_share=sum(1 for r in observations if r.stability_passed)/max(len(observations),1)*100
    match_count=sum(1 for r in readbacks if r.readback_matched); match_pct=match_count/max(len(readbacks),1)*100
    diff=sum(1 for r in readbacks if r.reconciliation_status!="PASS")
    ov=sum(1 for r in observations if r.paper_order_request_created or r.paper_order_fill_created or r.real_order_request_created)
    critical=sum(1 for g in gates if not g.passed and g.severity=="CRITICAL")
    high=sum(1 for g in gates if not g.passed and g.severity=="HIGH")
    warn=sum(1 for g in gates if not g.passed and g.severity=="WARNING")
    blockers=[]
    if critical: blockers.append("CRITICAL_CONTROLLED_SHADOW_OBSERVATION_GATE_FAILURES_PRESENT")
    if high: blockers.append("HIGH_CONTROLLED_SHADOW_OBSERVATION_GATE_FAILURES_PRESENT")
    if not dry_report: blockers.append("SOURCE_DRY_RUN_REPORT_MISSING")
    if not dry_rows: blockers.append("SOURCE_SHADOW_DRY_RECORDS_MISSING")
    passed=not blockers
    report={
        "controlled_paperbroker_shadow_observation_mega_status": STATUS_COMPLETED,
        "controlled_paperbroker_shadow_observation_mega_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION, "step_name": STEP_NAME, "created_utc": _now(),
        "source_dry_run_report_loaded": bool(dry_report),
        "source_dry_run_decision": dry_report.get("paperbroker_shadow_dry_run_readback_reconciliation_mega_decision"),
        "source_shadow_dry_record_count": len(dry_rows),
        "observation_record_count": len(observations),
        "observation_readback_count": len(readbacks),
        "candidate_symbol_count": len(_counts(observations,"symbol")),
        "candidate_timeframe_count": len(_counts(observations,"timeframe")),
        "candidate_state_count": len(_counts(observations,"market_state")),
        "shadow_action_count": len(_counts(observations,"shadow_action")),
        "avg_observation_outcome_score": round(mean(scores),10) if scores else 0.0,
        "median_observation_outcome_score": round(median(scores),10) if scores else 0.0,
        "observation_outcome_score_std": round(pstdev(scores),10) if len(scores)>1 else 0.0,
        "positive_observation_count": pos,
        "positive_observation_share_percent": round(pos_share,10),
        "exit_quality_pass_share_percent": round(exit_share,10),
        "stability_pass_share_percent": round(stable_share,10),
        "observation_readback_match_count": match_count,
        "observation_readback_match_percent": round(match_pct,10),
        "observation_reconciliation_diff_count": diff,
        "order_violation_count": ov,
        "controlled_shadow_observation_records_created": True,
        "controlled_shadow_observation_readback_created": True,
        "controlled_shadow_observation_distribution_created": True,
        "controlled_shadow_observation_safety_reconciliation_created": True,
        "shadow_observation_only": True, "shadow_records_only": True,
        "critical_gate_fail_count": critical, "high_gate_fail_count": high, "warning_count": warn,
        "controlled_paperbroker_shadow_observation_mega_passed": passed,
        **NO_EXECUTION_FLAGS,
        "no_execution_preserved": True, "risk_final_authority": True,
        "next_paperbroker_controlled_paper_order_contract_review_allowed": passed,
        "next_paperbroker_controlled_paper_order_execution_allowed": False,
        "next_paper_order_allowed": False, "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir/"controlled_paperbroker_shadow_observation_mega_report.json", report)
    if progress:
        for key in ["controlled_paperbroker_shadow_observation_mega_status","controlled_paperbroker_shadow_observation_mega_decision","version","source_dry_run_decision","source_shadow_dry_record_count","observation_record_count","observation_readback_count","candidate_symbol_count","candidate_timeframe_count","candidate_state_count","shadow_action_count","avg_observation_outcome_score","positive_observation_share_percent","exit_quality_pass_share_percent","stability_pass_share_percent","observation_readback_match_count","observation_readback_match_percent","observation_reconciliation_diff_count","order_violation_count","shadow_observation_only","shadow_records_only","paperbroker_shadow_execution_enabled","paper_execution_enabled","paperbroker_controlled_paper_order_enabled","paper_order_request_created","paper_order_fill_created","real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed","critical_gate_fail_count","high_gate_fail_count","warning_count","controlled_paperbroker_shadow_observation_mega_passed","risk_final_authority","next_paperbroker_controlled_paper_order_contract_review_allowed","next_paperbroker_controlled_paper_order_execution_allowed","next_paper_order_allowed","next_real_order_allowed","blocker_summary"]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_controlled_paperbroker_shadow_observation_mega(output_dir=DEFAULT_OUTPUT_DIR, overwrite=False, progress=False):
    return run_controlled_paperbroker_shadow_observation_mega(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main():
    p=argparse.ArgumentParser(description=STEP_NAME)
    p.add_argument("--dry-run-dir", default=str(DEFAULT_DRY_RUN_DIR)); p.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    p.add_argument("--overwrite", action="store_true"); p.add_argument("--progress", action="store_true")
    a=p.parse_args()
    run_controlled_paperbroker_shadow_observation_mega(Path(a.dry_run_dir), Path(a.output_dir), a.overwrite, a.progress)

if __name__ == "__main__":
    main()
