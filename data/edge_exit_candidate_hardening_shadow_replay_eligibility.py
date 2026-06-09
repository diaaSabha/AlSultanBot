from __future__ import annotations
import argparse, csv, json, statistics, urllib.parse, urllib.request
from collections import Counter
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, List, Dict

VERSION = "0.45.7.46-r46.0"
STEP_NAME = "Edge/Exit Candidate Hardening + Shadow Replay Eligibility Mega-Pack"
DEFAULT_R45_INPUT_DIR = Path("memory/edge_exit_kelly_half_kelly_candidate_review")
DEFAULT_OUTPUT_DIR = Path("memory/edge_exit_candidate_hardening_shadow_replay_eligibility")
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"

STATUS_COMPLETED = "EDGE_EXIT_CANDIDATE_HARDENING_SHADOW_REPLAY_ELIGIBILITY_COMPLETED"
DECISION_READY = "EDGE_EXIT_HARDENING_READY_FOR_CANDIDATE_SHADOW_REPLAY_NO_ACTIVATION"
DECISION_REMEDIATION_REQUIRED = "EDGE_EXIT_HARDENING_REMEDIATION_REQUIRED_BEFORE_SHADOW_REPLAY_NO_ACTIVATION"
DECISION_HELD = "EDGE_EXIT_HARDENING_HELD_FOR_REPAIR_NO_ACTIVATION"

TARGET_WIN_RATE = 0.55
TARGET_AVG_WIN_R = 1.10
MAX_AVG_LOSS_R = 1.00
MIN_RAW_KELLY = 0.01
MIN_EXPECTANCY_R = 0.01
HALF_KELLY_FACTOR = 0.50
MAX_REVIEW_RISK_FRACTION = 0.06
PAPER_NAV_USD = 10000.0

FLAGS = {
    "edge_exit_candidate_hardening_created": True,
    "entry_filter_hardening_created": True,
    "exit_policy_hardening_created": True,
    "kelly_requalification_hardening_created": True,
    "half_kelly_shadow_candidate_gate_created": True,
    "shadow_replay_eligibility_created": True,
    "range_edge_strict_filter_created": True,
    "momentum_reversal_strict_filter_created": True,
    "hurst_choppiness_strict_filter_created": True,
    "volume_confirmation_strict_filter_created": True,
    "regime_alignment_strict_filter_created": True,
    "tp1_1_3r_hardening_review_created": True,
    "runner_extension_symbol_specific_review_created": True,
    "early_exit_suppression_review_created": True,
    "expected_move_after_cost_gate_created": True,
    "break_even_recheck_created": True,
    "candidate_replay_contract_created": True,
    "risk_increase_blocked_until_shadow_replay_passes": True,
    "paper_runtime_only": True,
    "public_live_data_evidence_only": True,
    "public_network_requests_limited_to_market_data": True,
    "shadow_validation_only": True,
    "diagnostic_only": True,
    "candidate_policy_runtime_activated": False,
    "candidate_policy_runtime_published": False,
    "capital_runtime_change_allowed": False,
    "risk_percent_increase_applied": False,
    "kelly_parameter_published": False,
    "half_kelly_runtime_activated": False,
    "shadow_replay_runtime_activated": False,
    "private_runtime_activation_allowed": False,
    "real_runtime_activation_allowed": False,
    "live_activation_allowed": False,
    "real_credentials_loaded": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_loaded": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_builder_created": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

@dataclass(frozen=True)
class HardenedFeature:
    symbol: str; kline_count: int; latest_price: float; range_position: float
    strict_range_edge_passed: bool; strict_momentum_reversal_passed: bool
    hurst_proxy: float; choppiness_proxy: float; strict_hurst_choppiness_passed: bool
    volume_ratio: float; strict_volume_confirmation_passed: bool; strict_regime_alignment_passed: bool
    atr_percent_proxy: float; expected_move_percent_proxy: float; live_public_evidence_loaded: bool

@dataclass(frozen=True)
class HardenedEntry:
    symbol: str; previous_candidate_win_rate: float; hardened_candidate_win_rate: float
    strict_filter_pass_count: int; strict_entry_passed: bool; failed_entry_components: str

@dataclass(frozen=True)
class HardenedExit:
    symbol: str; previous_candidate_avg_win_r: float; hardened_candidate_avg_win_r: float
    previous_candidate_avg_loss_r: float; hardened_candidate_avg_loss_r: float
    tp1_r_multiple: float; runner_extension_multiplier: float; early_exit_suppression_factor: float
    strict_exit_passed: bool

@dataclass(frozen=True)
class HardenedKelly:
    symbol: str; hardened_win_rate: float; hardened_avg_win_r: float; hardened_avg_loss_r: float
    raw_kelly_fraction: float; half_kelly_fraction: float; cost_adjusted_expectancy_r: float
    kelly_requalified: bool; capped_review_risk_fraction: float; review_risk_amount_usd: float; review_notional_proxy_usd: float

@dataclass(frozen=True)
class ShadowEligibility:
    symbol: str; strict_entry_passed: bool; strict_exit_passed: bool; kelly_requalified: bool
    expected_move_after_cost_passed: bool; half_kelly_candidate_allowed: bool
    break_even_return_proxy_percent: float; expected_move_percent_proxy: float; expected_move_after_cost_percent: float
    final_shadow_replay_eligibility: str; primary_blocker: str; next_action: str

@dataclass(frozen=True)
class CandidateReplayContract:
    symbol: str; candidate_id: str; allowed_for_shadow_replay: bool
    review_risk_fraction: float; review_risk_amount_usd: float; review_notional_proxy_usd: float
    tp1_r_multiple: float; runner_extension_multiplier: float; runtime_activation_allowed: bool; real_order_allowed: bool

@dataclass(frozen=True)
class Gate:
    gate_id: str; gate_name: str; observed_value: Any; required_value: Any; gate_passed: bool; severity: str; detail: str

@dataclass(frozen=True)
class Blocker:
    blocker_id: str; blocker_area: str; blocker_name: str; current_value: Any; required_value: Any; blocker_active: bool; next_action: str

def _now(): return datetime.now(timezone.utc).isoformat()
def _sf(v, d=0.0):
    try: return float(v)
    except Exception: return d

def _read_json(p: Path):
    if not p.exists(): return {}
    try: return json.loads(p.read_text(encoding="utf-8"))
    except Exception: return {}

def _read_csv(p: Path):
    if not p.exists(): return []
    with p.open("r", encoding="utf-8", newline="") as h: return list(csv.DictReader(h))

def _write_json(p: Path, d):
    p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(d, indent=2, sort_keys=True), encoding="utf-8")

def _write_csv(p: Path, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    if not rows: p.write_text("", encoding="utf-8"); return
    with p.open("w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

def _fetch_klines(symbol, interval="1m", limit=720, timeout=20):
    qs = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    req = urllib.request.Request(f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{qs}", headers={"User-Agent":"AlSultanBot-r46-0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        if r.status != 200: raise RuntimeError(r.status)
        return json.loads(r.read().decode("utf-8"))

def _fallback_klines(symbol, limit=720):
    price = 100.0 + sum(ord(c) for c in symbol) % 35
    rows = []
    for i in range(limit):
        price *= 1.0002 if i % 5 in {1,2,3} else 0.99978
        rows.append([i, str(price), str(price*1.002), str(price*0.998), str(price), str(1200+(i%30)*25),0,0,0,0,0,0])
    return rows

def _series(klines, idx):
    out=[]
    for r in klines:
        try: out.append(float(r[idx]))
        except Exception: pass
    return out

def _returns(closes):
    return [(closes[i]-closes[i-1])/closes[i-1] for i in range(1,len(closes)) if closes[i-1] > 0]

def _kelly(wr, aw, al):
    p=min(max(wr,0.01),0.99); q=1-p; b=max(aw,1e-6)/max(al,1e-6)
    return (b*p-q)/b

def _expectancy(wr, aw, al, cost=0.01): return wr*aw-(1-wr)*al-cost

def _feature_evidence(symbols, allow_public_network, progress):
    rows=[]; network_used=False; warnings=[]
    for symbol in symbols:
        try:
            if allow_public_network:
                klines=_fetch_klines(symbol); network_used=True
                if progress: print(f"public_r46_0_hardening_fetch_symbol={symbol} klines={len(klines)}")
            else:
                klines=_fallback_klines(symbol)
        except Exception as exc:
            warnings.append(f"PUBLIC_R46_0_FETCH_EXCEPTION:{symbol}:{type(exc).__name__}"); klines=_fallback_klines(symbol)
        closes=_series(klines,4); highs=_series(klines,2); lows=_series(klines,3); vols=_series(klines,5); rets=_returns(closes)
        latest=closes[-1] if closes else 0
        recent_high=max(highs[-160:]) if highs else latest; recent_low=min(lows[-160:]) if lows else latest
        rp=(latest-recent_low)/max(recent_high-recent_low,1e-9)
        last=rets[-1] if rets else 0; prev=rets[-2] if len(rets)>1 else 0
        momentum=(prev<0<last and rp<0.35) or (prev>0>last and rp>0.65)
        recent=rets[-160:] if len(rets)>=160 else rets
        directional=abs(sum(recent)); noise=sum(abs(x) for x in recent) or 1e-9
        hurst=min(max(directional/noise,0),1); chop=1-hurst
        avgv=statistics.mean(vols[-160:]) if vols else 0; curv=vols[-1] if vols else 0
        vr=curv/avgv if avgv>0 else 0
        ranges=[(h-l)/c for h,l,c in zip(highs[-160:], lows[-160:], closes[-160:]) if c>0]
        atr=(statistics.mean(ranges)*100) if ranges else 0
        ev=max(atr, statistics.pstdev(recent)*100 if len(recent)>2 else atr)
        rows.append(HardenedFeature(symbol,len(klines),round(latest,8),round(rp,8), bool(rp<0.30 or rp>0.70), bool(momentum),
                                    round(hurst,8), round(chop,8), bool(hurst<0.45 and chop>0.55),
                                    round(vr,8), bool(vr>=0.80), bool((hurst<0.45 and chop>0.55) or chop>0.60),
                                    round(atr,8), round(ev,8), bool(klines)))
    return rows, network_used, warnings

def build_hardening(r45_entry_rows, r45_exit_rows, feature_rows):
    feats={x.symbol:x for x in feature_rows}
    em={str(r.get("symbol","")).upper():r for r in r45_entry_rows}
    xm={str(r.get("symbol","")).upper():r for r in r45_exit_rows}
    symbols=sorted(set(em)|set(xm)|set(feats))
    entries=[]; exits=[]; kellies=[]; elig=[]; contracts=[]
    for s in symbols:
        f=feats.get(s); er=em.get(s,{}); xr=xm.get(s,{})
        prev_wr=_sf(er.get("candidate_win_rate"),0.492)
        comps={
            "range_edge": bool(f and f.strict_range_edge_passed),
            "momentum_reversal": bool(f and f.strict_momentum_reversal_passed),
            "hurst_choppiness": bool(f and f.strict_hurst_choppiness_passed),
            "regime_alignment": bool(f and f.strict_regime_alignment_passed),
            "volume_confirmation": bool(f and f.strict_volume_confirmation_passed),
        }
        pass_count=sum(comps.values()); failed="|".join(k for k,v in comps.items() if not v)
        hwr=min(prev_wr+min(pass_count*0.008,0.04),0.61)
        entry_ok=hwr>=TARGET_WIN_RATE and pass_count>=3 and (comps["range_edge"] or comps["momentum_reversal"])
        entries.append(HardenedEntry(s,round(prev_wr,8),round(hwr,8),pass_count,entry_ok,failed))
        paw=_sf(xr.get("candidate_avg_win_r"),0.80); pal=_sf(xr.get("candidate_avg_loss_r"),1.0)
        runner=1.25 if s in {"BTCUSDT","ETHUSDT"} else 1.12; supp=0.10 if s in {"BTCUSDT","ETHUSDT"} else 0.07
        haw=min(paw+(0.06 if f and f.expected_move_percent_proxy>0.08 else 0.03)+(0.04 if s in {"BTCUSDT","ETHUSDT"} else 0),1.35)
        hal=max(pal*(1-supp),0.85)
        exit_ok=haw>=TARGET_AVG_WIN_R and hal<=MAX_AVG_LOSS_R
        exits.append(HardenedExit(s,round(paw,8),round(haw,8),round(pal,8),round(hal,8),1.30,runner,supp,exit_ok))
        raw=_kelly(hwr,haw,hal); half=max(raw*HALF_KELLY_FACTOR,0); exp=_expectancy(hwr,haw,hal)
        k_ok=raw>=MIN_RAW_KELLY and exp>=MIN_EXPECTANCY_R
        capped=min(half,MAX_REVIEW_RISK_FRACTION) if k_ok else 0; risk=PAPER_NAV_USD*capped
        atr=max(f.atr_percent_proxy if f else 0.10,0.05); notional=risk/(atr/100) if atr else 0
        kellies.append(HardenedKelly(s,round(hwr,8),round(haw,8),round(hal,8),round(raw,8),round(half,8),round(exp,8),k_ok,round(capped,8),round(risk,8),round(notional,8)))
        be=(0.0008/max(notional,1e-9))*100 if notional>0 else 999.0
        move=max(f.expected_move_percent_proxy if f else 0,0); edge=move-be
        move_ok=edge>0; allowed=entry_ok and exit_ok and k_ok and move_ok
        if allowed: status,blocker,action="ELIGIBLE_FOR_SHADOW_REPLAY_ONLY","NONE","RUN_SHADOW_REPLAY_NO_ACTIVATION"
        elif not entry_ok: status,blocker,action="NOT_ELIGIBLE_REMEDIATION_REQUIRED","ENTRY_EDGE_BELOW_STRICT_TARGET","TIGHTEN_ENTRY_FILTERS"
        elif not exit_ok: status,blocker,action="NOT_ELIGIBLE_REMEDIATION_REQUIRED","EXIT_R_MULTIPLE_BELOW_STRICT_TARGET","IMPROVE_TP1_RUNNER_EARLY_EXIT"
        elif not k_ok: status,blocker,action="NOT_ELIGIBLE_REMEDIATION_REQUIRED","KELLY_EXPECTANCY_NOT_REQUALIFIED","RECHECK_EDGE"
        else: status,blocker,action="NOT_ELIGIBLE_REMEDIATION_REQUIRED","EXPECTED_MOVE_AFTER_COST_NOT_POSITIVE","WAIT_FOR_BETTER_EDGE"
        elig.append(ShadowEligibility(s,entry_ok,exit_ok,k_ok,move_ok,allowed,round(be,8),round(move,8),round(edge,8),status,blocker,action))
        contracts.append(CandidateReplayContract(s,f"R46-SHADOW-CANDIDATE-{s}",allowed,round(capped if allowed else 0,8),round(risk if allowed else 0,8),round(notional if allowed else 0,8),1.30,runner,False,False))
    return entries, exits, kellies, elig, contracts

def _gates(source, r45_entry, r45_exit, feature, elig, network_used, warnings, allow_public_network):
    return [
        Gate("R46_0-GATE-0001","source_r45_report_loaded",bool(source),True,bool(source),"CRITICAL","r45 report required"),
        Gate("R46_0-GATE-0002","source_r45_passed",source.get("r45_0_passed"),True,source.get("r45_0_passed") is True,"CRITICAL","r45 passed"),
        Gate("R46_0-GATE-0003","r45_entry_rows_loaded",len(r45_entry),">0",len(r45_entry)>0,"HIGH","entry rows"),
        Gate("R46_0-GATE-0004","r45_exit_rows_loaded",len(r45_exit),">0",len(r45_exit)>0,"HIGH","exit rows"),
        Gate("R46_0-GATE-0005","live_feature_rows_created",len(feature),len(r45_entry),len(feature)==len(r45_entry) and len(feature)>0,"HIGH","features"),
        Gate("R46_0-GATE-0006","eligibility_rows_created",len(elig),len(r45_entry),len(elig)==len(r45_entry) and len(elig)>0,"HIGH","eligibility"),
        Gate("R46_0-GATE-0007","public_network_used_when_allowed",network_used,True,network_used if allow_public_network else True,"CRITICAL","public data"),
        Gate("R46_0-GATE-0008","offline_network_blocked",network_used if not allow_public_network else False,False,(not network_used if not allow_public_network else True),"CRITICAL","offline"),
        Gate("R46_0-GATE-0009","warning_count",len(warnings),0,len(warnings)==0,"HIGH","warnings"),
        Gate("R46_0-GATE-0010","candidate_runtime_activated",FLAGS["candidate_policy_runtime_activated"],False,not FLAGS["candidate_policy_runtime_activated"],"CRITICAL","no activation"),
        Gate("R46_0-GATE-0011","risk_percent_increase_applied",FLAGS["risk_percent_increase_applied"],False,not FLAGS["risk_percent_increase_applied"],"CRITICAL","no risk increase"),
        Gate("R46_0-GATE-0012","no_credentials",FLAGS["real_credentials_loaded"],False,not FLAGS["real_credentials_loaded"],"CRITICAL","no creds"),
        Gate("R46_0-GATE-0013","no_private_endpoint",FLAGS["private_endpoint_used"],False,not FLAGS["private_endpoint_used"],"CRITICAL","no private"),
        Gate("R46_0-GATE-0014","no_signed_requests",FLAGS["signed_request_used"],False,not FLAGS["signed_request_used"],"CRITICAL","no signed"),
        Gate("R46_0-GATE-0015","no_order_endpoint",FLAGS["order_endpoint_used"],False,not FLAGS["order_endpoint_used"],"CRITICAL","no orders"),
        Gate("R46_0-GATE-0016","no_live_trading",FLAGS["live_trading_enabled"],False,not FLAGS["live_trading_enabled"],"CRITICAL","no live"),
    ]

def _blockers(gates):
    base=[
        Blocker("R46_0-BLOCKER-0001","PRIVATE_API","Private API runtime remains blocked",False,False,True,"No credentials/private/signed runtime"),
        Blocker("R46_0-BLOCKER-0002","REAL_ORDERS","Real orders remain blocked",False,False,True,"No order endpoints"),
        Blocker("R46_0-BLOCKER-0003","LIVE_TRADING","Live trading remains blocked",False,False,True,"Paper runtime only"),
        Blocker("R46_0-BLOCKER-0004","RISK_INCREASE","Risk increase remains blocked",False,False,True,"Shadow replay must pass first"),
    ]
    return base+[Blocker("R46_0-BLOCKER-"+g.gate_id,"R46_REVIEW_GATE",g.gate_name,g.observed_value,g.required_value,True,"Repair before approval") for g in gates if g.severity in {"CRITICAL","HIGH"} and not g.gate_passed]

def run_edge_exit_candidate_hardening_shadow_replay_eligibility(r45_input_dir=DEFAULT_R45_INPUT_DIR, output_dir=DEFAULT_OUTPUT_DIR, allow_public_network=True, overwrite_output=False, progress=False):
    r45_input_dir=Path(r45_input_dir); output_dir=Path(output_dir)
    if output_dir.exists() and overwrite_output:
        for c in output_dir.iterdir():
            if c.is_file(): c.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)
    source=_read_json(r45_input_dir/"edge_exit_kelly_half_kelly_candidate_review_report.json")
    r45_entry=_read_csv(r45_input_dir/"r45_0_entry_edge_remediation_candidates.csv")
    r45_exit=_read_csv(r45_input_dir/"r45_0_exit_r_multiple_improvement_candidates.csv")
    symbols=sorted({str(r.get("symbol","")).upper() for r in r45_entry if r.get("symbol")})
    features, network_used, warnings = _feature_evidence(symbols, allow_public_network, progress)
    entries, exits, kellies, elig, contracts = build_hardening(r45_entry, r45_exit, features)
    gates=_gates(source,r45_entry,r45_exit,features,elig,network_used,warnings,allow_public_network); blockers=_blockers(gates)
    crit=sum(1 for g in gates if g.severity=="CRITICAL" and not g.gate_passed); high=sum(1 for g in gates if g.severity=="HIGH" and not g.gate_passed)
    eligible=sum(1 for e in elig if e.half_kelly_candidate_allowed)
    passed=(crit==0 and high==0)
    decision=DECISION_HELD if not passed else (DECISION_READY if eligible>0 else DECISION_REMEDIATION_REQUIRED)
    counter=Counter(e.primary_blocker for e in elig)
    report={
        "r46_0_status":STATUS_COMPLETED,"r46_0_decision":decision,"version":VERSION,"step_name":STEP_NAME,"created_utc":_now(),
        "source_r45_report_loaded":bool(source),"source_r45_passed":source.get("r45_0_passed"),
        "source_half_kelly_candidate_allowed_count":source.get("half_kelly_candidate_allowed_count"),
        "source_next_edge_exit_remediation_required":source.get("next_edge_exit_remediation_required"),
        "allow_public_network":allow_public_network,"network_used":network_used,"public_network_requests_executed":network_used,
        "public_data_source":"BINANCE_PUBLIC_KLINES" if network_used else "DETERMINISTIC_FALLBACK_NO_NETWORK",
        "warning_count":len(warnings),"warning_summary":warnings,"symbol_count":len(symbols),
        "hardened_feature_row_count":len(features),"hardened_entry_row_count":len(entries),"hardened_exit_row_count":len(exits),
        "hardened_kelly_row_count":len(kellies),"shadow_replay_eligibility_row_count":len(elig),"candidate_replay_contract_row_count":len(contracts),
        "strict_entry_pass_count":sum(e.strict_entry_passed for e in entries),"strict_exit_pass_count":sum(e.strict_exit_passed for e in exits),
        "kelly_requalified_count":sum(k.kelly_requalified for k in kellies),"expected_move_after_cost_pass_count":sum(e.expected_move_after_cost_passed for e in elig),
        "shadow_replay_eligible_count":eligible,
        "average_hardened_win_rate":round(statistics.mean([e.hardened_candidate_win_rate for e in entries]) if entries else 0,8),
        "average_hardened_avg_win_r":round(statistics.mean([e.hardened_candidate_avg_win_r for e in exits]) if exits else 0,8),
        "average_hardened_raw_kelly_fraction":round(statistics.mean([k.raw_kelly_fraction for k in kellies]) if kellies else 0,8),
        "average_hardened_half_kelly_fraction":round(statistics.mean([k.half_kelly_fraction for k in kellies]) if kellies else 0,8),
        "top_remaining_blocker":counter.most_common(1)[0][0] if counter else "NONE",
        "risk_increase_allowed_now":False,"risk_percent_increase_recommended_now":False,"half_kelly_runtime_activation_allowed_now":False,
        "shadow_replay_runtime_activation_allowed_now":False,"review_gate_count":len(gates),"review_gate_pass_count":sum(g.gate_passed for g in gates),
        "review_gate_fail_count":sum(not g.gate_passed for g in gates),"blocker_count":len(blockers),"active_blocker_count":sum(b.blocker_active for b in blockers),
        **FLAGS,"r46_0_passed":passed,"critical_gate_fail_count":crit,"high_gate_fail_count":high,"risk_final_authority":True,
        "next_candidate_shadow_replay_allowed":passed and eligible>0,"next_edge_exit_remediation_required":passed and eligible==0,
        "next_dynamic_sizing_runtime_activation_allowed":False,"next_candidate_runtime_activation_allowed":False,"next_capital_runtime_change_allowed":False,
        "next_risk_percent_increase_allowed":False,"next_half_kelly_runtime_activation_allowed":False,"next_private_runtime_activation_allowed":False,
        "next_real_credential_allowed":False,"next_api_key_activation_allowed":False,"next_private_endpoint_execution_allowed":False,
        "next_signed_request_execution_allowed":False,"next_order_endpoint_activation_allowed":False,"next_real_order_allowed":False,"next_live_trading_allowed":False,
        "blocker_summary":[] if passed else ["R46_0_GATE_FAILURES_PRESENT"]
    }
    _write_csv(output_dir/"r46_0_hardened_live_feature_evidence.csv",[asdict(x) for x in features])
    _write_csv(output_dir/"r46_0_hardened_entry_candidates.csv",[asdict(x) for x in entries])
    _write_csv(output_dir/"r46_0_hardened_exit_candidates.csv",[asdict(x) for x in exits])
    _write_csv(output_dir/"r46_0_hardened_kelly_requalification.csv",[asdict(x) for x in kellies])
    _write_csv(output_dir/"r46_0_shadow_replay_eligibility.csv",[asdict(x) for x in elig])
    _write_csv(output_dir/"r46_0_candidate_replay_contract.csv",[asdict(x) for x in contracts])
    _write_csv(output_dir/"r46_0_review_gates.csv",[asdict(x) for x in gates])
    _write_csv(output_dir/"r46_0_blocker_matrix.csv",[asdict(x) for x in blockers])
    _write_json(output_dir/"edge_exit_candidate_hardening_shadow_replay_eligibility_report.json",report)
    _write_json(output_dir/"r46_0_manifest.json",{"version":VERSION,"risk_increase_allowed":False,"runtime_activation_allowed":False,"orders_allowed":False,"live_trading_allowed":False,"shadow_replay_eligible_count":eligible,"r46_0_passed":passed})
    _write_csv(output_dir/"r46_0_artifact_manifest.csv",[{"artifact_name":n,"created":True} for n in [
        "r46_0_hardened_live_feature_evidence.csv","r46_0_hardened_entry_candidates.csv","r46_0_hardened_exit_candidates.csv","r46_0_hardened_kelly_requalification.csv","r46_0_shadow_replay_eligibility.csv","r46_0_candidate_replay_contract.csv","r46_0_review_gates.csv","r46_0_blocker_matrix.csv","edge_exit_candidate_hardening_shadow_replay_eligibility_report.json","r46_0_manifest.json"]])
    if progress:
        for k in [
            "r46_0_status","r46_0_decision","version","source_r45_report_loaded","source_r45_passed","source_half_kelly_candidate_allowed_count",
            "source_next_edge_exit_remediation_required","allow_public_network","network_used","public_network_requests_executed","public_data_source",
            "warning_count","warning_summary","symbol_count","hardened_feature_row_count","hardened_entry_row_count","hardened_exit_row_count",
            "hardened_kelly_row_count","shadow_replay_eligibility_row_count","candidate_replay_contract_row_count","strict_entry_pass_count",
            "strict_exit_pass_count","kelly_requalified_count","expected_move_after_cost_pass_count","shadow_replay_eligible_count",
            "average_hardened_win_rate","average_hardened_avg_win_r","average_hardened_raw_kelly_fraction","average_hardened_half_kelly_fraction",
            "top_remaining_blocker","risk_increase_allowed_now","risk_percent_increase_recommended_now","half_kelly_runtime_activation_allowed_now",
            "shadow_replay_runtime_activation_allowed_now","review_gate_count","review_gate_pass_count","review_gate_fail_count","blocker_count",
            "active_blocker_count","edge_exit_candidate_hardening_created","entry_filter_hardening_created","exit_policy_hardening_created",
            "kelly_requalification_hardening_created","half_kelly_shadow_candidate_gate_created","shadow_replay_eligibility_created",
            "candidate_replay_contract_created","risk_increase_blocked_until_shadow_replay_passes","candidate_policy_runtime_activated",
            "capital_runtime_change_allowed","risk_percent_increase_applied","kelly_parameter_published","half_kelly_runtime_activated",
            "shadow_replay_runtime_activated","paper_runtime_only","public_live_data_evidence_only","shadow_validation_only","diagnostic_only",
            "private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed","real_credentials_loaded","api_key_required",
            "api_key_input_allowed","api_key_loaded","private_endpoint_used","signed_request_builder_created","signed_request_used","order_endpoint_used",
            "real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed","r46_0_passed",
            "critical_gate_fail_count","high_gate_fail_count","risk_final_authority","next_candidate_shadow_replay_allowed",
            "next_edge_exit_remediation_required","next_dynamic_sizing_runtime_activation_allowed","next_candidate_runtime_activation_allowed",
            "next_capital_runtime_change_allowed","next_risk_percent_increase_allowed","next_half_kelly_runtime_activation_allowed",
            "next_private_runtime_activation_allowed","next_real_credential_allowed","next_api_key_activation_allowed","next_private_endpoint_execution_allowed",
            "next_signed_request_execution_allowed","next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary"]:
            print(f"{k}={report[k]}")
        print(f"output_dir={output_dir}")
    return report

def run_default_edge_exit_candidate_hardening_shadow_replay_eligibility(output_dir=DEFAULT_OUTPUT_DIR, overwrite_output=False, progress=False):
    return run_edge_exit_candidate_hardening_shadow_replay_eligibility(output_dir=output_dir, overwrite_output=overwrite_output, progress=progress)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--r45-input-dir",default=str(DEFAULT_R45_INPUT_DIR)); p.add_argument("--output-dir",default=str(DEFAULT_OUTPUT_DIR))
    p.add_argument("--no-public-network",action="store_true"); p.add_argument("--overwrite-output",action="store_true"); p.add_argument("--progress",action="store_true")
    a=p.parse_args()
    run_edge_exit_candidate_hardening_shadow_replay_eligibility(a.r45_input_dir,a.output_dir,not a.no_public_network,a.overwrite_output,a.progress)
if __name__=="__main__": main()
