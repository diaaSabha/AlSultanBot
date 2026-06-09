
from __future__ import annotations
import argparse, csv, json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

VERSION='0.45.7.60-r60.12'
STEP_NAME='1H Observation Attribution + Profit-Lock / Exit Policy Review'
R60_ROOT=Path('memory/institutional_runner_v2')
R60_11_OBSERVATION_PATH=R60_ROOT/'r60_11_1h_public_paper_observation_latest.json'
R60_11_CYCLES_PATH=R60_ROOT/'r60_11_1h_public_paper_observation_cycles.csv'
R60_11_DASHBOARD_PATH=R60_ROOT/'r60_11_latest_runtime_status_observation.json'
R60_11_STATE_PATH=R60_ROOT/'r60_11_persistent_runtime_state.json'
R60_12_REVIEW_JSON_PATH=R60_ROOT/'r60_12_1h_observation_attribution_exit_policy_review_latest.json'
R60_12_EVENTS_CSV_PATH=R60_ROOT/'r60_12_1h_observation_attribution_exit_events.csv'
R60_12_SUMMARY_CSV_PATH=R60_ROOT/'r60_12_1h_observation_attribution_summary.csv'
R60_12_HISTORY_CSV_PATH=R60_ROOT/'r60_12_1h_observation_attribution_history.csv'
DASHBOARD_STATUS_PATH=R60_ROOT/'r60_12_latest_runtime_status_exit_review.json'
SOURCE_OF_TRUTH_PATH=R60_ROOT/'r60_12_source_of_truth.json'
LEGACY_DASHBOARD_PATH=Path('memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/latest_runtime_status.json')
PROFIT_LOCK_FRACTION_OF_RISK_HEAT=0.20
HWM_GIVEBACK_FRACTION_OF_RISK_HEAT=0.35
TAKER_WEAKNESS_THRESHOLD=0.35
DEPTH_BEARISH_THRESHOLD=-0.50
NATR_VOLATILITY_ELEVATED_THRESHOLD=0.45

def utc_now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def governance_locks():
    return {'public_data_only':True,'paper_only':True,'api_key_required':False,'api_key_used':False,'real_credentials_loaded':False,'private_endpoint_used':False,'signed_request_used':False,'account_endpoint_used':False,'order_endpoint_used':False,'withdrawal_endpoint_used':False,'paper_order_request_created':False,'paper_position_created':False,'real_order_request_created':False,'real_order_submitted':False,'live_trading':False,'budget_expansion_allowed_now':False,'leverage_enabled':False,'runtime_publish_allowed':False,'paper_smoke_auto_started':False,'auto_start_enabled':False,'position_opening_enabled':False,'runner_execution_started':False,'paper_runtime_started':False,'network_used':False,'runtime_logic_changed':False,'exit_policy_changed':False}
def _read_json(path:Path):
    if not path.exists(): return {}
    try: return json.loads(path.read_text(encoding='utf-8'))
    except Exception: return {}
def _f(v,d=0.0):
    try:
        if v is None or v=='': return d
        return float(v)
    except Exception: return d
def _write_json(path:Path,payload:dict):
    path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(payload,indent=2,sort_keys=True),encoding='utf-8')
def read_cycles_from_csv(path:Path):
    if not path.exists(): return []
    with path.open('r',encoding='utf-8',newline='') as f: return list(csv.DictReader(f))
def load_cycle_rows(obs): return list(obs.get('cycle_rows') or []) or read_cycles_from_csv(R60_11_CYCLES_PATH)
def cycle_idx(r):
    try: return int(r.get('cycle_index',0))
    except Exception: return 0
def sort_cycles(rows): return sorted(rows,key=cycle_idx)
def find_hwm_event(rows): return max(rows,key=lambda r:_f(r.get('unrealized_pnl_usd'))) if rows else {}
def find_lwm_event(rows): return min(rows,key=lambda r:_f(r.get('unrealized_pnl_usd'))) if rows else {}
def first_cross(rows,predicate):
    for r in rows:
        if predicate(r): return r
    return None
def streak_count_from_end(rows,predicate):
    c=0
    for r in reversed(rows):
        if predicate(r): c+=1
        else: break
    return c

def compute_exit_review_events(rows:List[dict], risk_heat_usd:float):
    events=[]
    if not rows: return events
    hwm=find_hwm_event(rows); hwm_pnl=_f(hwm.get('unrealized_pnl_usd')); hwm_index=cycle_idx(hwm)
    profit_lock_threshold=round(max(0.01,abs(risk_heat_usd)*PROFIT_LOCK_FRACTION_OF_RISK_HEAT),8)
    giveback_threshold=round(max(0.01,abs(risk_heat_usd)*HWM_GIVEBACK_FRACTION_OF_RISK_HEAT),8)
    first_profit=first_cross(rows,lambda r:_f(r.get('unrealized_pnl_usd'))>=profit_lock_threshold)
    if first_profit: events.append({'event_type':'PROFIT_LOCK_REVIEW_TRIGGER','cycle_index':cycle_idx(first_profit),'event_pnl_usd':_f(first_profit.get('unrealized_pnl_usd')),'threshold_usd':profit_lock_threshold,'reason':'PAPER_PNL_REACHED_20_PERCENT_OF_RISK_HEAT','recommended_policy':'ARM_PROFIT_LOCK_REVIEW_ONLY'})
    after=[r for r in rows if cycle_idx(r)>hwm_index]
    give=first_cross(after,lambda r:(hwm_pnl-_f(r.get('unrealized_pnl_usd')))>=giveback_threshold)
    if give: events.append({'event_type':'HWM_GIVEBACK_REVIEW_TRIGGER','cycle_index':cycle_idx(give),'event_pnl_usd':_f(give.get('unrealized_pnl_usd')),'threshold_usd':giveback_threshold,'hwm_cycle_index':hwm_index,'hwm_pnl_usd':hwm_pnl,'reason':'PAPER_PNL_GAVE_BACK_MORE_THAN_35_PERCENT_OF_RISK_HEAT','recommended_policy':'PROTECTIVE_EXIT_REVIEW_AFTER_HWM_GIVEBACK'})
    weak=first_cross(rows,lambda r:_f(r.get('taker_buy_ratio_5m_time_window'))<=TAKER_WEAKNESS_THRESHOLD)
    if weak: events.append({'event_type':'TAKER_WEAKNESS_REVIEW_TRIGGER','cycle_index':cycle_idx(weak),'event_pnl_usd':_f(weak.get('unrealized_pnl_usd')),'threshold':TAKER_WEAKNESS_THRESHOLD,'observed_value':_f(weak.get('taker_buy_ratio_5m_time_window')),'reason':'5M_TAKER_BUY_RATIO_DROPPED_TO_WEAK_LEVEL','recommended_policy':'EXIT_WARNING_WHEN_TAKER_WEAKNESS_PERSISTS'})
    depth=first_cross(rows,lambda r:_f(r.get('depth50_imbalance'))<=DEPTH_BEARISH_THRESHOLD)
    if depth: events.append({'event_type':'DEPTH50_BEARISH_REVIEW_TRIGGER','cycle_index':cycle_idx(depth),'event_pnl_usd':_f(depth.get('unrealized_pnl_usd')),'threshold':DEPTH_BEARISH_THRESHOLD,'observed_value':_f(depth.get('depth50_imbalance')),'reason':'DEPTH50_ORDERBOOK_BECAME_STRONGLY_ASK_HEAVY','recommended_policy':'EXIT_WARNING_WHEN_DEPTH50_NEGATIVE_AND_TAKER_WEAK'})
    pos=False; rt=None
    for r in rows:
        if _f(r.get('unrealized_pnl_usd'))>0: pos=True
        if pos and _f(r.get('unrealized_pnl_usd'))<0: rt=r; break
    if rt: events.append({'event_type':'ROUND_TRIP_TO_NEGATIVE_REVIEW_TRIGGER','cycle_index':cycle_idx(rt),'event_pnl_usd':_f(rt.get('unrealized_pnl_usd')),'reason':'OBSERVATION_WENT_FROM_PROFITABLE_TO_NEGATIVE','recommended_policy':'REQUIRE_HWM_GIVEBACK_OR_MOMENTUM_FAILURE_EXIT_REVIEW'})
    return events

def summarize_cycle_conditions(rows):
    if not rows: return {}
    tv=[_f(r.get('taker_buy_ratio_5m_time_window')) for r in rows]; d50=[_f(r.get('depth50_imbalance')) for r in rows]; d20=[_f(r.get('depth20_imbalance')) for r in rows]; n=[_f(r.get('true_natr15_percent')) for r in rows]; pnl=[_f(r.get('unrealized_pnl_usd')) for r in rows]
    last=rows[-10:] if len(rows)>=10 else rows; lt=[_f(r.get('taker_buy_ratio_5m_time_window')) for r in last]; ld=[_f(r.get('depth50_imbalance')) for r in last]; lp=[_f(r.get('unrealized_pnl_usd')) for r in last]
    return {'cycle_count':len(rows),'positive_cycle_count':sum(v>0 for v in pnl),'negative_cycle_count':sum(v<0 for v in pnl),'flat_cycle_count':sum(v==0 for v in pnl),'average_taker_buy_ratio_5m':round(sum(tv)/len(tv),8),'min_taker_buy_ratio_5m':round(min(tv),8),'max_taker_buy_ratio_5m':round(max(tv),8),'average_depth50_imbalance':round(sum(d50)/len(d50),8),'min_depth50_imbalance':round(min(d50),8),'max_depth50_imbalance':round(max(d50),8),'average_depth20_imbalance':round(sum(d20)/len(d20),8),'average_true_natr15_percent':round(sum(n)/len(n),8),'min_true_natr15_percent':round(min(n),8),'max_true_natr15_percent':round(max(n),8),'last_10_average_taker_buy_ratio_5m':round(sum(lt)/len(lt),8),'last_10_average_depth50_imbalance':round(sum(ld)/len(ld),8),'last_10_pnl_change_usd':round(lp[-1]-lp[0],8) if len(lp)>=2 else 0.0,'ending_taker_weakness_streak':streak_count_from_end(rows,lambda r:_f(r.get('taker_buy_ratio_5m_time_window'))<=TAKER_WEAKNESS_THRESHOLD),'ending_depth50_bearish_streak':streak_count_from_end(rows,lambda r:_f(r.get('depth50_imbalance'))<=DEPTH_BEARISH_THRESHOLD),'ending_negative_pnl_streak':streak_count_from_end(rows,lambda r:_f(r.get('unrealized_pnl_usd'))<0)}

def decide_exit_policy(obs, rows, events, summary):
    final_pnl=_f(obs.get('final_unrealized_pnl_usd')); max_pnl=_f(obs.get('max_unrealized_pnl_usd')); drawdown=_f(obs.get('drawdown_from_hwm_usd')); risk=_f(obs.get('risk_heat_usd'))
    pl=round(max(0.01,abs(risk)*PROFIT_LOCK_FRACTION_OF_RISK_HEAT),8); gb=round(max(0.01,abs(risk)*HWM_GIVEBACK_FRACTION_OF_RISK_HEAT),8)
    blockers=[]; passes=[]; rec=[]
    if max_pnl>0 and final_pnl<0: blockers.append('PROFITABLE_OBSERVATION_ROUND_TRIPPED_NEGATIVE'); rec.append('ADD_PROFIT_LOCK_REVIEW_GATE')
    else: passes.append('NO_PROFIT_TO_LOSS_ROUND_TRIP')
    if max_pnl>=pl: blockers.append('PROFIT_LOCK_THRESHOLD_WAS_REACHED_BUT_NOT_USED'); rec.append('SET_PROFIT_LOCK_ARM_AT_20_PERCENT_OF_RISK_HEAT')
    else: passes.append('PROFIT_LOCK_THRESHOLD_NOT_REACHED')
    if abs(drawdown)>=gb: blockers.append('HWM_GIVEBACK_EXCEEDED_REVIEW_THRESHOLD'); rec.append('ADD_HWM_GIVEBACK_PROTECTIVE_EXIT_REVIEW')
    else: passes.append('HWM_GIVEBACK_WITHIN_REVIEW_LIMIT')
    if summary.get('ending_taker_weakness_streak',0)>=2: blockers.append('ENDING_TAKER_WEAKNESS_PERSISTED'); rec.append('ADD_TAKER_WEAKNESS_PERSISTENCE_EXIT_WARNING')
    if summary.get('ending_depth50_bearish_streak',0)>=2: blockers.append('ENDING_DEPTH50_BEARISH_PERSISTED'); rec.append('ADD_DEPTH50_BEARISH_PERSISTENCE_EXIT_WARNING')
    if summary.get('average_true_natr15_percent',0)>=NATR_VOLATILITY_ELEVATED_THRESHOLD: passes.append('TRUE_NATR15_ELEVATED_AWARENESS_RECORDED')
    ready=len(blockers)==0
    return {'exit_policy_review_passed':True,'exit_policy_decision':'EXIT_POLICY_PATCH_REQUIRED_BEFORE_24H' if not ready else 'EXIT_POLICY_ACCEPTABLE_FOR_24H','ready_for_24h_observation':ready,'profit_lock_threshold_usd':pl,'hwm_giveback_threshold_usd':gb,'exit_policy_pass_codes':passes,'exit_policy_blocker_codes':blockers,'recommended_exit_policy_changes':sorted(set(rec)),'runtime_logic_changed':False,'exit_policy_changed':False}

def build_review():
    obs=_read_json(R60_11_OBSERVATION_PATH); dash=_read_json(R60_11_DASHBOARD_PATH); state=_read_json(R60_11_STATE_PATH); legacy=_read_json(LEGACY_DASHBOARD_PATH); rows=sort_cycles(load_cycle_rows(obs)); blockers=[]
    if not obs: blockers.append('SOURCE_R60_11_OBSERVATION_MISSING')
    if not obs.get('r60_11_passed'): blockers.append('SOURCE_R60_11_NOT_PASSED')
    if not rows: blockers.append('R60_11_CYCLE_ROWS_MISSING')
    if dash and dash.get('r60_11_passed') is not True: blockers.append('R60_11_DASHBOARD_NOT_PASSED')
    if obs and obs.get('paper_order_request_created') is not False: blockers.append('SOURCE_CREATED_PAPER_ORDER_REQUEST_UNEXPECTED')
    if obs and obs.get('real_order_submitted') is not False: blockers.append('SOURCE_CREATED_REAL_ORDER_UNEXPECTED')
    risk=_f(obs.get('risk_heat_usd')); events=compute_exit_review_events(rows,risk); summary=summarize_cycle_conditions(rows); policy=decide_exit_policy(obs,rows,events,summary) if obs and rows else {'exit_policy_review_passed':False,'exit_policy_decision':'EXIT_POLICY_REVIEW_HELD_FOR_MISSING_DATA','ready_for_24h_observation':False,'profit_lock_threshold_usd':0,'hwm_giveback_threshold_usd':0,'exit_policy_pass_codes':[],'exit_policy_blocker_codes':['MISSING_DATA'],'recommended_exit_policy_changes':[],'runtime_logic_changed':False,'exit_policy_changed':False}
    hwm=find_hwm_event(rows); lwm=find_lwm_event(rows); final=rows[-1] if rows else {}; max_pnl=_f(obs.get('max_unrealized_pnl_usd',hwm.get('unrealized_pnl_usd'))); final_pnl=_f(obs.get('final_unrealized_pnl_usd',final.get('unrealized_pnl_usd'))); give=round(max_pnl-final_pnl,8); passed=len(blockers)==0 and bool(policy.get('exit_policy_review_passed'))
    return {'step_name':STEP_NAME,'version':VERSION,'timestamp_utc':utc_now(),'review_status':'ONE_HOUR_OBSERVATION_ATTRIBUTION_EXIT_POLICY_REVIEW_COMPLETED' if passed else 'ONE_HOUR_OBSERVATION_ATTRIBUTION_EXIT_POLICY_REVIEW_HELD','review_decision':policy.get('exit_policy_decision'),'source_r60_11_observation_loaded':bool(obs),'source_r60_11_passed':bool(obs.get('r60_11_passed')),'source_r60_11_dashboard_loaded':bool(dash),'source_r60_11_state_loaded':bool(state),'legacy_dashboard_loaded':bool(legacy),'symbol':obs.get('symbol'),'edge_type':obs.get('edge_type'),'direction':obs.get('direction'),'allocation_usd':obs.get('allocation_usd'),'risk_heat_usd':risk,'cycle_count':len(rows),'successful_observation_cycle_count':obs.get('successful_observation_cycle_count'),'entry_reference_price':obs.get('entry_reference_price'),'final_public_price':obs.get('final_public_price'),'final_unrealized_pnl_usd':final_pnl,'final_unrealized_return_percent':obs.get('final_unrealized_return_percent'),'max_unrealized_pnl_usd':max_pnl,'min_unrealized_pnl_usd':obs.get('min_unrealized_pnl_usd',lwm.get('unrealized_pnl_usd')),'hwm_cycle_index':cycle_idx(hwm),'hwm_public_price':hwm.get('public_price'),'hwm_pnl_usd':_f(hwm.get('unrealized_pnl_usd')),'lwm_cycle_index':cycle_idx(lwm),'lwm_public_price':lwm.get('public_price'),'lwm_pnl_usd':_f(lwm.get('unrealized_pnl_usd')),'pnl_giveback_from_hwm_usd':give,'drawdown_from_hwm_usd':obs.get('drawdown_from_hwm_usd'),'condition_summary':summary,'exit_review_event_count':len(events),'exit_review_events':events,**policy,'no_runtime_change':True,'no_order_change':True,'paper_observation_only':True,'dashboard_compatible':True,'dashboard_rebuild_required':False,'next_step_allowed':'r60.13_EXIT_POLICY_PATCH_PROFIT_LOCK_MOMENTUM_FAILURE_REVIEW_NO_ORDERS' if not policy.get('ready_for_24h_observation') else 'r60.14_OPERATOR_REVIEW_FOR_24H_PUBLIC_PAPER_OBSERVATION_NO_REAL_ORDERS','blocker_summary':blockers,'r60_12_passed':passed,**governance_locks()}

def write_outputs(payload):
    R60_ROOT.mkdir(parents=True,exist_ok=True); _write_json(R60_12_REVIEW_JSON_PATH,payload); _write_json(DASHBOARD_STATUS_PATH,{'version':VERSION,'mode':'R60_1H_EXIT_POLICY_REVIEW','review_status':payload.get('review_status'),'review_decision':payload.get('review_decision'),'symbol':payload.get('symbol'),'final_unrealized_pnl_usd':payload.get('final_unrealized_pnl_usd'),'max_unrealized_pnl_usd':payload.get('max_unrealized_pnl_usd'),'pnl_giveback_from_hwm_usd':payload.get('pnl_giveback_from_hwm_usd'),'exit_policy_blocker_codes':payload.get('exit_policy_blocker_codes'),'recommended_exit_policy_changes':payload.get('recommended_exit_policy_changes'),'ready_for_24h_observation':payload.get('ready_for_24h_observation'),'paper_order_request_created':False,'real_order_submitted':False,'private_endpoint_used':False,'signed_request_used':False,'order_endpoint_used':False,'live_trading':False,'r60_12_passed':payload.get('r60_12_passed'),'blocker_summary':payload.get('blocker_summary',[])})
    _write_json(SOURCE_OF_TRUTH_PATH,{'step_name':'r60.12 Source of Truth','version':VERSION,'timestamp_utc':utc_now(),'official_runtime_family':'r60_institutional_runner_v2','official_runtime_status':'EXIT_POLICY_REVIEW_ONLY_NO_RUNTIME_CHANGE','review_path':str(R60_12_REVIEW_JSON_PATH),'events_csv_path':str(R60_12_EVENTS_CSV_PATH),'summary_csv_path':str(R60_12_SUMMARY_CSV_PATH),'source_r60_11_observation_path':str(R60_11_OBSERVATION_PATH),'next_implementation_step':payload.get('next_step_allowed'),'ready_for_24h_observation':payload.get('ready_for_24h_observation'),'r60_12_passed':payload.get('r60_12_passed'),**governance_locks()})
    with R60_12_EVENTS_CSV_PATH.open('w',encoding='utf-8',newline='') as f:
        fields=['event_type','cycle_index','event_pnl_usd','threshold_usd','threshold','observed_value','hwm_cycle_index','hwm_pnl_usd','reason','recommended_policy']; w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); [w.writerow({k:e.get(k) for k in fields}) for e in payload.get('exit_review_events',[])]
    with R60_12_SUMMARY_CSV_PATH.open('w',encoding='utf-8',newline='') as f:
        fields=['timestamp_utc','symbol','cycle_count','final_unrealized_pnl_usd','max_unrealized_pnl_usd','min_unrealized_pnl_usd','pnl_giveback_from_hwm_usd','hwm_cycle_index','lwm_cycle_index','average_taker_buy_ratio_5m','last_10_average_taker_buy_ratio_5m','average_depth50_imbalance','last_10_average_depth50_imbalance','ending_taker_weakness_streak','ending_depth50_bearish_streak','ending_negative_pnl_streak','ready_for_24h_observation','review_decision','r60_12_passed']; s=payload.get('condition_summary',{}); w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerow({'timestamp_utc':payload.get('timestamp_utc'),'symbol':payload.get('symbol'),'cycle_count':payload.get('cycle_count'),'final_unrealized_pnl_usd':payload.get('final_unrealized_pnl_usd'),'max_unrealized_pnl_usd':payload.get('max_unrealized_pnl_usd'),'min_unrealized_pnl_usd':payload.get('min_unrealized_pnl_usd'),'pnl_giveback_from_hwm_usd':payload.get('pnl_giveback_from_hwm_usd'),'hwm_cycle_index':payload.get('hwm_cycle_index'),'lwm_cycle_index':payload.get('lwm_cycle_index'),'average_taker_buy_ratio_5m':s.get('average_taker_buy_ratio_5m'),'last_10_average_taker_buy_ratio_5m':s.get('last_10_average_taker_buy_ratio_5m'),'average_depth50_imbalance':s.get('average_depth50_imbalance'),'last_10_average_depth50_imbalance':s.get('last_10_average_depth50_imbalance'),'ending_taker_weakness_streak':s.get('ending_taker_weakness_streak'),'ending_depth50_bearish_streak':s.get('ending_depth50_bearish_streak'),'ending_negative_pnl_streak':s.get('ending_negative_pnl_streak'),'ready_for_24h_observation':payload.get('ready_for_24h_observation'),'review_decision':payload.get('review_decision'),'r60_12_passed':payload.get('r60_12_passed')})
    hist_exists=R60_12_HISTORY_CSV_PATH.exists()
    with R60_12_HISTORY_CSV_PATH.open('a',encoding='utf-8',newline='') as f:
        fields=['timestamp_utc','symbol','final_unrealized_pnl_usd','max_unrealized_pnl_usd','pnl_giveback_from_hwm_usd','review_decision','ready_for_24h_observation','r60_12_passed']; w=csv.DictWriter(f,fieldnames=fields); 
        if not hist_exists: w.writeheader()
        w.writerow({'timestamp_utc':payload.get('timestamp_utc'),'symbol':payload.get('symbol'),'final_unrealized_pnl_usd':payload.get('final_unrealized_pnl_usd'),'max_unrealized_pnl_usd':payload.get('max_unrealized_pnl_usd'),'pnl_giveback_from_hwm_usd':payload.get('pnl_giveback_from_hwm_usd'),'review_decision':payload.get('review_decision'),'ready_for_24h_observation':payload.get('ready_for_24h_observation'),'r60_12_passed':payload.get('r60_12_passed')})

def run_review(overwrite=False,progress=False):
    payload=build_review(); write_outputs(payload)
    if progress:
        print(f"r60.12 review_status={payload['review_status']}"); print(f"r60.12 final_pnl={payload['final_unrealized_pnl_usd']} hwm={payload['max_unrealized_pnl_usd']} giveback={payload['pnl_giveback_from_hwm_usd']}"); print(f"r60.12 decision={payload['review_decision']} ready_for_24h={payload['ready_for_24h_observation']}"); print(f"r60.12 recommendations={payload['recommended_exit_policy_changes']}"); print(f"r60.12 next_step_allowed={payload['next_step_allowed']}")
    return payload

def main(argv=None):
    p=argparse.ArgumentParser(); p.add_argument('--overwrite',action='store_true'); p.add_argument('--progress',action='store_true'); args=p.parse_args(argv); payload=run_review(args.overwrite,args.progress)
    keys=['review_status','review_decision','version','source_r60_11_observation_loaded','source_r60_11_passed','cycle_count','successful_observation_cycle_count','symbol','allocation_usd','risk_heat_usd','entry_reference_price','final_public_price','final_unrealized_pnl_usd','max_unrealized_pnl_usd','min_unrealized_pnl_usd','hwm_cycle_index','lwm_cycle_index','pnl_giveback_from_hwm_usd','exit_review_event_count','profit_lock_threshold_usd','hwm_giveback_threshold_usd','ready_for_24h_observation','recommended_exit_policy_changes','runtime_logic_changed','exit_policy_changed','paper_order_request_created','real_order_submitted','private_endpoint_used','signed_request_used','order_endpoint_used','live_trading','network_used','r60_12_passed','next_step_allowed','blocker_summary']
    for k in keys: print(f"{k}={payload[k]}")
    return 0 if payload.get('r60_12_passed') else 1
if __name__=='__main__': raise SystemExit(main())
