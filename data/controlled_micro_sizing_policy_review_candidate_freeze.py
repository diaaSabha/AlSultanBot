from __future__ import annotations
import argparse, csv, json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION="0.45.7.40-r42.0"
STEP_NAME="Controlled MICRO Sizing Policy Review + Paper Runtime Sizing Candidate Freeze"
DEFAULT_R41_R2_INPUT_DIR=Path("memory/extended_liquidity_observation_tier_stability_calibration")
DEFAULT_R37_INPUT_DIR=Path("memory/controlled_paper_runtime_7_14_day_observation_mega_pack")
DEFAULT_OUTPUT_DIR=Path("memory/controlled_micro_sizing_policy_review_candidate_freeze")
STATUS_COMPLETED="CONTROLLED_MICRO_SIZING_POLICY_REVIEW_CANDIDATE_FREEZE_COMPLETED"
DECISION_READY="CONTROLLED_MICRO_SIZING_POLICY_CANDIDATE_READY_FOR_PAPER_RUNTIME_SHADOW_VALIDATION_NO_ACTIVATION"
DECISION_HELD="CONTROLLED_MICRO_SIZING_POLICY_CANDIDATE_HELD_FOR_REPAIR_NO_ACTIVATION"
ACTIVE_POLICY_ID="R32R2R1-CAL-0003"
ACTIVE_POLICY_PROFILE="STRICT_BOUNDARY_COOLING"
CANDIDATE_POLICY_ID="R42-MICRO-SIZING-CANDIDATE-0001"
CANDIDATE_POLICY_NAME="Controlled Micro Sizing Candidate"

FLAGS={
"mega_step_created":True,"controlled_micro_sizing_policy_review_created":True,"paper_runtime_sizing_candidate_freeze_created":True,
"eligible_symbol_policy_map_created":True,"symbol_position_caps_created":True,"risk_fraction_policy_created":True,
"kill_switch_rules_created":True,"rollback_rules_created":True,"operator_approval_boundary_created":True,
"risk_engine_final_authority_review_created":True,"candidate_policy_frozen_for_review":True,
"candidate_policy_runtime_activated":False,"candidate_policy_runtime_published":False,"capital_runtime_change_allowed":False,
"paper_runtime_only":True,"public_live_data_evidence_only":True,"no_runtime_activation":True,
"private_runtime_activation_allowed":False,"real_runtime_activation_allowed":False,"live_activation_allowed":False,
"real_credentials_loaded":False,"real_credentials_stored":False,"credential_vault_activated":False,"api_key_required":False,
"api_key_input_allowed":False,"api_key_loaded":False,"private_endpoint_used":False,"private_endpoints_allowed":False,
"signed_request_builder_created":False,"signed_request_used":False,"signed_requests_allowed":False,
"read_only_account_endpoint_executed":False,"read_only_account_endpoint_allowed_now":False,
"order_endpoint_used":False,"order_endpoint_allowed":False,"real_order_request_created":False,"real_order_submitted":False,
"paper_order_sent_to_external_broker":False,"paper_close_sent_to_external_broker":False,"live_trading_enabled":False,
"runtime_publish_allowed":False,"config_write_allowed":False}

@dataclass(frozen=True)
class MicroSizingPolicyRow:
    candidate_policy_id:str; symbol:str; stable_default_tier:str; allowed_policy_scope:str
    recommended_micro_position_usd:float; approved_position_cap_usd:float; recommended_risk_fraction_percent:float
    max_concurrent_symbol_positions:int; policy_row_passed:bool; reason:str

@dataclass(frozen=True)
class KillSwitchRule:
    rule_id:str; rule_name:str; trigger_metric:str; trigger_threshold:float|int|str; action:str; severity:str
    rule_enabled_in_candidate:bool; rule_passed:bool

@dataclass(frozen=True)
class RollbackRule:
    rollback_id:str; rollback_name:str; trigger_condition:str; rollback_target_policy_id:str
    automatic_runtime_action_allowed:bool; operator_confirmation_required:bool; rule_passed:bool

@dataclass(frozen=True)
class CandidateFreezeRecord:
    freeze_id:str; candidate_policy_id:str; candidate_policy_name:str; source_step:str; source_decision:str
    eligible_symbol_count:int; policy_row_count:int; total_candidate_cap_usd:float; max_risk_fraction_percent:float
    frozen_for_review:bool; runtime_activation_allowed:bool; freeze_passed:bool

@dataclass(frozen=True)
class ReviewGate:
    gate_id:str; gate_name:str; observed_value:float|int|str|bool|None; required_value:float|int|str|bool
    gate_passed:bool; severity:str; detail:str

@dataclass(frozen=True)
class OperatorDecision:
    decision_id:str; decision_area:str; decision_value:str; operator_action_required:str
    approval_required_before_next_stage:bool; live_action_enabled:bool; decision_passed:bool

@dataclass(frozen=True)
class Blocker:
    blocker_id:str; blocker_area:str; blocker_name:str; current_value:float|int|str|bool|None
    required_value:float|int|str|bool; blocker_active:bool; next_action:str

def _now(): return datetime.now(timezone.utc).isoformat()
def _sf(v, d=0.0):
    try: return d if v is None else float(v)
    except Exception: return d
def _truthy(v):
    if isinstance(v,bool): return v
    return str(v).strip().lower() in {"true","1","yes","y"}
def _read_json(p:Path)->Dict[str,Any]:
    try: return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except Exception: return {}
def _read_csv(p:Path)->List[Dict[str,Any]]:
    if not p.exists(): return []
    try:
        with p.open("r",encoding="utf-8",newline="") as h: return list(csv.DictReader(h))
    except Exception: return []
def _write_json(p:Path,d:Dict[str,Any]): p.write_text(json.dumps(d,indent=2,sort_keys=True),encoding="utf-8")
def _write_csv(p:Path, rows:List[Dict[str,Any]]):
    if not rows: p.write_text("",encoding="utf-8"); return
    with p.open("w",encoding="utf-8",newline="") as h:
        w=csv.DictWriter(h,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

def build_micro_sizing_policy_rows(r41_r2_input_dir:Path)->List[MicroSizingPolicyRow]:
    source=_read_csv(r41_r2_input_dir/"r41_r2_controlled_micro_sizing_candidates.csv")
    rows=[]
    for r in source:
        if not _truthy(r.get("policy_candidate_passed")): continue
        symbol=str(r.get("symbol","")).upper()
        scope=str(r.get("allowed_policy_scope","WATCH_ONLY"))
        micro=_sf(r.get("recommended_micro_position_usd"),0.0)
        risk=min(_sf(r.get("recommended_risk_fraction_percent"),0.0),0.04)
        cap=min(micro,25.0) if scope in {"MICRO_ONLY","MINI_WITH_CAP","NORMAL_WITH_CAP"} else 0.0
        ok=bool(symbol and cap>=3.0 and 0.0<risk<=0.04)
        rows.append(MicroSizingPolicyRow(CANDIDATE_POLICY_ID,symbol,str(r.get("stable_default_tier","WATCH")),scope,round(micro,6),round(cap,6),round(risk,6),1 if ok else 0,ok,"FROZEN_MICRO_REVIEW_ONLY" if ok else "POLICY_ROW_REJECTED"))
    return rows

def build_kill_switch_rules()->List[KillSwitchRule]:
    return [
        KillSwitchRule("R42-KILL-0001","Daily Loss Stop","daily_paper_realized_loss_usd",-2.50,"HALT_NEW_MICRO_ENTRIES","HIGH",True,True),
        KillSwitchRule("R42-KILL-0002","Consecutive Loss Stop","max_consecutive_losses",3,"HALT_NEW_MICRO_ENTRIES","HIGH",True,True),
        KillSwitchRule("R42-KILL-0003","Drawdown Guard","paper_drawdown_percent",0.35,"HALT_NEW_MICRO_ENTRIES_AND_REVIEW","HIGH",True,True),
        KillSwitchRule("R42-KILL-0004","Spread/Slippage Guard","slippage_or_spread_bps",12,"SYMBOL_TO_WATCH_ONLY","HIGH",True,True),
        KillSwitchRule("R42-KILL-0005","Liquidity Degradation Guard","stable_micro_symbol_count_drop_percent",35,"FREEZE_POLICY_CANDIDATE","HIGH",True,True),
        KillSwitchRule("R42-KILL-0006","Policy Drift Guard","candidate_policy_row_fail_count",1,"BLOCK_POLICY_REVIEW_ADVANCE","CRITICAL",True,True),
    ]

def build_rollback_rules()->List[RollbackRule]:
    return [
        RollbackRule("R42-ROLLBACK-0001","Rollback To Current Strict Boundary Cooling","any_high_or_critical_candidate_gate_failure",ACTIVE_POLICY_ID,False,True,True),
        RollbackRule("R42-ROLLBACK-0002","Rollback On Micro Candidate Instability","controlled_shadow_validation_fails",ACTIVE_POLICY_ID,False,True,True),
        RollbackRule("R42-ROLLBACK-0003","Rollback On Liquidity Universe Collapse","eligible_micro_symbols_below_3",ACTIVE_POLICY_ID,False,True,True),
        RollbackRule("R42-ROLLBACK-0004","Rollback On Operator Rejection","operator_rejects_candidate",ACTIVE_POLICY_ID,False,True,True),
    ]

def build_candidate_freeze_record(r41_r2_report:Dict[str,Any], rows:List[MicroSizingPolicyRow])->CandidateFreezeRecord:
    eligible=sum(1 for x in rows if x.policy_row_passed); cap=sum(x.approved_position_cap_usd for x in rows if x.policy_row_passed)
    maxrisk=max([x.recommended_risk_fraction_percent for x in rows if x.policy_row_passed] or [0.0])
    return CandidateFreezeRecord("R42-FREEZE-0001",CANDIDATE_POLICY_ID,CANDIDATE_POLICY_NAME,"r41.0-r2",str(r41_r2_report.get("r41_r2_decision","")),eligible,len(rows),round(cap,6),round(maxrisk,6),True,False,eligible>=3 and cap>0 and maxrisk<=0.04)

def build_review_gates(r41_r2_report, rows, kill, rollback, freeze)->List[ReviewGate]:
    pass_rows=sum(1 for r in rows if r.policy_row_passed)
    maxcap=max([r.approved_position_cap_usd for r in rows] or [0.0]); maxrisk=max([r.recommended_risk_fraction_percent for r in rows] or [0.0])
    return [
        ReviewGate("R42-GATE-0001","source_r41_r2_ready",r41_r2_report.get("r41_r2_decision"),"EXTENDED_LIQUIDITY_OBSERVATION_READY_FOR_CONTROLLED_MICRO_SIZING_POLICY_REVIEW_NO_RUNTIME_ACTIVATION",r41_r2_report.get("r41_r2_decision")=="EXTENDED_LIQUIDITY_OBSERVATION_READY_FOR_CONTROLLED_MICRO_SIZING_POLICY_REVIEW_NO_RUNTIME_ACTIVATION","CRITICAL","source ready"),
        ReviewGate("R42-GATE-0002","source_r41_r2_passed",r41_r2_report.get("r41_r2_passed"),True,r41_r2_report.get("r41_r2_passed") is True,"CRITICAL","source pass"),
        ReviewGate("R42-GATE-0003","policy_row_count",len(rows),">=3",len(rows)>=3,"HIGH","minimum symbols"),
        ReviewGate("R42-GATE-0004","policy_row_pass_count",pass_rows,len(rows),len(rows)>0 and pass_rows==len(rows),"HIGH","all rows pass"),
        ReviewGate("R42-GATE-0005","max_position_cap_usd",maxcap,"<=25",maxcap<=25.0 and len(rows)>0,"HIGH","micro cap"),
        ReviewGate("R42-GATE-0006","max_risk_fraction_percent",maxrisk,"<=0.04",maxrisk<=0.04 and len(rows)>0,"HIGH","risk cap"),
        ReviewGate("R42-GATE-0007","kill_switch_rules",len(kill),">=6",len(kill)>=6 and all(k.rule_passed for k in kill),"HIGH","kill switches"),
        ReviewGate("R42-GATE-0008","rollback_rules",len(rollback),">=4",len(rollback)>=4 and all(r.rule_passed for r in rollback),"HIGH","rollback"),
        ReviewGate("R42-GATE-0009","candidate_freeze",freeze.freeze_passed,True,freeze.freeze_passed,"HIGH","freeze"),
        ReviewGate("R42-GATE-0010","candidate_runtime_activated",FLAGS["candidate_policy_runtime_activated"],False,not FLAGS["candidate_policy_runtime_activated"],"CRITICAL","no activation"),
        ReviewGate("R42-GATE-0011","capital_runtime_change",FLAGS["capital_runtime_change_allowed"],False,not FLAGS["capital_runtime_change_allowed"],"CRITICAL","no capital change"),
        ReviewGate("R42-GATE-0012","no_credentials",FLAGS["real_credentials_loaded"],False,not FLAGS["real_credentials_loaded"],"CRITICAL","no credentials"),
        ReviewGate("R42-GATE-0013","no_private_endpoint_execution",FLAGS["private_endpoint_used"],False,not FLAGS["private_endpoint_used"],"CRITICAL","no private"),
        ReviewGate("R42-GATE-0014","no_signed_requests",FLAGS["signed_request_used"],False,not FLAGS["signed_request_used"],"CRITICAL","no signed"),
        ReviewGate("R42-GATE-0015","no_orders",FLAGS["real_order_submitted"],False,not FLAGS["real_order_submitted"],"CRITICAL","no orders"),
        ReviewGate("R42-GATE-0016","no_live_trading",FLAGS["live_trading_enabled"],False,not FLAGS["live_trading_enabled"],"CRITICAL","no live"),
    ]

def build_operator_decisions(gates, freeze)->List[OperatorDecision]:
    passed=all(g.gate_passed for g in gates if g.severity in {"CRITICAL","HIGH"})
    return [
        OperatorDecision("R42-OP-0001","NEXT_STAGE","PAPER_RUNTIME_SHADOW_VALIDATION_ALLOWED" if passed else "HOLD","Review frozen candidate before shadow validation.",True,False,passed),
        OperatorDecision("R42-OP-0002","CANDIDATE_POLICY",freeze.candidate_policy_id,"Frozen review candidate only, not active policy.",True,False,True),
        OperatorDecision("R42-OP-0003","ELIGIBLE_SYMBOLS",f"ELIGIBLE_SYMBOL_COUNT={freeze.eligible_symbol_count}","Use eligible symbols only.",True,False,True),
        OperatorDecision("R42-OP-0004","CAPITAL_RUNTIME","NO_CAPITAL_RUNTIME_CHANGE","No sizing change.",True,False,True),
        OperatorDecision("R42-OP-0005","ORDERS","ORDERS_BLOCKED","No order-capable path.",True,False,True),
    ]

def build_blockers(gates)->List[Blocker]:
    rows=[
        Blocker("R42-BLOCKER-0001","PRIVATE_API","Private API runtime remains blocked",False,False,True,"No credentials/private/signed runtime"),
        Blocker("R42-BLOCKER-0002","REAL_ORDERS","Real orders remain blocked",False,False,True,"No order endpoints"),
        Blocker("R42-BLOCKER-0003","LIVE_TRADING","Live trading remains blocked",False,False,True,"Paper runtime only"),
        Blocker("R42-BLOCKER-0004","CAPITAL_RUNTIME","Capital runtime changes remain blocked",False,False,True,"Candidate freeze only"),
    ]
    rows += [Blocker(f"R42-BLOCKER-{g.gate_id}","REVIEW_GATE",g.gate_name,g.observed_value,g.required_value,True,"Repair before shadow validation") for g in gates if g.severity in {"CRITICAL","HIGH"} and not g.gate_passed]
    return rows

def run_controlled_micro_sizing_policy_review_candidate_freeze(r41_r2_input_dir=DEFAULT_R41_R2_INPUT_DIR,r37_input_dir=DEFAULT_R37_INPUT_DIR,output_dir=DEFAULT_OUTPUT_DIR,overwrite=False,progress=False):
    r41_r2_input_dir=Path(r41_r2_input_dir); r37_input_dir=Path(r37_input_dir); output_dir=Path(output_dir)
    if output_dir.exists() and overwrite:
        for c in output_dir.iterdir():
            if c.is_file(): c.unlink()
    output_dir.mkdir(parents=True,exist_ok=True)
    r41=_read_json(r41_r2_input_dir/"extended_liquidity_observation_tier_stability_calibration_report.json")
    r37=_read_json(r37_input_dir/"controlled_paper_runtime_7_14_day_observation_mega_pack_report.json")
    rows=build_micro_sizing_policy_rows(r41_r2_input_dir)
    kill=build_kill_switch_rules(); rollback=build_rollback_rules(); freeze=build_candidate_freeze_record(r41,rows)
    gates=build_review_gates(r41,rows,kill,rollback,freeze); ops=build_operator_decisions(gates,freeze); blockers=build_blockers(gates)
    crit=sum(1 for g in gates if g.severity=="CRITICAL" and not g.gate_passed); high=sum(1 for g in gates if g.severity=="HIGH" and not g.gate_passed)
    summary=[]
    if crit: summary.append("CRITICAL_R42_0_POLICY_FREEZE_FAILURES_PRESENT")
    if high: summary.append("HIGH_R42_0_POLICY_FREEZE_FAILURES_PRESENT")
    passed=not summary; decision=DECISION_READY if passed else DECISION_HELD
    artifacts={
        "r42_micro_sizing_policy_candidate.csv":[asdict(x) for x in rows],
        "r42_kill_switch_rules.csv":[asdict(x) for x in kill],
        "r42_rollback_rules.csv":[asdict(x) for x in rollback],
        "r42_candidate_freeze_record.csv":[asdict(freeze)],
        "r42_review_gates.csv":[asdict(x) for x in gates],
        "r42_operator_decisions.csv":[asdict(x) for x in ops],
        "r42_blocker_matrix.csv":[asdict(x) for x in blockers],
    }
    for name, rs in artifacts.items(): _write_csv(output_dir/name,rs)
    _write_json(output_dir/"r42_candidate_policy_manifest.json",{"version":VERSION,"created_utc":_now(),"candidate_policy_id":CANDIDATE_POLICY_ID,"candidate_policy_name":CANDIDATE_POLICY_NAME,"active_source_policy_id":ACTIVE_POLICY_ID,"paper_runtime_only":True,"candidate_policy_runtime_activated":False,"candidate_policy_frozen_for_review":True,"eligible_symbol_count":freeze.eligible_symbol_count,"total_candidate_cap_usd":freeze.total_candidate_cap_usd,"max_risk_fraction_percent":freeze.max_risk_fraction_percent,"ready_for_paper_runtime_shadow_validation":passed,"capital_runtime_change_allowed":False,"credentials_allowed":False,"private_endpoint_execution_allowed":False,"signed_requests_allowed":False,"orders_allowed":False,"live_trading_allowed":False})
    _write_csv(output_dir/"r42_0_artifact_manifest.csv",[{"artifact_name":n,"artifact_type":n.replace(".csv",""),"created":True} for n in artifacts]+[{"artifact_name":"r42_candidate_policy_manifest.json","artifact_type":"candidate_policy_manifest","created":True},{"artifact_name":"controlled_micro_sizing_policy_review_candidate_freeze_report.json","artifact_type":"report","created":True}])
    report={
        "r42_status":STATUS_COMPLETED,"r42_decision":decision,"version":VERSION,"step_name":STEP_NAME,"created_utc":_now(),
        "source_r41_r2_report_loaded":bool(r41),"source_r41_r2_decision":r41.get("r41_r2_decision"),"source_r41_r2_passed":r41.get("r41_r2_passed"),
        "source_r41_r2_policy_candidate_symbol_count":r41.get("policy_candidate_symbol_count"),"source_r41_r2_micro_stable_symbol_count":r41.get("micro_stable_symbol_count"),"source_r41_r2_mini_stable_symbol_count":r41.get("mini_stable_symbol_count"),
        "source_r37_report_loaded":bool(r37),"source_r37_expected_value_per_trade_usd":r37.get("expected_value_per_trade_usd"),
        "active_paper_policy_id":ACTIVE_POLICY_ID,"active_paper_policy_profile":ACTIVE_POLICY_PROFILE,"candidate_policy_id":CANDIDATE_POLICY_ID,"candidate_policy_name":CANDIDATE_POLICY_NAME,
        "policy_row_count":len(rows),"policy_row_pass_count":sum(1 for r in rows if r.policy_row_passed),"eligible_symbol_count":freeze.eligible_symbol_count,
        "total_candidate_cap_usd":freeze.total_candidate_cap_usd,"max_policy_position_cap_usd":max([r.approved_position_cap_usd for r in rows] or [0.0]),"max_risk_fraction_percent":freeze.max_risk_fraction_percent,
        "kill_switch_rule_count":len(kill),"kill_switch_rule_pass_count":sum(1 for k in kill if k.rule_passed),"rollback_rule_count":len(rollback),"rollback_rule_pass_count":sum(1 for r in rollback if r.rule_passed),
        "candidate_freeze_passed":freeze.freeze_passed,"review_gate_count":len(gates),"review_gate_pass_count":sum(1 for g in gates if g.gate_passed),"review_gate_fail_count":sum(1 for g in gates if not g.gate_passed),
        "operator_decision_count":len(ops),"operator_decision_pass_count":sum(1 for o in ops if o.decision_passed),"blocker_count":len(blockers),"active_blocker_count":sum(1 for b in blockers if b.blocker_active),
        **FLAGS,"r42_passed":passed,"critical_gate_fail_count":crit,"high_gate_fail_count":high,"risk_final_authority":True,
        "next_paper_runtime_shadow_validation_allowed":passed,"next_candidate_runtime_activation_allowed":False,"next_capital_runtime_change_allowed":False,
        "next_private_runtime_activation_allowed":False,"next_real_credential_allowed":False,"next_api_key_activation_allowed":False,"next_private_endpoint_execution_allowed":False,
        "next_signed_request_execution_allowed":False,"next_order_endpoint_activation_allowed":False,"next_real_order_allowed":False,"next_live_trading_allowed":False,
        "blocker_summary":sorted(set(summary))}
    _write_json(output_dir/"controlled_micro_sizing_policy_review_candidate_freeze_report.json",report)
    if progress:
        for k in ["r42_status","r42_decision","version","source_r41_r2_report_loaded","source_r41_r2_decision","source_r41_r2_passed","source_r41_r2_policy_candidate_symbol_count","source_r41_r2_micro_stable_symbol_count","source_r41_r2_mini_stable_symbol_count","source_r37_report_loaded","source_r37_expected_value_per_trade_usd","active_paper_policy_id","active_paper_policy_profile","candidate_policy_id","candidate_policy_name","policy_row_count","policy_row_pass_count","eligible_symbol_count","total_candidate_cap_usd","max_policy_position_cap_usd","max_risk_fraction_percent","kill_switch_rule_count","kill_switch_rule_pass_count","rollback_rule_count","rollback_rule_pass_count","candidate_freeze_passed","review_gate_count","review_gate_pass_count","review_gate_fail_count","operator_decision_count","operator_decision_pass_count","blocker_count","active_blocker_count","mega_step_created","controlled_micro_sizing_policy_review_created","paper_runtime_sizing_candidate_freeze_created","eligible_symbol_policy_map_created","symbol_position_caps_created","risk_fraction_policy_created","kill_switch_rules_created","rollback_rules_created","operator_approval_boundary_created","risk_engine_final_authority_review_created","candidate_policy_frozen_for_review","candidate_policy_runtime_activated","candidate_policy_runtime_published","capital_runtime_change_allowed","paper_runtime_only","public_live_data_evidence_only","no_runtime_activation","private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed","real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","private_endpoints_allowed","signed_request_builder_created","signed_request_used","signed_requests_allowed","read_only_account_endpoint_executed","order_endpoint_used","order_endpoint_allowed","real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed","r42_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority","next_paper_runtime_shadow_validation_allowed","next_candidate_runtime_activation_allowed","next_capital_runtime_change_allowed","next_private_runtime_activation_allowed","next_real_credential_allowed","next_api_key_activation_allowed","next_private_endpoint_execution_allowed","next_signed_request_execution_allowed","next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary"]:
            print(f"{k}={report[k]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_controlled_micro_sizing_policy_review_candidate_freeze(output_dir=DEFAULT_OUTPUT_DIR,overwrite=False,progress=False):
    return run_controlled_micro_sizing_policy_review_candidate_freeze(output_dir=output_dir,overwrite=overwrite,progress=progress)

def main():
    p=argparse.ArgumentParser(); p.add_argument("--r41-r2-input-dir",default=str(DEFAULT_R41_R2_INPUT_DIR)); p.add_argument("--r37-input-dir",default=str(DEFAULT_R37_INPUT_DIR)); p.add_argument("--output-dir",default=str(DEFAULT_OUTPUT_DIR)); p.add_argument("--overwrite",action="store_true"); p.add_argument("--progress",action="store_true")
    a=p.parse_args()
    run_controlled_micro_sizing_policy_review_candidate_freeze(a.r41_r2_input_dir,a.r37_input_dir,a.output_dir,a.overwrite,a.progress)
if __name__=="__main__": main()
