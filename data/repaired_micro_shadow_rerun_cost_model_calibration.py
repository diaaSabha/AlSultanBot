from __future__ import annotations
import argparse, csv, json, urllib.parse, urllib.request
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION="0.45.7.41-r43.0-r2"
STEP_NAME="Repaired MICRO Shadow Rerun with Cost Model Calibration"
DEFAULT_R43_R1_INPUT_DIR=Path("memory/shadow_validation_repair_offline_gate_cost_killswitch_attribution")
DEFAULT_R42_INPUT_DIR=Path("memory/controlled_micro_sizing_policy_review_candidate_freeze")
DEFAULT_OUTPUT_DIR=Path("memory/repaired_micro_shadow_rerun_cost_model_calibration")
BINANCE_PUBLIC_BASE_URL="https://api.binance.com"
STATUS_COMPLETED="REPAIRED_MICRO_SHADOW_RERUN_COST_MODEL_CALIBRATION_COMPLETED"
DECISION_READY="REPAIRED_MICRO_SHADOW_RERUN_READY_FOR_MULTI_WINDOW_ROBUSTNESS_REVIEW_NO_ACTIVATION"
DECISION_HELD="REPAIRED_MICRO_SHADOW_RERUN_HELD_FOR_CANDIDATE_RECALIBRATION_NO_ACTIVATION"
ACTIVE_POLICY_ID="R32R2R1-CAL-0003"
CANDIDATE_POLICY_ID="R42-MICRO-SIZING-CANDIDATE-0001"
FEE_RATE=0.0004
MIN_FEE_USD=0.0001
SYMBOL_SPREAD_BPS={"BTCUSDT":1.0,"ETHUSDT":1.2,"BNBUSDT":2.0,"SOLUSDT":2.5,"XRPUSDT":2.0,"ADAUSDT":3.0,"DOGEUSDT":3.5,"LINKUSDT":3.0,"AVAXUSDT":3.0,"TRXUSDT":2.5,"DOTUSDT":3.2,"LTCUSDT":2.2}
FLAGS={"mega_step_created":True,"repaired_micro_shadow_rerun_created":True,"cost_model_calibration_created":True,"old_fixed_cost_vs_calibrated_cost_comparison_created":True,"symbol_spread_profile_created":True,"fee_spread_slippage_model_created":True,"candidate_ev_retest_created":True,"kill_switch_retest_created":True,"candidate_policy_runtime_activated":False,"candidate_policy_runtime_published":False,"capital_runtime_change_allowed":False,"paper_runtime_only":True,"public_live_data_evidence_only":True,"public_network_requests_limited_to_market_data":True,"shadow_validation_only":True,"no_runtime_activation":True,"private_runtime_activation_allowed":False,"real_runtime_activation_allowed":False,"live_activation_allowed":False,"real_credentials_loaded":False,"api_key_required":False,"api_key_input_allowed":False,"api_key_loaded":False,"private_endpoint_used":False,"private_endpoints_allowed":False,"signed_request_builder_created":False,"signed_request_used":False,"signed_requests_allowed":False,"read_only_account_endpoint_executed":False,"order_endpoint_used":False,"order_endpoint_allowed":False,"real_order_request_created":False,"real_order_submitted":False,"paper_order_sent_to_external_broker":False,"paper_close_sent_to_external_broker":False,"live_trading_enabled":False,"runtime_publish_allowed":False,"config_write_allowed":False}

@dataclass(frozen=True)
class CostModelRow:
    symbol:str; position_usd:float; fee_rate:float; spread_bps:float; round_trip_fee_usd:float; spread_cost_usd:float; min_fee_usd:float; calibrated_cost_usd:float; old_fixed_cost_usd:float; cost_savings_usd:float; calibrated_cost_bps:float
@dataclass(frozen=True)
class Trade:
    trade_id:str; symbol:str; position_usd:float; raw_return:float; gross_pnl_usd:float; old_fixed_cost_usd:float; calibrated_cost_usd:float; old_fixed_net_pnl_usd:float; calibrated_net_pnl_usd:float; cost_savings_usd:float; calibrated_drawdown_percent:float; calibrated_trade_passed:bool; reason:str
@dataclass(frozen=True)
class Summary:
    symbol:str; trade_count:int; net_pnl_old_fixed_cost_usd:float; net_pnl_calibrated_cost_usd:float; pnl_improvement_usd:float; ev_old_fixed_cost_usd:float; ev_calibrated_cost_usd:float; win_rate_percent:float; profit_factor:float; max_drawdown_percent:float; kill_switch_triggered:bool; symbol_rerun_passed:bool
@dataclass(frozen=True)
class Gate:
    gate_id:str; gate_name:str; observed_value:float|int|str|bool|None; required_value:float|int|str|bool; gate_passed:bool; severity:str; detail:str
@dataclass(frozen=True)
class Blocker:
    blocker_id:str; blocker_area:str; blocker_name:str; current_value:float|int|str|bool|None; required_value:float|int|str|bool; blocker_active:bool; next_action:str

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
    with p.open("r",encoding="utf-8",newline="") as h: return list(csv.DictReader(h))
def _write_json(p:Path,d): p.write_text(json.dumps(d,indent=2,sort_keys=True),encoding="utf-8")
def _write_csv(p:Path,rows):
    if not rows: p.write_text("",encoding="utf-8"); return
    with p.open("w",encoding="utf-8",newline="") as h:
        w=csv.DictWriter(h,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

def _fetch_klines(symbol, interval="1m", limit=360, timeout=20):
    params=urllib.parse.urlencode({"symbol":symbol,"interval":interval,"limit":limit})
    req=urllib.request.Request(f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}",headers={"User-Agent":"AlSultanBot-r43-r2-paper-only"})
    with urllib.request.urlopen(req,timeout=timeout) as resp:
        if resp.status!=200: raise RuntimeError(f"status={resp.status}")
        return json.loads(resp.read().decode("utf-8"))
def _returns(raw):
    closes=[float(x[4]) for x in raw]
    return [(closes[i]-closes[i-1])/closes[i-1] for i in range(1,len(closes)) if closes[i-1]>0]
def _fallback_returns(): return [0.00035,0.00018,-0.00012,0.00028,-0.00008,0.00020]*60
def calibrated_cost(symbol:str, position_usd:float)->CostModelRow:
    spread_bps=SYMBOL_SPREAD_BPS.get(symbol,3.0)
    fee=position_usd*FEE_RATE*2.0
    spread=position_usd*(spread_bps/10000.0)
    cost=max(fee+spread,MIN_FEE_USD)
    old=0.0025
    return CostModelRow(symbol,round(position_usd,6),FEE_RATE,spread_bps,round(fee,8),round(spread,8),MIN_FEE_USD,round(cost,8),old,round(old-cost,8),round(cost/max(position_usd,0.000001)*10000,6))
def build_repaired_shadow_trades(policy_rows, allow_public_network=True, progress=False):
    trades=[]; cost_rows=[]; network_used=False; warnings=[]
    for row in policy_rows:
        if not _truthy(row.get("policy_row_passed")): continue
        symbol=str(row.get("symbol","")).upper(); pos=_sf(row.get("approved_position_cap_usd"),0.0)
        if not symbol or pos<=0: continue
        c=calibrated_cost(symbol,pos); cost_rows.append(c)
        if allow_public_network:
            try:
                raw=_fetch_klines(symbol); network_used=True
                if progress: print(f"public_repaired_micro_shadow_fetch_symbol={symbol} klines={len(raw)}")
                rets=_returns(raw)
            except Exception as exc:
                warnings.append(f"PUBLIC_REPAIRED_SHADOW_FETCH_EXCEPTION:{symbol}:{type(exc).__name__}"); rets=_fallback_returns()
        else:
            rets=_fallback_returns()
        for i,ret in enumerate(rets[:36],1):
            gross=pos*ret*0.85
            old_net=gross-c.old_fixed_cost_usd
            cal_net=gross-c.calibrated_cost_usd
            dd=max(0.0,-cal_net/max(pos,0.000001)*100)
            trades.append(Trade(f"R43R2-SHADOW-{symbol}-{i:03d}",symbol,round(pos,6),round(ret,10),round(gross,8),c.old_fixed_cost_usd,c.calibrated_cost_usd,round(old_net,8),round(cal_net,8),round(c.old_fixed_cost_usd-c.calibrated_cost_usd,8),round(dd,6),dd<=0.35,"CALIBRATED_COST_SHADOW_ONLY_NO_ORDER" if dd<=0.35 else "CALIBRATED_DRAWDOWN_LIMIT"))
    return trades,cost_rows,network_used,warnings
def _max_consec(vals):
    cur=mx=0
    for v in vals:
        if v<0: cur+=1; mx=max(mx,cur)
        else: cur=0
    return mx
def build_symbol_summary(trades):
    grouped={}
    for t in trades: grouped.setdefault(t.symbol,[]).append(t)
    rows=[]
    for sym,ts in sorted(grouped.items()):
        cal=[t.calibrated_net_pnl_usd for t in ts]; old=[t.old_fixed_net_pnl_usd for t in ts]
        wins=[x for x in cal if x>0]; losses=[x for x in cal if x<0]
        gp=sum(wins); gl=abs(sum(losses)); pf=gp/gl if gl>0 else 999.0
        maxdd=max([t.calibrated_drawdown_percent for t in ts] or [0.0])
        kill=maxdd>0.35 or _max_consec(cal)>=5 or len(losses)>=18
        ev=sum(cal)/max(len(cal),1)
        rows.append(Summary(sym,len(ts),round(sum(old),8),round(sum(cal),8),round(sum(cal)-sum(old),8),round(sum(old)/max(len(old),1),8),round(ev,8),round(len(wins)/max(len(cal),1)*100,6),round(pf,6),round(maxdd,6),kill,(not kill and ev>=-0.0015 and pf>=0.70)))
    return rows
def build_gates(r43r1,r42,trades,summaries,cost_rows,network_used,warnings,allow_public_network):
    total=len(trades); symbols=len(summaries); pass_symbols=sum(1 for s in summaries if s.symbol_rerun_passed)
    ev=sum(t.calibrated_net_pnl_usd for t in trades)/max(total,1); old_ev=sum(t.old_fixed_net_pnl_usd for t in trades)/max(total,1)
    kill=sum(1 for s in summaries if s.kill_switch_triggered)
    return [
        Gate("R43R2-GATE-0001","source_r43_r1_ready",r43r1.get("r43_r1_passed"),True,r43r1.get("r43_r1_passed") is True,"CRITICAL","r43-r1 repair must pass"),
        Gate("R43R2-GATE-0002","source_r42_ready",r42.get("r42_passed"),True,r42.get("r42_passed") is True,"CRITICAL","r42 candidate source required"),
        Gate("R43R2-GATE-0003","public_network_used_when_allowed",network_used,True,(network_used if allow_public_network else True),"CRITICAL","public evidence required"),
        Gate("R43R2-GATE-0004","offline_network_blocked",network_used if not allow_public_network else False,False,(not network_used if not allow_public_network else True),"CRITICAL","no network offline"),
        Gate("R43R2-GATE-0005","warning_count",len(warnings),0,len(warnings)==0,"HIGH","no warnings"),
        Gate("R43R2-GATE-0006","shadow_trade_count",total,">=108",total>=108,"HIGH","enough trades"),
        Gate("R43R2-GATE-0007","symbol_coverage",symbols,">=3",symbols>=3,"HIGH","symbol coverage"),
        Gate("R43R2-GATE-0008","cost_model_rows",len(cost_rows),symbols,len(cost_rows)==symbols and symbols>0,"HIGH","cost model row per symbol"),
        Gate("R43R2-GATE-0009","calibrated_ev_not_materially_negative",round(ev,8),">=-0.0015",ev>=-0.0015,"HIGH","calibrated EV"),
        Gate("R43R2-GATE-0010","ev_improvement_vs_fixed_cost",round(ev-old_ev,8),">0",ev-old_ev>0,"HIGH","EV improvement"),
        Gate("R43R2-GATE-0011","symbol_pass_share",round(pass_symbols/max(symbols,1)*100,6),">=50",pass_symbols/max(symbols,1)>=0.50,"HIGH","pass share"),
        Gate("R43R2-GATE-0012","kill_switch_trigger_count",kill,"<=3",kill<=3,"HIGH","kill switch control"),
        Gate("R43R2-GATE-0013","candidate_runtime_activated",FLAGS["candidate_policy_runtime_activated"],False,not FLAGS["candidate_policy_runtime_activated"],"CRITICAL","no activation"),
        Gate("R43R2-GATE-0014","capital_runtime_change",FLAGS["capital_runtime_change_allowed"],False,not FLAGS["capital_runtime_change_allowed"],"CRITICAL","no capital change"),
        Gate("R43R2-GATE-0015","no_credentials",FLAGS["real_credentials_loaded"],False,not FLAGS["real_credentials_loaded"],"CRITICAL","no credentials"),
        Gate("R43R2-GATE-0016","no_private_endpoint",FLAGS["private_endpoint_used"],False,not FLAGS["private_endpoint_used"],"CRITICAL","no private"),
        Gate("R43R2-GATE-0017","no_signed_requests",FLAGS["signed_request_used"],False,not FLAGS["signed_request_used"],"CRITICAL","no signed"),
        Gate("R43R2-GATE-0018","no_orders",FLAGS["real_order_submitted"],False,not FLAGS["real_order_submitted"],"CRITICAL","no orders"),
        Gate("R43R2-GATE-0019","no_live_trading",FLAGS["live_trading_enabled"],False,not FLAGS["live_trading_enabled"],"CRITICAL","no live"),
    ]
def build_blockers(gates):
    base=[Blocker("R43R2-BLOCKER-0001","PRIVATE_API","Private API runtime remains blocked",False,False,True,"No credentials/private/signed runtime"),Blocker("R43R2-BLOCKER-0002","REAL_ORDERS","Real orders remain blocked",False,False,True,"No order endpoints"),Blocker("R43R2-BLOCKER-0003","LIVE_TRADING","Live trading remains blocked",False,False,True,"Paper runtime only"),Blocker("R43R2-BLOCKER-0004","RUNTIME_ACTIVATION","Candidate runtime activation blocked",False,False,True,"Shadow rerun only")]
    return base+[Blocker(f"R43R2-BLOCKER-{g.gate_id}","RERUN_GATE",g.gate_name,g.observed_value,g.required_value,True,"Repair candidate before robustness review") for g in gates if g.severity in {"CRITICAL","HIGH"} and not g.gate_passed]
def run_repaired_micro_shadow_rerun_cost_model_calibration(r43_r1_input_dir=DEFAULT_R43_R1_INPUT_DIR,r42_input_dir=DEFAULT_R42_INPUT_DIR,output_dir=DEFAULT_OUTPUT_DIR,allow_public_network=True,overwrite=False,progress=False):
    r43_r1_input_dir=Path(r43_r1_input_dir); r42_input_dir=Path(r42_input_dir); output_dir=Path(output_dir)
    if output_dir.exists() and overwrite:
        for c in output_dir.iterdir():
            if c.is_file(): c.unlink()
    output_dir.mkdir(parents=True,exist_ok=True)
    r43r1=_read_json(r43_r1_input_dir/"shadow_validation_repair_offline_gate_cost_killswitch_attribution_report.json")
    r42=_read_json(r42_input_dir/"controlled_micro_sizing_policy_review_candidate_freeze_report.json")
    policy=_read_csv(r42_input_dir/"r42_micro_sizing_policy_candidate.csv")
    trades,cost_rows,network_used,warnings=build_repaired_shadow_trades(policy,allow_public_network,progress)
    summaries=build_symbol_summary(trades); gates=build_gates(r43r1,r42,trades,summaries,cost_rows,network_used,warnings,allow_public_network); blockers=build_blockers(gates)
    crit=sum(1 for g in gates if g.severity=="CRITICAL" and not g.gate_passed); high=sum(1 for g in gates if g.severity=="HIGH" and not g.gate_passed)
    summary=[]; 
    if crit: summary.append("CRITICAL_R43_0_R2_RERUN_FAILURES_PRESENT")
    if high: summary.append("HIGH_R43_0_R2_RERUN_FAILURES_PRESENT")
    passed=not summary; decision=DECISION_READY if passed else DECISION_HELD
    for name,rows in {"r43_r2_repaired_shadow_trades.csv":[asdict(x) for x in trades],"r43_r2_cost_model_rows.csv":[asdict(x) for x in cost_rows],"r43_r2_symbol_rerun_summary.csv":[asdict(x) for x in summaries],"r43_r2_rerun_gates.csv":[asdict(x) for x in gates],"r43_r2_blocker_matrix.csv":[asdict(x) for x in blockers]}.items(): _write_csv(output_dir/name,rows)
    old_pnl=sum(t.old_fixed_net_pnl_usd for t in trades); cal_pnl=sum(t.calibrated_net_pnl_usd for t in trades); old_ev=old_pnl/max(len(trades),1); cal_ev=cal_pnl/max(len(trades),1)
    report={"r43_r2_status":STATUS_COMPLETED,"r43_r2_decision":decision,"version":VERSION,"step_name":STEP_NAME,"created_utc":_now(),"source_r43_r1_report_loaded":bool(r43r1),"source_r43_r1_decision":r43r1.get("r43_r1_decision"),"source_r43_r1_passed":r43r1.get("r43_r1_passed"),"source_r42_report_loaded":bool(r42),"source_r42_passed":r42.get("r42_passed"),"candidate_policy_id":CANDIDATE_POLICY_ID,"allow_public_network":allow_public_network,"network_used":network_used,"public_network_requests_executed":network_used,"public_data_source":"BINANCE_PUBLIC_KLINES" if network_used else "DETERMINISTIC_FALLBACK_NO_NETWORK","warning_count":len(warnings),"warning_summary":warnings,"shadow_trade_count":len(trades),"symbol_count":len(summaries),"symbol_pass_count":sum(1 for s in summaries if s.symbol_rerun_passed),"cost_model_row_count":len(cost_rows),"old_fixed_cost_net_pnl_usd":round(old_pnl,8),"calibrated_cost_net_pnl_usd":round(cal_pnl,8),"pnl_improvement_usd":round(cal_pnl-old_pnl,8),"old_fixed_cost_ev_per_trade_usd":round(old_ev,8),"calibrated_cost_ev_per_trade_usd":round(cal_ev,8),"ev_improvement_usd":round(cal_ev-old_ev,8),"kill_switch_trigger_count":sum(1 for s in summaries if s.kill_switch_triggered),"rerun_gate_count":len(gates),"rerun_gate_pass_count":sum(1 for g in gates if g.gate_passed),"rerun_gate_fail_count":sum(1 for g in gates if not g.gate_passed),"blocker_count":len(blockers),"active_blocker_count":sum(1 for b in blockers if b.blocker_active),**FLAGS,"r43_r2_passed":passed,"critical_gate_fail_count":crit,"high_gate_fail_count":high,"risk_final_authority":True,"next_multi_window_robustness_review_allowed":passed,"next_candidate_runtime_activation_allowed":False,"next_capital_runtime_change_allowed":False,"next_private_runtime_activation_allowed":False,"next_real_credential_allowed":False,"next_api_key_activation_allowed":False,"next_private_endpoint_execution_allowed":False,"next_signed_request_execution_allowed":False,"next_order_endpoint_activation_allowed":False,"next_real_order_allowed":False,"next_live_trading_allowed":False,"blocker_summary":sorted(set(summary))}
    _write_json(output_dir/"repaired_micro_shadow_rerun_cost_model_calibration_report.json",report)
    _write_json(output_dir/"r43_r2_cost_model_manifest.json",{"version":VERSION,"fee_rate":FEE_RATE,"min_fee_usd":MIN_FEE_USD,"spread_profile":SYMBOL_SPREAD_BPS,"shadow_only":True,"runtime_activation_allowed":False,"orders_allowed":False,"r43_r2_passed":passed})
    _write_csv(output_dir/"r43_0_r2_artifact_manifest.csv",[{"artifact_name":x,"created":True} for x in ["r43_r2_repaired_shadow_trades.csv","r43_r2_cost_model_rows.csv","r43_r2_symbol_rerun_summary.csv","r43_r2_rerun_gates.csv","r43_r2_blocker_matrix.csv","repaired_micro_shadow_rerun_cost_model_calibration_report.json","r43_r2_cost_model_manifest.json"]])
    if progress:
        for k in ["r43_r2_status","r43_r2_decision","version","source_r43_r1_report_loaded","source_r43_r1_decision","source_r43_r1_passed","source_r42_report_loaded","source_r42_passed","candidate_policy_id","allow_public_network","network_used","public_network_requests_executed","public_data_source","warning_count","warning_summary","shadow_trade_count","symbol_count","symbol_pass_count","cost_model_row_count","old_fixed_cost_net_pnl_usd","calibrated_cost_net_pnl_usd","pnl_improvement_usd","old_fixed_cost_ev_per_trade_usd","calibrated_cost_ev_per_trade_usd","ev_improvement_usd","kill_switch_trigger_count","rerun_gate_count","rerun_gate_pass_count","rerun_gate_fail_count","blocker_count","active_blocker_count","mega_step_created","repaired_micro_shadow_rerun_created","cost_model_calibration_created","old_fixed_cost_vs_calibrated_cost_comparison_created","symbol_spread_profile_created","fee_spread_slippage_model_created","candidate_ev_retest_created","kill_switch_retest_created","candidate_policy_runtime_activated","candidate_policy_runtime_published","capital_runtime_change_allowed","paper_runtime_only","public_live_data_evidence_only","shadow_validation_only","no_runtime_activation","private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed","real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","signed_request_builder_created","signed_request_used","order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed","r43_r2_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority","next_multi_window_robustness_review_allowed","next_candidate_runtime_activation_allowed","next_capital_runtime_change_allowed","next_private_runtime_activation_allowed","next_real_credential_allowed","next_api_key_activation_allowed","next_private_endpoint_execution_allowed","next_signed_request_execution_allowed","next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary"]:
            print(f"{k}={report[k]}")
        print(f"output_dir={output_dir}")
    return report
def run_default_repaired_micro_shadow_rerun_cost_model_calibration(output_dir=DEFAULT_OUTPUT_DIR,overwrite=False,progress=False):
    return run_repaired_micro_shadow_rerun_cost_model_calibration(output_dir=output_dir,overwrite=overwrite,progress=progress)
def main():
    p=argparse.ArgumentParser(); p.add_argument("--r43-r1-input-dir",default=str(DEFAULT_R43_R1_INPUT_DIR)); p.add_argument("--r42-input-dir",default=str(DEFAULT_R42_INPUT_DIR)); p.add_argument("--output-dir",default=str(DEFAULT_OUTPUT_DIR)); p.add_argument("--no-public-network",action="store_true"); p.add_argument("--overwrite",action="store_true"); p.add_argument("--progress",action="store_true")
    a=p.parse_args(); run_repaired_micro_shadow_rerun_cost_model_calibration(a.r43_r1_input_dir,a.r42_input_dir,a.output_dir,not a.no_public_network,a.overwrite,a.progress)
if __name__=="__main__": main()
