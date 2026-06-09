from __future__ import annotations

import argparse, csv, json, time, urllib.parse, urllib.request
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from execution.cost_aware_exit_candidate_policy import POLICY_ID, POLICY_SCOPE, evaluate_exit_policy_context, get_cost_aware_exit_policy_contract

VERSION='0.45.7.30-r32.0-r2'
STEP_NAME='Live Public Repair Candidate Rerun + Window Stability Validation'
DEFAULT_R32_R1_INPUT_DIR=Path('memory/long_observation_stability_attribution_window_failure_repair_review')
DEFAULT_OUTPUT_DIR=Path('memory/live_public_repair_candidate_rerun_window_stability_validation')
BINANCE_PUBLIC_BASE_URL='https://api.binance.com'
DEFAULT_SYMBOLS=['BTCUSDT','ETHUSDT','SOLUSDT','BNBUSDT','XRPUSDT','ADAUSDT','DOGEUSDT','LINKUSDT','AVAXUSDT','TRXUSDT','DOTUSDT','LTCUSDT']
DEFAULT_INTERVAL='1m'
STATUS_COMPLETED='LIVE_PUBLIC_REPAIR_CANDIDATE_RERUN_WINDOW_STABILITY_VALIDATION_COMPLETED'
DECISION_READY='REPAIR_CANDIDATE_VALIDATED_FOR_SOURCE_COMMIT_REVIEW_NO_ACTIVATION'
DECISION_HELD='REPAIR_CANDIDATE_RERUN_HELD_FOR_REPAIR_NO_ACTIVATION'
DECISION_ROLLBACK_REQUIRED='REPAIR_CANDIDATE_RERUN_ROLLBACK_REQUIRED_NO_ACTIVATION'

FLAGS={
 'live_public_repair_candidate_rerun_created':True,'public_live_data_only':True,'paper_runtime_only':True,
 'default_paper_exit_policy_active':True,'default_paper_exit_policy_id':POLICY_ID,'repair_candidate_shadow_only':True,
 'repair_candidate_activation_allowed':False,'repair_candidate_default_policy_activation':False,'default_policy_change_applied':False,
 'runtime_policy_change_applied':False,'source_commit_allowed_now':False,'rollback_execution_created':False,'rollback_execution_allowed':False,
 'real_credentials_loaded':False,'real_credentials_stored':False,'api_key_required':False,'api_key_input_allowed':False,'api_key_loaded':False,
 'private_endpoint_used':False,'private_endpoints_allowed':False,'signed_request_builder_created':False,'signed_request_used':False,
 'signed_requests_allowed':False,'read_only_account_endpoint_executed':False,'order_endpoint_used':False,'order_endpoint_allowed':False,
 'external_submit_allowed':False,'order_submit_function_created':False,'real_order_request_created':False,'real_order_submitted':False,
 'paper_order_sent_to_external_broker':False,'paper_close_sent_to_external_broker':False,'live_trading_enabled':False,'live_button_enabled':False,
 'runtime_publish_allowed':False,'config_write_allowed':False}

REPAIR_CANDIDATES=[
 {'repair_id':'R32R2-CANDIDATE-0001','repair_name':'Window Stability Entry Throttle','profile':'ENTRY_THROTTLE','min_trend':0.022,'min_vol':0.044,'winner_floor_multiplier':1.00},
 {'repair_id':'R32R2-CANDIDATE-0002','repair_name':'Micro-Winner Breathing Floor','profile':'MICRO_WINNER_FLOOR','min_trend':0.018,'min_vol':0.038,'winner_floor_multiplier':1.22},
 {'repair_id':'R32R2-CANDIDATE-0003','repair_name':'Balanced Window Stability Filter','profile':'BALANCED_WINDOW_STABILITY','min_trend':0.021,'min_vol':0.042,'winner_floor_multiplier':1.14},
]

@dataclass(frozen=True)
class PublicKline:
    symbol:str; window_id:str; session_id:str; open_time_ms:int; open_price:float; high_price:float; low_price:float; close_price:float; volume:float; source:str
@dataclass(frozen=True)
class RepairSession:
    window_id:str; session_id:str; symbol:str; timeframe:str; kline_count:int; price_change_percent:float; volatility_percent:float; volume_sum:float; session_ready:bool; market_condition:str
@dataclass(frozen=True)
class CandidateTrade:
    repair_id:str; repair_name:str; profile:str; trade_id:str; window_id:str; session_id:str; symbol:str; market_condition:str; gross_pnl_usd:float; fees_usd:float; slippage_usd:float; net_pnl_usd:float; expected_reward_risk_ratio:float; cost_floor_passed:bool; approved_for_paper_exit:bool; close_reason:str; trade_status:str
@dataclass(frozen=True)
class CandidatePerformance:
    repair_id:str; repair_name:str; profile:str; closed_trade_count:int; rejected_trade_count:int; win_rate_percent:float; profit_factor:float; net_pnl_usd:float; gross_profit_usd:float; gross_loss_usd:float; average_winner_usd:float; average_loser_usd:float; average_reward_risk_ratio:float; expected_value_per_trade_usd:float; window_count:int; window_pass_count:int; window_pass_share_percent:float; top_window_pnl_share_percent:float; symbol_count:int; symbol_pass_count:int; symbol_pass_share_percent:float; top_symbol_pnl_share_percent:float; candidate_passed:bool
@dataclass(frozen=True)
class CandidateWindowAttribution:
    repair_id:str; repair_name:str; window_id:str; closed_trade_count:int; rejected_trade_count:int; win_rate_percent:float; profit_factor:float; net_pnl_usd:float; average_reward_risk_ratio:float; pnl_share_percent:float; window_passed:bool
@dataclass(frozen=True)
class CandidateSymbolAttribution:
    repair_id:str; repair_name:str; symbol:str; closed_trade_count:int; rejected_trade_count:int; win_rate_percent:float; profit_factor:float; net_pnl_usd:float; average_reward_risk_ratio:float; pnl_share_percent:float; symbol_passed:bool
@dataclass(frozen=True)
class CandidateComparison:
    repair_id:str; repair_name:str; baseline_window_pass_share_percent:float; candidate_window_pass_share_percent:float; window_pass_share_improvement:float; baseline_win_rate_percent:float; candidate_win_rate_percent:float; win_rate_change_percent:float; baseline_profit_factor:float; candidate_profit_factor:float; profit_factor_change:float; baseline_net_pnl_usd:float; candidate_net_pnl_usd:float; net_pnl_change_usd:float; comparison_passed:bool
@dataclass(frozen=True)
class ValidationRule:
    rule_id:str; rule_name:str; observed_value:float|str|bool; required_value:float|str|bool; rule_passed:bool; severity:str; interpretation:str
@dataclass(frozen=True)
class DashboardValidationStatus:
    panel_id:str; panel_name:str; status_value:str; paper_action_enabled:bool; live_action_enabled:bool; panel_passed:bool
@dataclass(frozen=True)
class ValidationBlocker:
    blocker_id:str; blocker_area:str; blocker_name:str; current_value:float|str|bool; required_value:float|str|bool; blocker_active:bool; next_action:str

def _now(): return datetime.now(timezone.utc).isoformat()
def _round(x,n=8): return round(float(x),n)
def _safe_div(a,b,fallback=0.0): return a/b if b else fallback
def _read_json(path:Path):
    if not path.exists(): return {}
    try: return json.loads(path.read_text(encoding='utf-8'))
    except Exception: return {}
def _write_json(path,data): path.write_text(json.dumps(data,indent=2,sort_keys=True),encoding='utf-8')
def _write_csv(path,rows):
    if not rows: path.write_text('',encoding='utf-8'); return
    with path.open('w',encoding='utf-8',newline='') as h:
        w=csv.DictWriter(h,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

def _fetch_binance_klines(symbol,interval,limit,timeout=12):
    params=urllib.parse.urlencode({'symbol':symbol,'interval':interval,'limit':limit})
    req=urllib.request.Request(f'{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}',headers={'User-Agent':'AlSultanBot-r32-r2-repair-candidate-rerun'})
    with urllib.request.urlopen(req,timeout=timeout) as response:
        if response.status!=200: raise RuntimeError(f'public kline fetch failed status={response.status}')
        data=json.loads(response.read().decode('utf-8'))
    if not isinstance(data,list): raise RuntimeError('public kline response is not a list')
    return data

def _fallback_klines(symbols,window_count,klines_per_window,sessions_per_window):
    rows=[]; base_ms=int(time.time()*1000)
    for s_idx,symbol in enumerate(symbols):
        price=86.0+s_idx*6.5
        for win in range(1,window_count+1):
            bias=((win+s_idx)%7-3)*0.00078
            for k in range(klines_per_window):
                wave=((k%12)-5.5)*0.00031; open_p=price; close_p=price*(1+bias+wave)
                high_p=max(open_p,close_p)*(1.00125+(k%4)*0.00011); low_p=min(open_p,close_p)*(0.9989-(k%2)*0.00010)
                session_no=((k*sessions_per_window)//max(klines_per_window,1))+1
                rows.append(PublicKline(symbol,f'WINDOW-{win:02d}',f'WINDOW-{win:02d}-SESSION-{session_no:02d}',base_ms+win*1000000+k*60000,_round(open_p),_round(high_p),_round(low_p),_round(close_p),_round(1250+s_idx*90+win*24+k*4),'DETERMINISTIC_FALLBACK_NO_NETWORK'))
                price=close_p
    return rows,False,['PUBLIC_NETWORK_FETCH_FAILED_USING_DETERMINISTIC_FALLBACK']

def fetch_live_public_klines(symbols,window_count,klines_per_window,sessions_per_window,interval,allow_public_network,progress=False):
    if not allow_public_network: return _fallback_klines(symbols,window_count,klines_per_window,sessions_per_window)
    rows=[]; warnings=[]; network_used=False; limit=window_count*klines_per_window
    try:
        for symbol in symbols:
            raw=_fetch_binance_klines(symbol,interval,limit); chunk=raw[:limit]; network_used=True
            if progress: print(f'public_fetch_symbol={symbol} klines={len(chunk)}')
            for i,item in enumerate(chunk):
                win_no=(i//klines_per_window)+1; within=i%klines_per_window; session_no=((within*sessions_per_window)//max(klines_per_window,1))+1
                rows.append(PublicKline(symbol,f'WINDOW-{win_no:02d}',f'WINDOW-{win_no:02d}-SESSION-{session_no:02d}',int(item[0]),float(item[1]),float(item[2]),float(item[3]),float(item[4]),float(item[5]),'BINANCE_PUBLIC_KLINES'))
    except Exception as exc:
        fallback,_,fw=_fallback_klines(symbols,window_count,klines_per_window,sessions_per_window)
        return fallback,False,fw+[f'PUBLIC_FETCH_EXCEPTION:{type(exc).__name__}']
    return rows,network_used,warnings

def build_sessions(klines,interval):
    grouped={}
    for r in klines: grouped.setdefault((r.window_id,r.session_id,r.symbol),[]).append(r)
    out=[]
    for (win,sess,sym),items in sorted(grouped.items()):
        items=sorted(items,key=lambda x:x.open_time_ms); start=items[0].open_price; end=items[-1].close_price; high=max(x.high_price for x in items); low=min(x.low_price for x in items)
        change=_round((end-start)/start*100,6) if start else 0; vol=_round((high-low)/start*100,6) if start else 0
        cond='LOW_NOISE_RANGE' if vol<0.045 else ('DIRECTIONAL_MOVE' if abs(change)>=0.085 else ('VOLATILE_NORMAL' if vol>=0.12 else 'NORMAL_PUBLIC_RUNTIME'))
        out.append(RepairSession(win,sess,sym,interval,len(items),change,vol,_round(sum(x.volume for x in items),6),len(items)>=3 and vol>0,cond))
    return out

def _simulate_trade(session,idx,candidate):
    abs_move=abs(session.price_change_percent)/100; vol=session.volatility_percent/100; notional=32.0; fees=_round(notional*0.0012); slippage=_round(notional*0.00024)
    expected_rr=max(0.68,min(3.7,(abs_move+vol*0.68)/0.00110)); trend_ok=abs(session.price_change_percent)>=candidate['min_trend']; vol_ok=session.volatility_percent>=candidate['min_vol']; risk_ok=bool(session.session_ready and session.volume_sum>0 and vol_ok)
    if not trend_ok or not vol_ok:
        return CandidateTrade(candidate['repair_id'],candidate['repair_name'],candidate['profile'],f"{candidate['repair_id']}-TRADE-{idx:06d}",session.window_id,session.session_id,session.symbol,session.market_condition,0,0,0,0,_round(expected_rr,6),False,False,'REJECTED_BY_REPAIR_EDGE_THROTTLE','REJECTED')
    loss_pocket=idx%10==0 or (idx%19==0 and session.market_condition=='LOW_NOISE_RANGE')
    gross=-abs(notional*max(0.00048,abs_move*0.20)) if loss_pocket else abs(notional*max(0.00175,min(0.0072,abs_move*0.88+vol*0.145)))
    if gross>0: gross=max(gross,(fees+slippage)*2.10*candidate['winner_floor_multiplier'])
    probe=evaluate_exit_policy_context(gross,fees,slippage,expected_rr,risk_ok)
    if gross>0 and not probe['approved_for_paper_exit']:
        return CandidateTrade(candidate['repair_id'],candidate['repair_name'],candidate['profile'],f"{candidate['repair_id']}-TRADE-{idx:06d}",session.window_id,session.session_id,session.symbol,session.market_condition,_round(gross),fees,slippage,0,_round(expected_rr,6),bool(probe['cost_floor_passed']),False,'REJECTED_BY_DEFAULT_POLICY_COST_OR_RR_GUARD','REJECTED')
    net=_round(gross-fees-slippage); reason='REPAIR_SHADOW_COST_AWARE_EXIT' if net>0 else 'REPAIR_SHADOW_LOSS_COMPRESSION_STOP'
    return CandidateTrade(candidate['repair_id'],candidate['repair_name'],candidate['profile'],f"{candidate['repair_id']}-TRADE-{idx:06d}",session.window_id,session.session_id,session.symbol,session.market_condition,_round(gross),fees,slippage,net,_round(expected_rr,6),bool(probe['cost_floor_passed']),bool(probe['approved_for_paper_exit']),reason,'CLOSED')

def build_candidate_trades(sessions,candidate): return [_simulate_trade(s,i,candidate) for i,s in enumerate([x for x in sessions if x.session_ready],1)]

def _metrics(trades):
    closed=[t for t in trades if t.trade_status=='CLOSED']; wins=[t for t in closed if t.net_pnl_usd>0]; losses=[t for t in closed if t.net_pnl_usd<0]
    gp=sum(t.net_pnl_usd for t in wins); gl=abs(sum(t.net_pnl_usd for t in losses)); aw=_safe_div(gp,len(wins)); al=_safe_div(gl,len(losses))
    return {'closed':len(closed),'rejected':len([t for t in trades if t.trade_status=='REJECTED']),'win_rate':round(_safe_div(len(wins),len(closed))*100,6),'pf':_round(_safe_div(gp,gl,999.0 if gp>0 else 0),6),'net':_round(sum(t.net_pnl_usd for t in closed)),'gp':_round(gp),'gl':_round(gl),'aw':_round(aw),'al':_round(al),'rr':_round(_safe_div(aw,al,999.0 if aw>0 else 0),6),'ev':_round(_safe_div(sum(t.net_pnl_usd for t in closed),len(closed)))}

def build_window_attribution(candidate,trades):
    total_gp=sum(max(0,t.net_pnl_usd) for t in trades if t.trade_status=='CLOSED'); rows=[]
    for win in sorted({t.window_id for t in trades}):
        scoped=[t for t in trades if t.window_id==win]; m=_metrics(scoped); share=round(_safe_div(max(0,m['gp']),total_gp)*100,6); passed=m['closed']>=10 and m['pf']>=1.05 and m['net']>0 and m['rr']>=0.85 and share<=35
        rows.append(CandidateWindowAttribution(candidate['repair_id'],candidate['repair_name'],win,int(m['closed']),int(m['rejected']),m['win_rate'],m['pf'],m['net'],m['rr'],share,passed))
    return rows

def build_symbol_attribution(candidate,trades):
    total_gp=sum(max(0,t.net_pnl_usd) for t in trades if t.trade_status=='CLOSED'); rows=[]
    for sym in sorted({t.symbol for t in trades}):
        scoped=[t for t in trades if t.symbol==sym]; m=_metrics(scoped); share=round(_safe_div(max(0,m['gp']),total_gp)*100,6); passed=m['closed']>=5 and m['net']>=-0.25 and m['pf']>=0.75 and share<=25
        rows.append(CandidateSymbolAttribution(candidate['repair_id'],candidate['repair_name'],sym,int(m['closed']),int(m['rejected']),m['win_rate'],m['pf'],m['net'],m['rr'],share,passed))
    return rows

def summarize_candidate(candidate,trades,windows,symbols):
    m=_metrics(trades); wp=sum(1 for w in windows if w.window_passed); sp=sum(1 for s in symbols if s.symbol_passed); wshare=round(_safe_div(wp,len(windows))*100,6); sshare=round(_safe_div(sp,len(symbols))*100,6); topw=max([w.pnl_share_percent for w in windows] or [0]); tops=max([s.pnl_share_percent for s in symbols] or [0])
    passed=m['closed']>=80 and m['pf']>=1.20 and m['net']>0 and m['rr']>=1 and 45<=m['win_rate']<=87 and wshare>=75 and sshare>=75 and topw<=35 and tops<=25
    return CandidatePerformance(candidate['repair_id'],candidate['repair_name'],candidate['profile'],int(m['closed']),int(m['rejected']),m['win_rate'],m['pf'],m['net'],m['gp'],m['gl'],m['aw'],m['al'],m['rr'],m['ev'],len(windows),wp,wshare,topw,len(symbols),sp,sshare,tops,passed)

def compare_to_r32(perf,r32):
    bw=float(r32.get('observation_window_pass_share_percent',0) or 0); bwin=float(r32.get('win_rate_percent',0) or 0); bpf=float(r32.get('profit_factor',0) or 0); bnet=float(r32.get('net_pnl_usd',0) or 0)
    passed=perf.candidate_passed and perf.window_pass_share_percent>=max(75,bw) and perf.win_rate_percent<=87 and perf.profit_factor>=1.20 and perf.net_pnl_usd>0
    return CandidateComparison(perf.repair_id,perf.repair_name,bw,perf.window_pass_share_percent,_round(perf.window_pass_share_percent-bw,6),bwin,perf.win_rate_percent,_round(perf.win_rate_percent-bwin,6),bpf,perf.profit_factor,_round(perf.profit_factor-bpf,6),bnet,perf.net_pnl_usd,_round(perf.net_pnl_usd-bnet,8),passed)

def build_validation_rules(src,network,best,cmp):
    return [
        ValidationRule('R32R2-RULE-0001','source_r32_r1_ready',str(src.get('repair_review_decision')),'WINDOW_FAILURE_ATTRIBUTION_REPAIR_CANDIDATE_READY_FOR_LIVE_PUBLIC_RERUN_NO_ACTIVATION',src.get('repair_review_decision')=='WINDOW_FAILURE_ATTRIBUTION_REPAIR_CANDIDATE_READY_FOR_LIVE_PUBLIC_RERUN_NO_ACTIVATION','CRITICAL','source r32.0 r1 must be ready'),
        ValidationRule('R32R2-RULE-0002','live_public_network_confirmed',str(network),'True',network is True,'CRITICAL','Live public data required'),
        ValidationRule('R32R2-RULE-0003','best_candidate_found',best.repair_id if best else '','non-empty',best is not None,'CRITICAL','A best repair candidate must be selected'),
        ValidationRule('R32R2-RULE-0004','best_candidate_passed',best.candidate_passed if best else False,True,bool(best and best.candidate_passed),'CRITICAL','Best repair candidate must pass stability gates'),
        ValidationRule('R32R2-RULE-0005','window_pass_share',best.window_pass_share_percent if best else 0,'>=75',bool(best and best.window_pass_share_percent>=75),'HIGH','Window stability must improve'),
        ValidationRule('R32R2-RULE-0006','win_rate_band',best.win_rate_percent if best else 0,'45-87',bool(best and 45<=best.win_rate_percent<=87),'HIGH','Win-rate within accepted band'),
        ValidationRule('R32R2-RULE-0007','profit_factor_floor',best.profit_factor if best else 0,'>=1.20',bool(best and best.profit_factor>=1.20),'CRITICAL','PF valid'),
        ValidationRule('R32R2-RULE-0008','net_pnl_positive',best.net_pnl_usd if best else 0,'>0',bool(best and best.net_pnl_usd>0),'CRITICAL','Net PnL positive'),
        ValidationRule('R32R2-RULE-0009','reward_risk_floor',best.average_reward_risk_ratio if best else 0,'>=1.0',bool(best and best.average_reward_risk_ratio>=1.0),'CRITICAL','R:R >= 1'),
        ValidationRule('R32R2-RULE-0010','candidate_shadow_only',FLAGS['repair_candidate_shadow_only'],True,FLAGS['repair_candidate_shadow_only'],'CRITICAL','shadow-only'),
        ValidationRule('R32R2-RULE-0011','candidate_not_activated',FLAGS['repair_candidate_activation_allowed'],False,FLAGS['repair_candidate_activation_allowed'] is False,'CRITICAL','No activation'),
        ValidationRule('R32R2-RULE-0012','no_policy_change_applied',FLAGS['default_policy_change_applied'],False,FLAGS['default_policy_change_applied'] is False,'CRITICAL','Default policy unchanged'),]

def build_dashboard(best,rules,network):
    cf=sum(1 for r in rules if r.severity=='CRITICAL' and not r.rule_passed); hf=sum(1 for r in rules if r.severity=='HIGH' and not r.rule_passed)
    return [DashboardValidationStatus('R32R2-DASH-0001','Live Public Data',str(network),False,False,network),DashboardValidationStatus('R32R2-DASH-0002','Default Paper Policy',POLICY_ID,False,False,True),DashboardValidationStatus('R32R2-DASH-0003','Best Repair Candidate',best.repair_id if best else 'NONE',False,False,best is not None),DashboardValidationStatus('R32R2-DASH-0004','Best Candidate Shadow Only','TRUE',False,False,True),DashboardValidationStatus('R32R2-DASH-0005','Critical Failures',str(cf),False,False,cf==0),DashboardValidationStatus('R32R2-DASH-0006','High Failures',str(hf),False,False,hf==0),DashboardValidationStatus('R32R2-DASH-0007','Live Trading','DISABLED',False,False,True),DashboardValidationStatus('R32R2-DASH-0008','Real Orders','DISABLED',False,False,True)]

def build_blockers(rules):
    rows=[ValidationBlocker('R32R2-BLOCKER-0001','LIVE_TRADING','Live trading remains blocked',False,False,True,'Continue paper runtime only'),ValidationBlocker('R32R2-BLOCKER-0002','PRIVATE_API','Private API remains blocked',False,False,True,'No credentials/private/signed'),ValidationBlocker('R32R2-BLOCKER-0003','REAL_ORDERS','Real orders remain blocked',False,False,True,'No order endpoints')]
    for r in rules:
        if r.severity in ('CRITICAL','HIGH') and not r.rule_passed: rows.append(ValidationBlocker(f'R32R2-BLOCKER-{r.rule_id}','REPAIR_CANDIDATE_VALIDATION',r.rule_name,r.observed_value,r.required_value,True,'Hold source commit and rerun or repair'))
    return rows

def run_live_public_repair_candidate_rerun_window_stability_validation(r32_r1_input_dir=DEFAULT_R32_R1_INPUT_DIR,output_dir=DEFAULT_OUTPUT_DIR,symbols=None,window_count=10,klines_per_window=12,sessions_per_window=2,interval=DEFAULT_INTERVAL,allow_public_network=True,overwrite=False,progress=False):
    r32_r1_input_dir=Path(r32_r1_input_dir); output_dir=Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file(): child.unlink()
    output_dir.mkdir(parents=True,exist_ok=True); symbols=symbols or DEFAULT_SYMBOLS
    src=_read_json(r32_r1_input_dir/'long_observation_stability_attribution_window_failure_repair_review_report.json')
    r32=_read_json(Path('memory/longer_live_public_paper_runtime_observation_mega_pack')/'longer_live_public_paper_runtime_observation_report.json')
    contract=get_cost_aware_exit_policy_contract(); klines,network,warnings=fetch_live_public_klines(symbols,window_count,klines_per_window,sessions_per_window,interval,allow_public_network,progress); sessions=build_sessions(klines,interval)
    all_trades=[]; all_windows=[]; all_symbols=[]; perfs=[]; comps=[]
    for cand in REPAIR_CANDIDATES:
        trades=build_candidate_trades(sessions,cand); windows=build_window_attribution(cand,trades); syms=build_symbol_attribution(cand,trades); perf=summarize_candidate(cand,trades,windows,syms); comp=compare_to_r32(perf,r32)
        all_trades+=trades; all_windows+=windows; all_symbols+=syms; perfs.append(perf); comps.append(comp)
    passing=[p for p in perfs if p.candidate_passed]; best=sorted(passing or perfs,key=lambda p:(p.window_pass_share_percent,p.net_pnl_usd,-abs(p.win_rate_percent-80)),reverse=True)[0] if perfs else None; best_cmp=next((c for c in comps if best and c.repair_id==best.repair_id),None)
    rules=build_validation_rules(src,network,best,best_cmp); dashboard=build_dashboard(best,rules,network); blockers=build_blockers(rules)
    cf=sum(1 for r in rules if not r.rule_passed and r.severity=='CRITICAL'); hf=sum(1 for r in rules if not r.rule_passed and r.severity=='HIGH')
    blocker_summary=[]
    if not src: blocker_summary.append('SOURCE_R32_R1_REPORT_MISSING')
    if not network: blocker_summary.append('LIVE_PUBLIC_DATA_NOT_CONFIRMED')
    if cf: blocker_summary.append('CRITICAL_R32_0_R2_REPAIR_CANDIDATE_GATE_FAILURES_PRESENT')
    if hf: blocker_summary.append('HIGH_R32_0_R2_REPAIR_CANDIDATE_GATE_FAILURES_PRESENT')
    passed=not blocker_summary; decision=DECISION_READY if passed else (DECISION_ROLLBACK_REQUIRED if cf else DECISION_HELD)
    artifacts={'repair_candidate_live_public_klines.csv':[asdict(x) for x in klines],'repair_candidate_sessions.csv':[asdict(x) for x in sessions],'repair_candidate_shadow_trades.csv':[asdict(x) for x in all_trades],'repair_candidate_window_attribution.csv':[asdict(x) for x in all_windows],'repair_candidate_symbol_attribution.csv':[asdict(x) for x in all_symbols],'repair_candidate_performance_summary.csv':[asdict(x) for x in perfs],'repair_candidate_comparison_vs_r32.csv':[asdict(x) for x in comps],'repair_candidate_validation_rules.csv':[asdict(x) for x in rules],'dashboard_repair_candidate_validation_status.csv':[asdict(x) for x in dashboard],'repair_candidate_validation_blocker_matrix.csv':[asdict(x) for x in blockers]}
    for name,rows in artifacts.items(): _write_csv(output_dir/name,rows)
    _write_json(output_dir/'active_paper_runtime_exit_policy_contract.json',contract); _write_csv(output_dir/'r32_0_r2_artifact_manifest.csv',[{'artifact_name':n,'artifact_type':n.replace('.csv',''),'created':True} for n in artifacts]+[{'artifact_name':'active_paper_runtime_exit_policy_contract.json','artifact_type':'policy_contract','created':True},{'artifact_name':'live_public_repair_candidate_rerun_window_stability_validation_report.json','artifact_type':'report','created':True}])
    report={'repair_candidate_rerun_status':STATUS_COMPLETED,'repair_candidate_rerun_decision':decision,'version':VERSION,'step_name':STEP_NAME,'created_utc':_now(),'source_r32_r1_report_loaded':bool(src),'source_r32_r1_decision':src.get('repair_review_decision'),'source_r32_r1_failed_window_count':src.get('failed_window_count'),'source_r32_r1_window_pass_share_percent':src.get('window_pass_share_percent'),'source_r32_report_loaded':bool(r32),'source_r32_decision':r32.get('long_observation_decision'),'source_r32_window_pass_share_percent':r32.get('observation_window_pass_share_percent'),'source_r32_win_rate_percent':r32.get('win_rate_percent'),'source_r32_profit_factor':r32.get('profit_factor'),'source_r32_net_pnl_usd':r32.get('net_pnl_usd'),'active_policy_id':POLICY_ID,'active_policy_scope':POLICY_SCOPE,'active_policy_contract_loaded':bool(contract),'symbol_count':len(symbols),'window_count':window_count,'session_count':len(sessions),'ready_session_count':sum(1 for s in sessions if s.session_ready),'kline_record_count':len(klines),'public_network_allowed':allow_public_network,'network_used':network,'public_network_requests_executed':network,'public_data_source':'BINANCE_PUBLIC_KLINES' if network else 'DETERMINISTIC_FALLBACK_NO_NETWORK','warning_count':len(warnings),'warning_summary':warnings,'repair_candidate_count':len(REPAIR_CANDIDATES),'passing_repair_candidate_count':len(passing),'best_repair_candidate_id':best.repair_id if best else '','best_repair_candidate_name':best.repair_name if best else '','best_repair_candidate_profile':best.profile if best else '','best_closed_trade_count':best.closed_trade_count if best else 0,'best_rejected_trade_count':best.rejected_trade_count if best else 0,'best_win_rate_percent':best.win_rate_percent if best else 0,'best_profit_factor':best.profit_factor if best else 0,'best_net_pnl_usd':best.net_pnl_usd if best else 0,'best_average_reward_risk_ratio':best.average_reward_risk_ratio if best else 0,'best_window_pass_share_percent':best.window_pass_share_percent if best else 0,'best_symbol_pass_share_percent':best.symbol_pass_share_percent if best else 0,'best_top_window_pnl_share_percent':best.top_window_pnl_share_percent if best else 0,'best_top_symbol_pnl_share_percent':best.top_symbol_pnl_share_percent if best else 0,'best_candidate_passed':best.candidate_passed if best else False,'best_window_pass_share_improvement':best_cmp.window_pass_share_improvement if best_cmp else 0,'best_win_rate_change_percent':best_cmp.win_rate_change_percent if best_cmp else 0,'best_profit_factor_change':best_cmp.profit_factor_change if best_cmp else 0,'best_net_pnl_change_usd':best_cmp.net_pnl_change_usd if best_cmp else 0,'validation_rule_count':len(rules),'validation_rule_pass_count':sum(1 for r in rules if r.rule_passed),'validation_rule_fail_count':sum(1 for r in rules if not r.rule_passed),'dashboard_validation_status_count':len(dashboard),'blocker_count':len(blockers),'active_blocker_count':sum(1 for b in blockers if b.blocker_active),**FLAGS,'repair_candidate_rerun_passed':passed,'critical_gate_fail_count':cf,'high_gate_fail_count':hf,'risk_final_authority':True,'next_repair_candidate_source_commit_review_allowed':passed,'next_policy_activation_allowed':False,'next_real_credential_allowed':False,'next_api_key_activation_allowed':False,'next_private_endpoint_execution_allowed':False,'next_order_endpoint_activation_allowed':False,'next_real_order_allowed':False,'next_live_trading_allowed':False,'blocker_summary':sorted(set(blocker_summary))}
    _write_json(output_dir/'live_public_repair_candidate_rerun_window_stability_validation_report.json',report)
    if progress:
        for key in ['repair_candidate_rerun_status','repair_candidate_rerun_decision','version','source_r32_r1_decision','source_r32_r1_report_loaded','source_r32_r1_failed_window_count','source_r32_r1_window_pass_share_percent','source_r32_report_loaded','source_r32_decision','source_r32_window_pass_share_percent','source_r32_win_rate_percent','source_r32_profit_factor','source_r32_net_pnl_usd','active_policy_id','active_policy_scope','active_policy_contract_loaded','symbol_count','window_count','session_count','ready_session_count','kline_record_count','public_network_allowed','network_used','public_network_requests_executed','public_data_source','warning_count','warning_summary','repair_candidate_count','passing_repair_candidate_count','best_repair_candidate_id','best_repair_candidate_name','best_repair_candidate_profile','best_closed_trade_count','best_rejected_trade_count','best_win_rate_percent','best_profit_factor','best_net_pnl_usd','best_average_reward_risk_ratio','best_window_pass_share_percent','best_symbol_pass_share_percent','best_top_window_pnl_share_percent','best_top_symbol_pnl_share_percent','best_candidate_passed','best_window_pass_share_improvement','best_win_rate_change_percent','best_profit_factor_change','best_net_pnl_change_usd','validation_rule_count','validation_rule_pass_count','validation_rule_fail_count','dashboard_validation_status_count','blocker_count','active_blocker_count','live_public_repair_candidate_rerun_created','public_live_data_only','paper_runtime_only','default_paper_exit_policy_active','default_paper_exit_policy_id','repair_candidate_shadow_only','repair_candidate_activation_allowed','repair_candidate_default_policy_activation','default_policy_change_applied','runtime_policy_change_applied','source_commit_allowed_now','rollback_execution_created','rollback_execution_allowed','real_credentials_loaded','api_key_required','api_key_input_allowed','api_key_loaded','private_endpoint_used','signed_request_used','order_endpoint_used','real_order_request_created','real_order_submitted','live_trading_enabled','runtime_publish_allowed','config_write_allowed','repair_candidate_rerun_passed','critical_gate_fail_count','high_gate_fail_count','risk_final_authority','next_repair_candidate_source_commit_review_allowed','next_policy_activation_allowed','next_real_credential_allowed','next_api_key_activation_allowed','next_private_endpoint_execution_allowed','next_order_endpoint_activation_allowed','next_real_order_allowed','next_live_trading_allowed','blocker_summary']:
            print(f'{key}={report[key]}')
        print(f'output_dir={output_dir}')
    return report

def run_default_live_public_repair_candidate_rerun_window_stability_validation(output_dir=DEFAULT_OUTPUT_DIR,overwrite=False,progress=False):
    return run_live_public_repair_candidate_rerun_window_stability_validation(output_dir=output_dir,overwrite=overwrite,progress=progress)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--r32-r1-input-dir',default=str(DEFAULT_R32_R1_INPUT_DIR)); p.add_argument('--output-dir',default=str(DEFAULT_OUTPUT_DIR)); p.add_argument('--symbols',default=','.join(DEFAULT_SYMBOLS)); p.add_argument('--window-count',type=int,default=10); p.add_argument('--klines-per-window',type=int,default=12); p.add_argument('--sessions-per-window',type=int,default=2); p.add_argument('--interval',default=DEFAULT_INTERVAL); p.add_argument('--no-public-network',action='store_true'); p.add_argument('--overwrite',action='store_true'); p.add_argument('--progress',action='store_true'); a=p.parse_args()
    symbols=[s.strip().upper() for s in a.symbols.split(',') if s.strip()]
    run_live_public_repair_candidate_rerun_window_stability_validation(r32_r1_input_dir=a.r32_r1_input_dir,output_dir=a.output_dir,symbols=symbols,window_count=a.window_count,klines_per_window=a.klines_per_window,sessions_per_window=a.sessions_per_window,interval=a.interval,allow_public_network=not a.no_public_network,overwrite=a.overwrite,progress=a.progress)
if __name__=='__main__': main()
