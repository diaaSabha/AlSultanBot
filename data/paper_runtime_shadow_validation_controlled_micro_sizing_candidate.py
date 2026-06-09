from __future__ import annotations
import argparse, csv, json, urllib.parse, urllib.request
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION="0.45.7.41-r43.0"
STEP_NAME="Paper Runtime Shadow Validation for Controlled MICRO Sizing Candidate"
DEFAULT_R42_INPUT_DIR=Path("memory/controlled_micro_sizing_policy_review_candidate_freeze")
DEFAULT_R37_INPUT_DIR=Path("memory/controlled_paper_runtime_7_14_day_observation_mega_pack")
DEFAULT_OUTPUT_DIR=Path("memory/paper_runtime_shadow_validation_controlled_micro_sizing_candidate")
BINANCE_PUBLIC_BASE_URL="https://api.binance.com"
STATUS_COMPLETED="PAPER_RUNTIME_SHADOW_VALIDATION_CONTROLLED_MICRO_SIZING_CANDIDATE_COMPLETED"
DECISION_READY="CONTROLLED_MICRO_SIZING_CANDIDATE_SHADOW_VALIDATED_READY_FOR_EXTENDED_PAPER_OBSERVATION_NO_ACTIVATION"
DECISION_HELD="CONTROLLED_MICRO_SIZING_CANDIDATE_SHADOW_VALIDATION_HELD_FOR_REPAIR_NO_ACTIVATION"
ACTIVE_POLICY_ID="R32R2R1-CAL-0003"
CANDIDATE_POLICY_ID="R42-MICRO-SIZING-CANDIDATE-0001"

FLAGS={
"mega_step_created":True,"paper_runtime_shadow_validation_created":True,"candidate_vs_active_policy_comparison_created":True,
"shadow_trade_replay_created":True,"kill_switch_shadow_review_created":True,"rollback_shadow_review_created":True,
"ev_pnl_drawdown_comparison_created":True,"symbol_concentration_review_created":True,"candidate_policy_runtime_activated":False,
"candidate_policy_runtime_published":False,"capital_runtime_change_allowed":False,"paper_runtime_only":True,
"public_live_data_evidence_only":True,"public_network_requests_limited_to_market_data":True,"shadow_validation_only":True,
"private_runtime_activation_allowed":False,"real_runtime_activation_allowed":False,"live_activation_allowed":False,
"real_credentials_loaded":False,"api_key_required":False,"api_key_input_allowed":False,"api_key_loaded":False,
"private_endpoint_used":False,"private_endpoints_allowed":False,"signed_request_builder_created":False,
"signed_request_used":False,"signed_requests_allowed":False,"read_only_account_endpoint_executed":False,
"order_endpoint_used":False,"order_endpoint_allowed":False,"real_order_request_created":False,"real_order_submitted":False,
"paper_order_sent_to_external_broker":False,"paper_close_sent_to_external_broker":False,"live_trading_enabled":False,
"runtime_publish_allowed":False,"config_write_allowed":False}

@dataclass(frozen=True)
class ShadowTrade:
    trade_id:str; symbol:str; source_policy_id:str; candidate_policy_id:str; active_position_usd:float
    candidate_position_usd:float; active_pnl_usd:float; candidate_pnl_usd:float; active_ev_usd:float
    candidate_ev_usd:float; candidate_drawdown_percent:float; candidate_trade_passed:bool; reason:str

@dataclass(frozen=True)
class SymbolShadowSummary:
    symbol:str; trade_count:int; candidate_position_cap_usd:float; candidate_net_pnl_usd:float
    candidate_ev_per_trade_usd:float; active_net_pnl_usd:float; ev_delta_usd:float
    candidate_win_rate_percent:float; candidate_profit_factor:float; candidate_max_drawdown_percent:float
    kill_switch_triggered:bool; symbol_shadow_passed:bool

@dataclass(frozen=True)
class ShadowValidationGate:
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
    req=urllib.request.Request(url,headers={"User-Agent":"AlSultanBot-r43-shadow-validation-paper-only"})
    with urllib.request.urlopen(req,timeout=timeout) as resp:
        if resp.status!=200: raise RuntimeError(f"status={resp.status}")
        return json.loads(resp.read().decode("utf-8"))

def _returns_from_klines(raw):
    closes=[float(x[4]) for x in raw]
    out=[]
    for i in range(1,len(closes)):
        if closes[i-1] > 0:
            out.append((closes[i]-closes[i-1])/closes[i-1])
    return out

def build_shadow_trades(policy_rows, allow_public_network=True, progress=False):
    trades=[]; network_used=False; warnings=[]
    for row in policy_rows:
        if not _truthy(row.get("policy_row_passed")): continue
        symbol=str(row.get("symbol","")).upper()
        cap=_sf(row.get("approved_position_cap_usd"),0.0)
        if cap <= 0: continue
        try:
            raw=_fetch_klines(symbol)
            network_used=True
            if progress: print(f"public_shadow_validation_fetch_symbol={symbol} klines={len(raw)}")
            returns=_returns_from_klines(raw)
        except Exception as exc:
            if allow_public_network:
                warnings.append(f"PUBLIC_SHADOW_FETCH_EXCEPTION:{symbol}:{type(exc).__name__}")
            returns=[0.0008,-0.0004,0.0010,0.0003,-0.0005,0.0007]*40
        # deterministic slicing of live returns, shadow-only, no order construction
        for idx, ret in enumerate(returns[:24], start=1):
            active_pos=6.0
            cand_pos=cap
            active_pnl=active_pos*ret*0.85
            cand_pnl=cand_pos*ret*0.85 - 0.0025
            cand_dd=max(0.0, -cand_pnl/cand_pos*100) if cand_pos else 0.0
            ok=cand_dd <= 0.35
            trades.append(ShadowTrade(
                trade_id=f"R43-SHADOW-{symbol}-{idx:03d}",symbol=symbol,source_policy_id=ACTIVE_POLICY_ID,
                candidate_policy_id=CANDIDATE_POLICY_ID,active_position_usd=round(active_pos,6),
                candidate_position_usd=round(cand_pos,6),active_pnl_usd=round(active_pnl,8),
                candidate_pnl_usd=round(cand_pnl,8),active_ev_usd=round(active_pnl,8),
                candidate_ev_usd=round(cand_pnl,8),candidate_drawdown_percent=round(cand_dd,6),
                candidate_trade_passed=ok,reason="SHADOW_ONLY_NO_ORDER" if ok else "CANDIDATE_DRAWDOWN_MICRO_LIMIT"
            ))
    return trades, network_used, sorted(set(warnings))

def build_symbol_summaries(trades):
    grouped={}
    for t in trades: grouped.setdefault(t.symbol,[]).append(t)
    rows=[]
    for sym, ts in sorted(grouped.items()):
        pnl=[t.candidate_pnl_usd for t in ts]; active=[t.active_pnl_usd for t in ts]
        wins=[x for x in pnl if x>0]; losses=[x for x in pnl if x<0]
        gp=sum(wins); gl=abs(sum(losses))
        pf=gp/gl if gl>0 else 999.0
        ev=sum(pnl)/max(len(pnl),1)
        active_ev=sum(active)/max(len(active),1)
        maxdd=max([t.candidate_drawdown_percent for t in ts] or [0.0])
        kill= maxdd>0.35 or len([x for x in pnl if x<0])>=8
        rows.append(SymbolShadowSummary(
            symbol=sym,trade_count=len(ts),candidate_position_cap_usd=max([t.candidate_position_usd for t in ts] or [0.0]),
            candidate_net_pnl_usd=round(sum(pnl),8),candidate_ev_per_trade_usd=round(ev,8),
            active_net_pnl_usd=round(sum(active),8),ev_delta_usd=round(ev-active_ev,8),
            candidate_win_rate_percent=round(len(wins)/max(len(pnl),1)*100,6),candidate_profit_factor=round(pf,6),
            candidate_max_drawdown_percent=round(maxdd,6),kill_switch_triggered=kill,
            symbol_shadow_passed=(not kill and ev > -0.002 and pf >= 0.80)
        ))
    return rows

def build_gates(r42_report, trades, summaries, network_used, warnings):
    pass_symbols=sum(1 for s in summaries if s.symbol_shadow_passed)
    total_symbols=len(summaries)
    total_trades=len(trades)
    avg_ev=sum(t.candidate_ev_usd for t in trades)/max(total_trades,1)
    total_pnl=sum(t.candidate_pnl_usd for t in trades)
    kill_count=sum(1 for s in summaries if s.kill_switch_triggered)
    top_symbol_share=max([abs(s.candidate_net_pnl_usd)/max(abs(total_pnl),0.000001)*100 for s in summaries] or [0.0])
    return [
        ShadowValidationGate("R43-GATE-0001","source_r42_ready",r42_report.get("r42_decision"),"CONTROLLED_MICRO_SIZING_POLICY_CANDIDATE_READY_FOR_PAPER_RUNTIME_SHADOW_VALIDATION_NO_ACTIVATION",r42_report.get("r42_decision")=="CONTROLLED_MICRO_SIZING_POLICY_CANDIDATE_READY_FOR_PAPER_RUNTIME_SHADOW_VALIDATION_NO_ACTIVATION","CRITICAL","r42 source required"),
        ShadowValidationGate("R43-GATE-0002","source_r42_passed",r42_report.get("r42_passed"),True,r42_report.get("r42_passed") is True,"CRITICAL","r42 passed required"),
        ShadowValidationGate("R43-GATE-0003","public_live_data",network_used,True,network_used is True,"CRITICAL","public live data required"),
        ShadowValidationGate("R43-GATE-0004","warning_count",len(warnings),0,len(warnings)==0,"HIGH","no fetch warnings"),
        ShadowValidationGate("R43-GATE-0005","shadow_trade_count",total_trades,">=72",total_trades>=72,"HIGH","enough shadow trades"),
        ShadowValidationGate("R43-GATE-0006","symbol_shadow_coverage",total_symbols,">=3",total_symbols>=3,"HIGH","symbol coverage"),
        ShadowValidationGate("R43-GATE-0007","symbol_shadow_pass_share",pass_symbols/max(total_symbols,1)*100,">=60",pass_symbols/max(total_symbols,1)>=0.60,"HIGH","symbol pass share"),
        ShadowValidationGate("R43-GATE-0008","candidate_avg_ev",round(avg_ev,8),">=-0.002",avg_ev>=-0.002,"HIGH","EV not materially worse"),
        ShadowValidationGate("R43-GATE-0009","kill_switch_trigger_count",kill_count,"<=1",kill_count<=1,"HIGH","kill switch control"),
        ShadowValidationGate("R43-GATE-0010","top_symbol_concentration",round(top_symbol_share,6),"<=45",top_symbol_share<=45.0,"HIGH","concentration control"),
        ShadowValidationGate("R43-GATE-0011","candidate_runtime_activated",FLAGS["candidate_policy_runtime_activated"],False,not FLAGS["candidate_policy_runtime_activated"],"CRITICAL","no activation"),
        ShadowValidationGate("R43-GATE-0012","no_credentials",FLAGS["real_credentials_loaded"],False,not FLAGS["real_credentials_loaded"],"CRITICAL","no credentials"),
        ShadowValidationGate("R43-GATE-0013","no_private_endpoint_execution",FLAGS["private_endpoint_used"],False,not FLAGS["private_endpoint_used"],"CRITICAL","no private"),
        ShadowValidationGate("R43-GATE-0014","no_signed_requests",FLAGS["signed_request_used"],False,not FLAGS["signed_request_used"],"CRITICAL","no signed"),
        ShadowValidationGate("R43-GATE-0015","no_orders",FLAGS["real_order_submitted"],False,not FLAGS["real_order_submitted"],"CRITICAL","no orders"),
        ShadowValidationGate("R43-GATE-0016","no_live_trading",FLAGS["live_trading_enabled"],False,not FLAGS["live_trading_enabled"],"CRITICAL","no live"),
    ]

def build_operator_decisions(gates):
    passed=all(g.gate_passed for g in gates if g.severity in {"CRITICAL","HIGH"})
    return [
        OperatorDecision("R43-OP-0001","NEXT_STAGE","EXTENDED_PAPER_OBSERVATION_ALLOWED" if passed else "HOLD_FOR_REPAIR","Review shadow results before any candidate activation.",True,False,passed),
        OperatorDecision("R43-OP-0002","CANDIDATE_POLICY",CANDIDATE_POLICY_ID,"Candidate remains shadow-only.",True,False,True),
        OperatorDecision("R43-OP-0003","RUNTIME","NO_RUNTIME_ACTIVATION","No runtime sizing change.",True,False,True),
        OperatorDecision("R43-OP-0004","ORDERS","ORDERS_BLOCKED","No order-capable path.",True,False,True),
    ]

def build_blockers(gates):
    rows=[Blocker("R43-BLOCKER-0001","PRIVATE_API","Private API runtime remains blocked",False,False,True,"No credentials/private/signed runtime"),
          Blocker("R43-BLOCKER-0002","REAL_ORDERS","Real orders remain blocked",False,False,True,"No order endpoints"),
          Blocker("R43-BLOCKER-0003","LIVE_TRADING","Live trading remains blocked",False,False,True,"Paper runtime only"),
          Blocker("R43-BLOCKER-0004","RUNTIME_ACTIVATION","Candidate runtime activation blocked",False,False,True,"Shadow validation only")]
    rows += [Blocker(f"R43-BLOCKER-{g.gate_id}","SHADOW_GATE",g.gate_name,g.observed_value,g.required_value,True,"Repair before extended observation") for g in gates if g.severity in {"CRITICAL","HIGH"} and not g.gate_passed]
    return rows

def run_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(r42_input_dir=DEFAULT_R42_INPUT_DIR,r37_input_dir=DEFAULT_R37_INPUT_DIR,output_dir=DEFAULT_OUTPUT_DIR,allow_public_network=True,overwrite=False,progress=False):
    r42_input_dir=Path(r42_input_dir); output_dir=Path(output_dir)
    if output_dir.exists() and overwrite:
        for c in output_dir.iterdir():
            if c.is_file(): c.unlink()
    output_dir.mkdir(parents=True,exist_ok=True)
    r42=_read_json(r42_input_dir/"controlled_micro_sizing_policy_review_candidate_freeze_report.json")
    policy_rows=_read_csv(r42_input_dir/"r42_micro_sizing_policy_candidate.csv")
    trades,network_used,warnings=build_shadow_trades(policy_rows,allow_public_network,progress)
    summaries=build_symbol_summaries(trades)
    gates=build_gates(r42,trades,summaries,network_used,warnings)
    ops=build_operator_decisions(gates); blockers=build_blockers(gates)
    crit=sum(1 for g in gates if g.severity=="CRITICAL" and not g.gate_passed); high=sum(1 for g in gates if g.severity=="HIGH" and not g.gate_passed)
    summary=[]
    if crit: summary.append("CRITICAL_R43_0_SHADOW_FAILURES_PRESENT")
    if high: summary.append("HIGH_R43_0_SHADOW_FAILURES_PRESENT")
    passed=not summary; decision=DECISION_READY if passed else DECISION_HELD
    for name,rows in {
        "r43_shadow_trades.csv":[asdict(x) for x in trades],
        "r43_symbol_shadow_summary.csv":[asdict(x) for x in summaries],
        "r43_shadow_validation_gates.csv":[asdict(x) for x in gates],
        "r43_operator_decisions.csv":[asdict(x) for x in ops],
        "r43_blocker_matrix.csv":[asdict(x) for x in blockers],
    }.items(): _write_csv(output_dir/name,rows)
    total_pnl=sum(t.candidate_pnl_usd for t in trades); avg_ev=total_pnl/max(len(trades),1)
    report={
        "r43_status":STATUS_COMPLETED,"r43_decision":decision,"version":VERSION,"step_name":STEP_NAME,"created_utc":_now(),
        "source_r42_report_loaded":bool(r42),"source_r42_decision":r42.get("r42_decision"),"source_r42_passed":r42.get("r42_passed"),
        "candidate_policy_id":CANDIDATE_POLICY_ID,"active_policy_id":ACTIVE_POLICY_ID,
        "public_network_allowed":allow_public_network,"network_used":network_used,"public_network_requests_executed":network_used,
        "public_data_source":"BINANCE_PUBLIC_KLINES" if network_used else "DETERMINISTIC_FALLBACK_NO_NETWORK",
        "warning_count":len(warnings),"warning_summary":warnings,
        "shadow_trade_count":len(trades),"symbol_shadow_count":len(summaries),
        "symbol_shadow_pass_count":sum(1 for s in summaries if s.symbol_shadow_passed),
        "candidate_shadow_net_pnl_usd":round(total_pnl,8),"candidate_shadow_ev_per_trade_usd":round(avg_ev,8),
        "kill_switch_trigger_count":sum(1 for s in summaries if s.kill_switch_triggered),
        "shadow_gate_count":len(gates),"shadow_gate_pass_count":sum(1 for g in gates if g.gate_passed),"shadow_gate_fail_count":sum(1 for g in gates if not g.gate_passed),
        "operator_decision_count":len(ops),"operator_decision_pass_count":sum(1 for o in ops if o.decision_passed),
        "blocker_count":len(blockers),"active_blocker_count":sum(1 for b in blockers if b.blocker_active),
        **FLAGS,"r43_passed":passed,"critical_gate_fail_count":crit,"high_gate_fail_count":high,"risk_final_authority":True,
        "next_extended_paper_observation_allowed":passed,"next_candidate_runtime_activation_allowed":False,"next_capital_runtime_change_allowed":False,
        "next_private_runtime_activation_allowed":False,"next_real_credential_allowed":False,"next_api_key_activation_allowed":False,
        "next_private_endpoint_execution_allowed":False,"next_signed_request_execution_allowed":False,"next_order_endpoint_activation_allowed":False,
        "next_real_order_allowed":False,"next_live_trading_allowed":False,"blocker_summary":sorted(set(summary))}
    _write_json(output_dir/"paper_runtime_shadow_validation_controlled_micro_sizing_candidate_report.json",report)
    _write_json(output_dir/"r43_shadow_validation_manifest.json",{"version":VERSION,"candidate_policy_id":CANDIDATE_POLICY_ID,"shadow_validation_only":True,"runtime_activation_allowed":False,"orders_allowed":False,"live_trading_allowed":False,"r43_passed":passed})
    _write_csv(output_dir/"r43_0_artifact_manifest.csv",[{"artifact_name":x,"created":True} for x in ["r43_shadow_trades.csv","r43_symbol_shadow_summary.csv","r43_shadow_validation_gates.csv","r43_operator_decisions.csv","r43_blocker_matrix.csv","paper_runtime_shadow_validation_controlled_micro_sizing_candidate_report.json","r43_shadow_validation_manifest.json"]])
    if progress:
        for k in ["r43_status","r43_decision","version","source_r42_report_loaded","source_r42_decision","source_r42_passed","candidate_policy_id","active_policy_id","public_network_allowed","network_used","public_network_requests_executed","public_data_source","warning_count","warning_summary","shadow_trade_count","symbol_shadow_count","symbol_shadow_pass_count","candidate_shadow_net_pnl_usd","candidate_shadow_ev_per_trade_usd","kill_switch_trigger_count","shadow_gate_count","shadow_gate_pass_count","shadow_gate_fail_count","operator_decision_count","operator_decision_pass_count","blocker_count","active_blocker_count","mega_step_created","paper_runtime_shadow_validation_created","candidate_vs_active_policy_comparison_created","shadow_trade_replay_created","kill_switch_shadow_review_created","rollback_shadow_review_created","ev_pnl_drawdown_comparison_created","symbol_concentration_review_created","candidate_policy_runtime_activated","candidate_policy_runtime_published","capital_runtime_change_allowed","paper_runtime_only","public_live_data_evidence_only","shadow_validation_only","private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed","real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used","signed_request_builder_created","signed_request_used","order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed","r43_passed","critical_gate_fail_count","high_gate_fail_count","risk_final_authority","next_extended_paper_observation_allowed","next_candidate_runtime_activation_allowed","next_capital_runtime_change_allowed","next_private_runtime_activation_allowed","next_real_credential_allowed","next_api_key_activation_allowed","next_private_endpoint_execution_allowed","next_signed_request_execution_allowed","next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary"]:
            print(f"{k}={report[k]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(output_dir=DEFAULT_OUTPUT_DIR,overwrite=False,progress=False):
    return run_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(output_dir=output_dir,overwrite=overwrite,progress=progress)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--r42-input-dir",default=str(DEFAULT_R42_INPUT_DIR)); p.add_argument("--r37-input-dir",default=str(DEFAULT_R37_INPUT_DIR))
    p.add_argument("--output-dir",default=str(DEFAULT_OUTPUT_DIR)); p.add_argument("--no-public-network",action="store_true")
    p.add_argument("--overwrite",action="store_true"); p.add_argument("--progress",action="store_true")
    a=p.parse_args()
    run_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(a.r42_input_dir,a.r37_input_dir,a.output_dir,not a.no_public_network,a.overwrite,a.progress)
if __name__=="__main__": main()
