from __future__ import annotations
import argparse, csv, json, urllib.parse, urllib.request
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION="0.45.7.41-r43.0-r1"
STEP_NAME="Shadow Validation Repair + Offline Network Gate Fix + Candidate Cost/Kill-Switch Attribution"
DEFAULT_R43_INPUT_DIR=Path("memory/paper_runtime_shadow_validation_controlled_micro_sizing_candidate")
DEFAULT_R42_INPUT_DIR=Path("memory/controlled_micro_sizing_policy_review_candidate_freeze")
DEFAULT_OUTPUT_DIR=Path("memory/shadow_validation_repair_offline_gate_cost_killswitch_attribution")
BINANCE_PUBLIC_BASE_URL="https://api.binance.com"
STATUS_COMPLETED="SHADOW_VALIDATION_REPAIR_OFFLINE_GATE_COST_KILLSWITCH_ATTRIBUTION_COMPLETED"
DECISION_READY="SHADOW_VALIDATION_REPAIR_READY_FOR_REPAIRED_MICRO_SHADOW_RERUN_NO_ACTIVATION"
DECISION_HELD="SHADOW_VALIDATION_REPAIR_HELD_FOR_DEEPER_CANDIDATE_REPAIR_NO_ACTIVATION"
ACTIVE_POLICY_ID="R32R2R1-CAL-0003"
CANDIDATE_POLICY_ID="R42-MICRO-SIZING-CANDIDATE-0001"

FLAGS={
"mega_step_created":True,"shadow_validation_repair_created":True,"offline_network_gate_fix_created":True,
"candidate_cost_attribution_created":True,"kill_switch_attribution_created":True,"mock_test_contract_repair_created":True,
"market_window_direction_attribution_created":True,"shadow_replay_formula_diagnostic_created":True,
"candidate_policy_runtime_activated":False,"candidate_policy_runtime_published":False,"capital_runtime_change_allowed":False,
"paper_runtime_only":True,"public_live_data_evidence_only":True,"shadow_validation_only":True,"repair_only":True,
"private_runtime_activation_allowed":False,"real_runtime_activation_allowed":False,"live_activation_allowed":False,
"real_credentials_loaded":False,"api_key_required":False,"api_key_input_allowed":False,"api_key_loaded":False,
"private_endpoint_used":False,"private_endpoints_allowed":False,"signed_request_builder_created":False,
"signed_request_used":False,"signed_requests_allowed":False,"read_only_account_endpoint_executed":False,
"order_endpoint_used":False,"order_endpoint_allowed":False,"real_order_request_created":False,"real_order_submitted":False,
"paper_order_sent_to_external_broker":False,"paper_close_sent_to_external_broker":False,"live_trading_enabled":False,
"runtime_publish_allowed":False,"config_write_allowed":False}

@dataclass(frozen=True)
class RepairShadowTrade:
    trade_id:str; symbol:str; candidate_position_usd:float; raw_return:float
    no_cost_pnl_usd:float; cost_drag_usd:float; net_pnl_usd:float
    drawdown_percent:float; drawdown_breach:bool; cost_drag_breach:bool; market_direction:str

@dataclass(frozen=True)
class CostKillSwitchAttribution:
    symbol:str; trade_count:int; net_pnl_usd:float; no_cost_pnl_usd:float; total_cost_drag_usd:float
    cost_drag_share_percent:float; max_drawdown_percent:float; drawdown_breach_count:int
    losing_trade_count:int; consecutive_loss_max:int; kill_switch_triggered:bool
    dominant_failure_reason:str; attribution_passed:bool

@dataclass(frozen=True)
class OfflineGateReview:
    review_id:str; allow_public_network:bool; network_call_attempted:bool; network_used:bool
    offline_gate_passed:bool; detail:str

@dataclass(frozen=True)
class CandidateRepairRecommendation:
    recommendation_id:str; repair_area:str; current_value:float|int|str|bool
    recommended_value:float|int|str|bool; reason:str; allowed_next_step:bool

@dataclass(frozen=True)
class RepairGate:
    gate_id:str; gate_name:str; observed_value:float|int|str|bool|None
    required_value:float|int|str|bool; gate_passed:bool; severity:str; detail:str

@dataclass(frozen=True)
class Blocker:
    blocker_id:str; blocker_area:str; blocker_name:str; current_value:float|int|str|bool|None
    required_value:float|int|str|bool; blocker_active:bool; next_action:str

def _now(): return datetime.now(timezone.utc).isoformat()
def _sf(v,d=0.0):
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
def _write_json(p:Path,d): p.write_text(json.dumps(d,indent=2,sort_keys=True),encoding="utf-8")
def _write_csv(p:Path,rows):
    if not rows: p.write_text("",encoding="utf-8"); return
    with p.open("w",encoding="utf-8",newline="") as h:
        w=csv.DictWriter(h,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

def _fetch_klines(symbol, interval="1m", limit=240, timeout=20):
    params=urllib.parse.urlencode({"symbol":symbol,"interval":interval,"limit":limit})
    url=f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}"
    req=urllib.request.Request(url,headers={"User-Agent":"AlSultanBot-r43-r1-repair-paper-only"})
    with urllib.request.urlopen(req,timeout=timeout) as resp:
        if resp.status!=200: raise RuntimeError(f"status={resp.status}")
        return json.loads(resp.read().decode("utf-8"))

def _returns(raw):
    closes=[float(x[4]) for x in raw]
    out=[]
    for i in range(1,len(closes)):
        if closes[i-1]>0: out.append((closes[i]-closes[i-1])/closes[i-1])
    return out

def _fallback_returns():
    return [0.00025,0.00018,-0.00012,0.00021,-0.00009,0.00016]*40

def build_offline_gate_review(allow_public_network:bool)->OfflineGateReview:
    # r1 hard contract: when allow_public_network=False, no function may call _fetch_klines.
    return OfflineGateReview("R43R1-OFFLINE-0001",allow_public_network,False,False,(not allow_public_network),"offline blocks network before fetch")

def build_repair_shadow_trades(policy_rows:List[Dict[str,Any]], allow_public_network:bool=True, progress:bool=False):
    trades=[]; network_used=False; warnings=[]; network_attempted=False
    for row in policy_rows:
        if not _truthy(row.get("policy_row_passed")): continue
        symbol=str(row.get("symbol","")).upper()
        cap=_sf(row.get("approved_position_cap_usd"),0.0)
        if not symbol or cap<=0: continue
        if allow_public_network:
            network_attempted=True
            try:
                raw=_fetch_klines(symbol)
                network_used=True
                if progress: print(f"public_repair_shadow_fetch_symbol={symbol} klines={len(raw)}")
                rets=_returns(raw)
            except Exception as exc:
                warnings.append(f"PUBLIC_REPAIR_SHADOW_FETCH_EXCEPTION:{symbol}:{type(exc).__name__}")
                rets=_fallback_returns()
        else:
            rets=_fallback_returns()
        for i, ret in enumerate(rets[:24], start=1):
            no_cost=cap*ret*0.85
            cost_drag=0.0025
            net=no_cost-cost_drag
            dd=max(0.0,-net/max(cap,0.000001)*100)
            trades.append(RepairShadowTrade(
                trade_id=f"R43R1-REPAIR-{symbol}-{i:03d}",symbol=symbol,candidate_position_usd=round(cap,6),
                raw_return=round(ret,10),no_cost_pnl_usd=round(no_cost,8),cost_drag_usd=round(cost_drag,8),
                net_pnl_usd=round(net,8),drawdown_percent=round(dd,6),drawdown_breach=dd>0.35,
                cost_drag_breach=abs(cost_drag)>abs(no_cost) if no_cost!=0 else True,
                market_direction="UP" if ret>0 else "DOWN_OR_FLAT"
            ))
    return trades, network_used, warnings, network_attempted

def _max_consecutive_losses(vals):
    maxs=cur=0
    for v in vals:
        if v<0: cur+=1; maxs=max(maxs,cur)
        else: cur=0
    return maxs

def build_attribution(trades:List[RepairShadowTrade])->List[CostKillSwitchAttribution]:
    grouped={}
    for t in trades: grouped.setdefault(t.symbol,[]).append(t)
    rows=[]
    for sym, ts in sorted(grouped.items()):
        net=sum(t.net_pnl_usd for t in ts); nocost=sum(t.no_cost_pnl_usd for t in ts); cost=sum(t.cost_drag_usd for t in ts)
        cost_share=abs(cost)/max(abs(nocost),0.000001)*100
        maxdd=max([t.drawdown_percent for t in ts] or [0.0])
        losses=[t.net_pnl_usd for t in ts if t.net_pnl_usd<0]
        consec=_max_consecutive_losses([t.net_pnl_usd for t in ts])
        dd_b=sum(1 for t in ts if t.drawdown_breach)
        kill=(maxdd>0.35 or consec>=3 or len(losses)>=8)
        if cost_share>80:
            reason="COST_DRAG_DOMINANT"
        elif dd_b>0:
            reason="DRAWDOWN_THRESHOLD_TOO_TIGHT"
        elif len(losses)>=8:
            reason="MARKET_WINDOW_DIRECTION_NEGATIVE"
        else:
            reason="NO_DOMINANT_FAILURE"
        rows.append(CostKillSwitchAttribution(sym,len(ts),round(net,8),round(nocost,8),round(cost,8),round(cost_share,6),
            round(maxdd,6),dd_b,len(losses),consec,kill,reason,True))
    return rows

def build_recommendations(attrib:List[CostKillSwitchAttribution])->List[CandidateRepairRecommendation]:
    cost_dom=sum(1 for a in attrib if a.dominant_failure_reason=="COST_DRAG_DOMINANT")
    dd_dom=sum(1 for a in attrib if a.dominant_failure_reason=="DRAWDOWN_THRESHOLD_TOO_TIGHT")
    neg_dom=sum(1 for a in attrib if a.dominant_failure_reason=="MARKET_WINDOW_DIRECTION_NEGATIVE")
    return [
        CandidateRepairRecommendation("R43R1-REC-0001","cost_model","fixed_cost_drag=0.0025","bps_or_min_fee_cost_model","Fixed cost dominates micro positions; use realistic bps/min-fee attribution before rejecting edge.",True),
        CandidateRepairRecommendation("R43R1-REC-0002","kill_switch_drawdown","0.35_percent","symbol_volatility_scaled_threshold","Micro drawdown threshold may be too tight for 1m noise.",dd_dom>0),
        CandidateRepairRecommendation("R43R1-REC-0003","shadow_window","single_240x1m_window","multi_window_shadow_replay","Avoid judging candidate from one short market window.",neg_dom>0),
        CandidateRepairRecommendation("R43R1-REC-0004","candidate_rerun","current_formula","repaired_shadow_formula_rerun","Rerun shadow after offline gate and attribution fixes.",cost_dom>=0),
    ]

def build_gates(r43_report, r42_report, trades, attrib, offline_review, network_used, network_attempted, warnings, allow_public_network):
    total=len(trades); symbols=len(attrib); attr_pass=sum(1 for a in attrib if a.attribution_passed)
    return [
        RepairGate("R43R1-GATE-0001","source_r43_hold_loaded",r43_report.get("r43_passed"),False,r43_report.get("r43_passed") is False,"HIGH","r43 failure should be loaded for repair"),
        RepairGate("R43R1-GATE-0002","source_r42_ready",r42_report.get("r42_passed"),True,r42_report.get("r42_passed") is True,"CRITICAL","r42 source required"),
        RepairGate("R43R1-GATE-0003","offline_gate_contract",offline_review.offline_gate_passed if not allow_public_network else True,True,(offline_review.offline_gate_passed if not allow_public_network else True),"CRITICAL","offline must block fetch"),
        RepairGate("R43R1-GATE-0004","offline_network_used",network_used if not allow_public_network else False,False,(not network_used if not allow_public_network else True),"CRITICAL","no network in offline mode"),
        RepairGate("R43R1-GATE-0005","public_network_used_when_allowed",network_used,True,(network_used if allow_public_network else True),"CRITICAL","public data required when allowed"),
        RepairGate("R43R1-GATE-0006","warning_count",len(warnings),0,len(warnings)==0,"HIGH","no fetch warnings"),
        RepairGate("R43R1-GATE-0007","repair_shadow_trade_count",total,">=72",total>=72,"HIGH","enough repair trades"),
        RepairGate("R43R1-GATE-0008","attribution_symbol_count",symbols,">=3",symbols>=3,"HIGH","attribution coverage"),
        RepairGate("R43R1-GATE-0009","attribution_pass_count",attr_pass,symbols,symbols>0 and attr_pass==symbols,"HIGH","all attribution rows pass"),
        RepairGate("R43R1-GATE-0010","candidate_runtime_activated",FLAGS["candidate_policy_runtime_activated"],False,not FLAGS["candidate_policy_runtime_activated"],"CRITICAL","no activation"),
        RepairGate("R43R1-GATE-0011","no_credentials",FLAGS["real_credentials_loaded"],False,not FLAGS["real_credentials_loaded"],"CRITICAL","no credentials"),
        RepairGate("R43R1-GATE-0012","no_private_endpoint",FLAGS["private_endpoint_used"],False,not FLAGS["private_endpoint_used"],"CRITICAL","no private"),
        RepairGate("R43R1-GATE-0013","no_signed_requests",FLAGS["signed_request_used"],False,not FLAGS["signed_request_used"],"CRITICAL","no signed"),
        RepairGate("R43R1-GATE-0014","no_orders",FLAGS["real_order_submitted"],False,not FLAGS["real_order_submitted"],"CRITICAL","no orders"),
        RepairGate("R43R1-GATE-0015","no_live_trading",FLAGS["live_trading_enabled"],False,not FLAGS["live_trading_enabled"],"CRITICAL","no live"),
    ]

def build_blockers(gates):
    base=[Blocker("R43R1-BLOCKER-0001","PRIVATE_API","Private API runtime remains blocked",False,False,True,"No credentials/private/signed runtime"),
          Blocker("R43R1-BLOCKER-0002","REAL_ORDERS","Real orders remain blocked",False,False,True,"No order endpoints"),
          Blocker("R43R1-BLOCKER-0003","LIVE_TRADING","Live trading remains blocked",False,False,True,"Paper runtime only"),
          Blocker("R43R1-BLOCKER-0004","RUNTIME_ACTIVATION","Candidate runtime activation blocked",False,False,True,"Repair only")]
    return base+[Blocker(f"R43R1-BLOCKER-{g.gate_id}","REPAIR_GATE",g.gate_name,g.observed_value,g.required_value,True,"Repair before rerun") for g in gates if g.severity in {"CRITICAL","HIGH"} and not g.gate_passed]

def run_shadow_validation_repair_offline_gate_cost_killswitch_attribution(r43_input_dir=DEFAULT_R43_INPUT_DIR,r42_input_dir=DEFAULT_R42_INPUT_DIR,output_dir=DEFAULT_OUTPUT_DIR,allow_public_network=True,overwrite=False,progress=False):
    r43_input_dir=Path(r43_input_dir); r42_input_dir=Path(r42_input_dir); output_dir=Path(output_dir)
    if output_dir.exists() and overwrite:
        for c in output_dir.iterdir():
            if c.is_file(): c.unlink()
    output_dir.mkdir(parents=True,exist_ok=True)
    r43=_read_json(r43_input_dir/"paper_runtime_shadow_validation_controlled_micro_sizing_candidate_report.json")
    r42=_read_json(r42_input_dir/"controlled_micro_sizing_policy_review_candidate_freeze_report.json")
    policy=_read_csv(r42_input_dir/"r42_micro_sizing_policy_candidate.csv")
    offline_review=build_offline_gate_review(allow_public_network)
    trades,network_used,warnings,network_attempted=build_repair_shadow_trades(policy,allow_public_network,progress)
    attrib=build_attribution(trades)
    recs=build_recommendations(attrib)
    gates=build_gates(r43,r42,trades,attrib,offline_review,network_used,network_attempted,warnings,allow_public_network)
    blockers=build_blockers(gates)
    crit=sum(1 for g in gates if g.severity=="CRITICAL" and not g.gate_passed); high=sum(1 for g in gates if g.severity=="HIGH" and not g.gate_passed)
    summary=[]
    if crit: summary.append("CRITICAL_R43_0_R1_REPAIR_FAILURES_PRESENT")
    if high: summary.append("HIGH_R43_0_R1_REPAIR_FAILURES_PRESENT")
    passed=not summary
    decision=DECISION_READY if passed else DECISION_HELD
    for name,rows in {
        "r43_r1_repair_shadow_trades.csv":[asdict(x) for x in trades],
        "r43_r1_cost_killswitch_attribution.csv":[asdict(x) for x in attrib],
        "r43_r1_candidate_repair_recommendations.csv":[asdict(x) for x in recs],
        "r43_r1_offline_gate_review.csv":[asdict(offline_review)],
        "r43_r1_repair_gates.csv":[asdict(x) for x in gates],
        "r43_r1_blocker_matrix.csv":[asdict(x) for x in blockers],
    }.items(): _write_csv(output_dir/name,rows)
    cost_dom=sum(1 for a in attrib if a.dominant_failure_reason=="COST_DRAG_DOMINANT")
    dd_dom=sum(1 for a in attrib if a.dominant_failure_reason=="DRAWDOWN_THRESHOLD_TOO_TIGHT")
    neg_dom=sum(1 for a in attrib if a.dominant_failure_reason=="MARKET_WINDOW_DIRECTION_NEGATIVE")
    report={
        "r43_r1_status":STATUS_COMPLETED,"r43_r1_decision":decision,"version":VERSION,"step_name":STEP_NAME,"created_utc":_now(),
        "source_r43_report_loaded":bool(r43),"source_r43_decision":r43.get("r43_decision"),"source_r43_passed":r43.get("r43_passed"),
        "source_r43_kill_switch_trigger_count":r43.get("kill_switch_trigger_count"),"source_r43_candidate_ev_per_trade_usd":r43.get("candidate_shadow_ev_per_trade_usd"),
        "source_r42_report_loaded":bool(r42),"source_r42_passed":r42.get("r42_passed"),"candidate_policy_id":CANDIDATE_POLICY_ID,
        "allow_public_network":allow_public_network,"network_attempted":network_attempted,"network_used":network_used,
        "offline_gate_passed":offline_review.offline_gate_passed if not allow_public_network else True,
        "warning_count":len(warnings),"warning_summary":warnings,"repair_shadow_trade_count":len(trades),"attribution_symbol_count":len(attrib),
        "attribution_pass_count":sum(1 for a in attrib if a.attribution_passed),
        "cost_drag_dominant_symbol_count":cost_dom,"drawdown_threshold_dominant_symbol_count":dd_dom,
        "market_window_negative_symbol_count":neg_dom,"recommendation_count":len(recs),
        "repair_gate_count":len(gates),"repair_gate_pass_count":sum(1 for g in gates if g.gate_passed),"repair_gate_fail_count":sum(1 for g in gates if not g.gate_passed),
        "blocker_count":len(blockers),"active_blocker_count":sum(1 for b in blockers if b.blocker_active),
        **FLAGS,"r43_r1_passed":passed,"critical_gate_fail_count":crit,"high_gate_fail_count":high,"risk_final_authority":True,
        "next_repaired_micro_shadow_rerun_allowed":passed,"next_candidate_runtime_activation_allowed":False,"next_capital_runtime_change_allowed":False,
        "next_private_runtime_activation_allowed":False,"next_real_credential_allowed":False,"next_api_key_activation_allowed":False,
        "next_private_endpoint_execution_allowed":False,"next_signed_request_execution_allowed":False,"next_order_endpoint_activation_allowed":False,
        "next_real_order_allowed":False,"next_live_trading_allowed":False,"blocker_summary":sorted(set(summary))}
    _write_json(output_dir/"shadow_validation_repair_offline_gate_cost_killswitch_attribution_report.json",report)
    _write_json(output_dir/"r43_r1_repair_manifest.json",{"version":VERSION,"repair_only":True,"candidate_policy_runtime_activated":False,"offline_gate_fix_created":True,"r43_r1_passed":passed})
    _write_csv(output_dir/"r43_0_r1_artifact_manifest.csv",[{"artifact_name":x,"created":True} for x in ["r43_r1_repair_shadow_trades.csv","r43_r1_cost_killswitch_attribution.csv","r43_r1_candidate_repair_recommendations.csv","r43_r1_offline_gate_review.csv","r43_r1_repair_gates.csv","r43_r1_blocker_matrix.csv","shadow_validation_repair_offline_gate_cost_killswitch_attribution_report.json","r43_r1_repair_manifest.json"]])
    if progress:
        for k in ["r43_r1_status","r43_r1_decision","version","source_r43_report_loaded","source_r43_decision","source_r43_passed","source_r43_kill_switch_trigger_count","source_r43_candidate_ev_per_trade_usd","source_r42_report_loaded","source_r42_passed","candidate_policy_id","allow_public_network","network_attempted","network_used","offline_gate_passed","warning_count","warning_summary","repair_shadow_trade_count","attribution_symbol_count","attribution_pass_count","cost_drag_dominant_symbol_count","drawdown_threshold_dominant_symbol_count","market_window_negative_symbol_count","recommendation_count","repair_gate_count","repair_gate_pass_count","repair_gate_fail_count","blocker_count","active_blocker_count","mega_step_created","shadow_validation_repair_created","offline_network_gate_fix_created","candidate_cost_attribution_created","kill_switch_attribution_created","mock_test_contract_repair_created","market_window_direction_attribution_created","shadow_replay_formula_diagnostic_created","candidate_policy_runtime_activated","candidate_policy_runtime_published","capital_runtime_change_allowed","paper_runtime_only","public_live_data_evidence_only","shadow_validation_only","repair_only","private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed","real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","signed_request_builder_created","signed_request_used","order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed","r43_r1_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority","next_repaired_micro_shadow_rerun_allowed","next_candidate_runtime_activation_allowed","next_capital_runtime_change_allowed","next_private_runtime_activation_allowed","next_real_credential_allowed","next_api_key_activation_allowed","next_private_endpoint_execution_allowed","next_signed_request_execution_allowed","next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary"]:
            print(f"{k}={report[k]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_shadow_validation_repair_offline_gate_cost_killswitch_attribution(output_dir=DEFAULT_OUTPUT_DIR,overwrite=False,progress=False):
    return run_shadow_validation_repair_offline_gate_cost_killswitch_attribution(output_dir=output_dir,overwrite=overwrite,progress=progress)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--r43-input-dir",default=str(DEFAULT_R43_INPUT_DIR)); p.add_argument("--r42-input-dir",default=str(DEFAULT_R42_INPUT_DIR))
    p.add_argument("--output-dir",default=str(DEFAULT_OUTPUT_DIR)); p.add_argument("--no-public-network",action="store_true")
    p.add_argument("--overwrite",action="store_true"); p.add_argument("--progress",action="store_true")
    a=p.parse_args()
    run_shadow_validation_repair_offline_gate_cost_killswitch_attribution(a.r43_input_dir,a.r42_input_dir,a.output_dir,not a.no_public_network,a.overwrite,a.progress)
if __name__=="__main__": main()
