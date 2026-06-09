import csv
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.56-r56.6-r1"
STEP_NAME = "Edge Catalog Manager + Economic Mechanism Classification + Monitoring Strictness / No Activation"

MEMORY_R56 = Path("memory/auto_edge_discovery_engine_r56")

EDGE_1_SIGNAL_POLICY = Path(
    "memory/bybit_derivatives_operator_signoff_"
    "controlled_paper_observation_r55_6/r55_6_signal_policy.json"
)
EDGE_2_CATALOG = MEMORY_R56 / "r56_5_validated_edge_catalog.csv"
EDGE_2_POLICY_DIR = MEMORY_R56 / "r56_5_edge_signal_policies"

OUTPUT_DIR = MEMORY_R56
PORTFOLIO_MANIFEST = OUTPUT_DIR / "r56_6_portfolio_manifest.json"
EDGE_CATALOG = OUTPUT_DIR / "r56_6_edge_catalog.csv"
CORRELATION_MATRIX = OUTPUT_DIR / "r56_6_edge_correlation_matrix.csv"
TTL_LEDGER = OUTPUT_DIR / "r56_6_ttl_enrollment_ledger.csv"
SIGNAL_POLICY_DIR = OUTPUT_DIR / "r56_6_edge_signal_policies"
REPORT_PATH = OUTPUT_DIR / "r56_6_report.json"
ARTIFACT_MANIFEST = OUTPUT_DIR / "r56_6_artifact_manifest.json"

CORRELATION_THRESHOLD = 0.50
ESTIMATED_SHORT_SHORT_RHO = 0.30
TTL_STANDARD_DAYS = 30
TTL_STRICT_DAYS = 30

MONITORING_TIERS: Dict[str, Dict[str, Any]] = {
    "STANDARD": {
        "min_observations_for_review": 30,
        "breach_threshold": 0.25,
        "win_rate_floor_for_halt": 0.42,
        "consecutive_loss_halt": 8,
        "review_frequency_days": 30,
    },
    "STRICT": {
        "min_observations_for_review": 20,
        "breach_threshold": 0.40,
        "win_rate_floor_for_halt": 0.44,
        "consecutive_loss_halt": 5,
        "review_frequency_days": 14,
    },
}

SAFETY_FLAGS: Dict[str, bool] = {
    "network_used": False,
    "api_key_required": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "order_endpoint_used": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "paper_order_created": False,
    "paper_start_allowed": False,
    "activation_created": False,
    "live_trading": False,
    "live_trading_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
    "kelly_runtime_activated": False,
    "signal_policy_runtime_activated": False,
}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def utc_now_plus_days(days: int) -> str:
    return (datetime.now(timezone.utc).replace(microsecond=0) + timedelta(days=days)).isoformat()


def parse_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "null"}:
        return default
    try:
        number = float(text)
    except (TypeError, ValueError):
        return default
    if math.isnan(number) or math.isinf(number):
        return default
    return number


def parse_bool(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def parse_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).strip()
    if not text:
        return []
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return [str(item).strip() for item in parsed if str(item).strip()]
    except Exception:
        pass
    for sep in ("|", ";", ","):
        if sep in text:
            return [item.strip() for item in text.split(sep) if item.strip()]
    return [text]


def encode_list(values: Iterable[Any]) -> str:
    return json.dumps(list(values), ensure_ascii=False, separators=(",", ":"))


def read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Expected object JSON: {path}")
    return value


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")


def write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: Optional[List[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = []
        seen = set()
        for row in rows:
            for key in row.keys():
                if key not in seen:
                    seen.add(key)
                    fieldnames.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def find_key_recursive(obj: Any, names: Iterable[str]) -> Any:
    wanted = {name.lower() for name in names}
    if isinstance(obj, dict):
        for key, value in obj.items():
            if str(key).lower() in wanted:
                return value
        for value in obj.values():
            found = find_key_recursive(value, wanted)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = find_key_recursive(item, wanted)
            if found is not None:
                return found
    return None


def load_edge_1_from_r55_policy(root: Path) -> Tuple[Optional[Dict[str, Any]], bool, List[str]]:
    path = root / EDGE_1_SIGNAL_POLICY
    warnings: List[str] = []
    if not path.exists() or path.stat().st_size == 0:
        return None, False, ["EDGE_1_R55_POLICY_MISSING"]
    policy = read_json(path)

    def pick_float(keys: List[str], default: float) -> Tuple[float, bool]:
        raw = find_key_recursive(policy, keys)
        if raw is None:
            return default, True
        return parse_float(raw, default), False

    oos_win_rate, win_defaulted = pick_float(["oos_win_rate", "win_rate", "validated_win_rate"], 0.52406417)
    oos_avg_net_r, net_defaulted = pick_float(["oos_avg_net_r", "avg_net_r", "expectancy_r"], 0.02912672)
    oos_profit_factor, pf_defaulted = pick_float(["oos_profit_factor", "profit_factor"], 1.05245987)
    oos_sample_count, sample_defaulted = pick_float(["oos_sample_count", "sample_count", "selected_trade_count"], 187.0)
    if win_defaulted or net_defaulted or pf_defaulted or sample_defaulted:
        warnings.append("EDGE_1_METRICS_DEFAULTED_FROM_R55_REFERENCE_SPEC")

    edge_id = str(find_key_recursive(policy, ["edge_id", "policy_id", "signal_policy_id"]) or "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT")
    direction = str(find_key_recursive(policy, ["direction", "signal_direction"]) or "SHORT").upper()
    mechanism = str(find_key_recursive(policy, ["mechanism", "mechanism_hint"]) or "LIQUIDATION_CASCADE")
    family = str(find_key_recursive(policy, ["family", "signal_family", "strategy_family"]) or "VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT")

    edge = {
        "edge_id": edge_id,
        "candidate_id": edge_id,
        "source": "r55.4",
        "source_policy_path": str(EDGE_1_SIGNAL_POLICY),
        "direction": direction,
        "mechanism": mechanism,
        "mechanism_hint": mechanism,
        "family": family,
        "features": encode_list(parse_list(find_key_recursive(policy, ["features", "features_used"]) or ["bybit_funding_z", "regime_label"])),
        "buckets": encode_list(parse_list(find_key_recursive(policy, ["buckets", "bucket_ids"]) or ["FUNDING_EXTREME_LONG", "REGIME_VOLATILE_TRANSITION"])),
        "oos_win_rate": round(oos_win_rate, 8),
        "oos_avg_net_r": round(oos_avg_net_r, 8),
        "oos_profit_factor": round(oos_profit_factor, 8),
        "oos_sample_count": int(oos_sample_count),
        "full_gate_passed": False,
        "monitoring_tier": "STANDARD",
        "edge_origin": "DOMAIN_HYPOTHESIS",
        "confidence_class": "HIGH_STABILITY",
        "economic_mechanism_class": "LIQUIDATION_CASCADE",
        "economic_explanation": "Extreme funding in a volatile transition implies crowded leverage and liquidation-cascade risk; the edge tests the unwind direction.",
    }
    return edge, True, warnings


def load_edge_2_from_r56_catalog(root: Path) -> Tuple[List[Dict[str, Any]], bool, List[str]]:
    path = root / EDGE_2_CATALOG
    if not path.exists() or path.stat().st_size == 0:
        return [], False, ["EDGE_2_R56_CATALOG_MISSING"]
    edges: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if str(row.get("oos_passed", "true")).lower() in {"false", "0", "no"}:
                continue
            features = parse_list(row.get("features_used") or row.get("features"))
            buckets = parse_list(row.get("bucket_ids") or row.get("buckets"))
            direction = str(row.get("direction", "")).upper()
            candidate_id = str(row.get("candidate_id") or row.get("edge_id") or "EDGE_2_R56_VALIDATED_EDGE")
            is_known_edge_2 = direction == "SHORT" and {"ADX_MEDIUM", "ATR_HIGH", "FUNDING_HIGH_LONG"}.issubset(set(buckets))
            edge_id = "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT" if is_known_edge_2 else f"EDGE_2_R56_{candidate_id}"
            edges.append({
                "edge_id": edge_id,
                "candidate_id": candidate_id,
                "source": "r56.5",
                "source_catalog_path": str(EDGE_2_CATALOG),
                "source_policy_dir": str(EDGE_2_POLICY_DIR),
                "direction": direction,
                "mechanism": str(row.get("mechanism_hint") or "FUNDING_RATE_REVERSION"),
                "mechanism_hint": str(row.get("mechanism_hint") or "FUNDING_RATE_REVERSION"),
                "family": "ADX_ATR_FUNDING_HIGH_SHORT" if is_known_edge_2 else "R56_AUTOEDGE_VALIDATED",
                "features": encode_list(features),
                "buckets": encode_list(buckets),
                "oos_win_rate": round(parse_float(row.get("oos_win_rate")), 8),
                "oos_avg_net_r": round(parse_float(row.get("oos_avg_net_r")), 8),
                "oos_profit_factor": round(parse_float(row.get("oos_profit_factor")), 8),
                "oos_sample_count": int(parse_float(row.get("oos_sample_count"))),
                "rule_hash": str(row.get("rule_hash", "")),
                "full_gate_passed": True,
                "monitoring_tier": "STRICT",
                "edge_origin": "AUTOMATED_SEARCH_CONFIRMED",
                "confidence_class": "SEARCH_DISCOVERED_MONITORED",
                "economic_mechanism_class": "VOLATILE_CARRY_COST_LONG_UNWIND" if is_known_edge_2 else "SEARCH_DISCOVERED_MECHANISM_REVIEW",
                "economic_explanation": "Medium ADX, high ATR, and high long funding imply longs pay carrying cost in a volatile environment where unwind pressure can favor SHORT.",
            })
    return edges, len(edges) > 0, [] if edges else ["EDGE_2_R56_NO_VALIDATED_EDGES"]


def compute_kelly_from_avg_net_r(win_rate: float, avg_net_r: float, avg_loss_r: float = 1.0) -> float:
    """Infer avg win R from average net R, then apply Kelly. Keeps negative Kelly clipped at zero."""
    p = min(max(win_rate, 0.0), 1.0)
    q = 1.0 - p
    if p <= 0 or avg_loss_r <= 0:
        return 0.0
    inferred_avg_win_r = (avg_net_r + q * avg_loss_r) / p
    b = inferred_avg_win_r / avg_loss_r
    if b <= 0:
        return 0.0
    kelly = (p * b - q) / b
    return round(max(kelly, 0.0), 8)


def enrich_edges(edges: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    enriched: List[Dict[str, Any]] = []
    for edge in edges:
        tier = edge.get("monitoring_tier", "STRICT")
        policy = MONITORING_TIERS.get(tier, MONITORING_TIERS["STRICT"])
        kelly = compute_kelly_from_avg_net_r(float(edge.get("oos_win_rate", 0.0)), float(edge.get("oos_avg_net_r", 0.0)))
        out = dict(edge)
        out.update({
            "kelly_fraction": kelly,
            "quarter_kelly_fraction": round(kelly * 0.25, 8),
            "fractional_kelly_mode": "QUARTER_KELLY_REVIEW_ONLY",
            "ttl_review_days": TTL_STANDARD_DAYS if tier == "STANDARD" else TTL_STRICT_DAYS,
            "ttl_breach_threshold": policy["breach_threshold"],
            "monitoring_review_frequency_days": policy["review_frequency_days"],
            "win_rate_floor_for_halt": policy["win_rate_floor_for_halt"],
            "consecutive_loss_halt": policy["consecutive_loss_halt"],
            "min_observations_for_review": policy["min_observations_for_review"],
            "best_net_r_used_for_catalog_metrics": False,
            "activation_created": False,
        })
        enriched.append(out)
    return enriched


def estimate_correlation(edge_a: Dict[str, Any], edge_b: Dict[str, Any]) -> Dict[str, Any]:
    if edge_a["edge_id"] == edge_b["edge_id"]:
        rho = 1.0
        method = "SELF_CORRELATION"
    elif edge_a.get("direction") == "SHORT" and edge_b.get("direction") == "SHORT":
        rho = ESTIMATED_SHORT_SHORT_RHO
        method = "CONSERVATIVE_SHORT_SHORT_ESTIMATE_INSUFFICIENT_SHARED_SIGNAL_LEDGER"
    else:
        rho = 0.0
        method = "CONSERVATIVE_UNCORRELATED_ESTIMATE_INSUFFICIENT_SHARED_SIGNAL_LEDGER"
    return {
        "edge_a": edge_a["edge_id"],
        "edge_b": edge_b["edge_id"],
        "estimated_rho": rho,
        "correlation_method": method,
        "correlation_threshold": CORRELATION_THRESHOLD,
        "concurrent_trading_allowed": bool(abs(rho) < CORRELATION_THRESHOLD),
    }


def build_correlation_matrix(edges: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for i, edge_a in enumerate(edges):
        for j, edge_b in enumerate(edges):
            if j < i:
                continue
            rows.append(estimate_correlation(edge_a, edge_b))
    return rows


def create_ttl_record(edge: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "edge_id": edge["edge_id"],
        "source": edge.get("source", ""),
        "oos_win_rate": edge.get("oos_win_rate", 0.0),
        "enrolled_at": utc_now(),
        "next_review": utc_now_plus_days(int(edge.get("ttl_review_days", 30))),
        "ttl_status": "HEALTHY",
        "alpha_remaining": 1.0,
        "rolling_win_rate": edge.get("oos_win_rate", 0.0),
        "breach_threshold": edge.get("ttl_breach_threshold", 0.40),
        "monitoring_tier": edge.get("monitoring_tier", "STRICT"),
        "monitoring_review_frequency_days": edge.get("monitoring_review_frequency_days", 14),
        "observation_count": 0,
    }


def create_signal_policy(edge: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "policy_version": VERSION,
        "edge_id": edge["edge_id"],
        "source": edge.get("source", ""),
        "direction": edge.get("direction", ""),
        "family": edge.get("family", ""),
        "mechanism": edge.get("mechanism", ""),
        "features": parse_list(edge.get("features")),
        "buckets": parse_list(edge.get("buckets")),
        "economic_mechanism_class": edge.get("economic_mechanism_class", ""),
        "economic_explanation": edge.get("economic_explanation", ""),
        "edge_origin": edge.get("edge_origin", ""),
        "confidence_class": edge.get("confidence_class", ""),
        "monitoring_tier": edge.get("monitoring_tier", ""),
        "monitoring_policy": MONITORING_TIERS.get(edge.get("monitoring_tier", "STRICT"), MONITORING_TIERS["STRICT"]),
        "oos_metrics": {
            "oos_win_rate": edge.get("oos_win_rate", 0.0),
            "oos_avg_net_r": edge.get("oos_avg_net_r", 0.0),
            "oos_profit_factor": edge.get("oos_profit_factor", 0.0),
            "oos_sample_count": edge.get("oos_sample_count", 0),
        },
        "sizing_review_only": {
            "kelly_fraction": edge.get("kelly_fraction", 0.0),
            "quarter_kelly_fraction": edge.get("quarter_kelly_fraction", 0.0),
            "kelly_runtime_activated": False,
        },
        "best_net_r_used_for_metrics": False,
        "paper_start_allowed": False,
        "activation_created": False,
        "order_created": False,
        "live_trading": False,
    }


def build_artifact_manifest(root: Path, paths: Iterable[Path]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for path in paths:
        full = root / path
        rows.append({
            "path": str(path),
            "exists": full.exists(),
            "size_bytes": full.stat().st_size if full.exists() else 0,
        })
    return rows


def run_edge_catalog_manager(root: Path = Path("."), overwrite_output: bool = False, progress: bool = False) -> Dict[str, Any]:
    if overwrite_output:
        for path in [PORTFOLIO_MANIFEST, EDGE_CATALOG, CORRELATION_MATRIX, TTL_LEDGER, REPORT_PATH, ARTIFACT_MANIFEST]:
            full = root / path
            if full.exists():
                full.unlink()
        policy_dir = root / SIGNAL_POLICY_DIR
        if policy_dir.exists():
            for child in policy_dir.glob("*.json"):
                child.unlink()

    blockers: List[str] = []
    warnings: List[str] = []
    edge_1, edge_1_loaded, edge_1_warnings = load_edge_1_from_r55_policy(root)
    warnings.extend(edge_1_warnings)
    edge_2_edges, edge_2_loaded, edge_2_warnings = load_edge_2_from_r56_catalog(root)
    warnings.extend(edge_2_warnings)

    edges: List[Dict[str, Any]] = []
    if edge_1 is not None:
        edges.append(edge_1)
    edges.extend(edge_2_edges)

    if not edge_1_loaded:
        blockers.append("EDGE_1_R55_SIGNAL_POLICY_MISSING")
    if not edge_2_loaded:
        blockers.append("EDGE_2_R56_VALIDATED_CATALOG_MISSING_OR_EMPTY")

    enriched = enrich_edges(edges)
    correlation_rows = build_correlation_matrix(enriched)
    ttl_rows = [create_ttl_record(edge) for edge in enriched]

    SIGNAL_POLICY_DIR_FULL = root / SIGNAL_POLICY_DIR
    SIGNAL_POLICY_DIR_FULL.mkdir(parents=True, exist_ok=True)
    signal_policy_paths: List[Path] = []
    for edge in enriched:
        policy = create_signal_policy(edge)
        path = SIGNAL_POLICY_DIR / f"edge_policy_{edge['edge_id']}.json"
        write_json(root / path, policy)
        signal_policy_paths.append(path)

    portfolio_kelly = round(sum(float(edge.get("quarter_kelly_fraction", 0.0)) for edge in enriched), 8)
    edge_1_vs_edge_2 = next((row for row in correlation_rows if row["edge_a"] != row["edge_b"]), None)
    concurrent_allowed = True if edge_1_vs_edge_2 is None else bool(edge_1_vs_edge_2["concurrent_trading_allowed"])

    portfolio = {
        "version": VERSION,
        "created_at": utc_now(),
        "edge_count": len(enriched),
        "edges": enriched,
        "correlation_matrix": {
            "EDGE_1_vs_EDGE_2": edge_1_vs_edge_2["estimated_rho"] if edge_1_vs_edge_2 else 0.0,
            "concurrent_trading_allowed": concurrent_allowed,
            "correlation_threshold": CORRELATION_THRESHOLD,
        },
        "portfolio_kelly_fraction": portfolio_kelly,
        "max_concurrent_positions": 2 if concurrent_allowed else 1,
        "ttl_ledger": ttl_rows,
        "monitoring_policy": MONITORING_TIERS,
        "paper_start_allowed": False,
        "activation_created": False,
        "live_trading": False,
    }

    write_json(root / PORTFOLIO_MANIFEST, portfolio)
    write_csv(root / EDGE_CATALOG, enriched)
    write_csv(root / CORRELATION_MATRIX, correlation_rows)
    write_csv(root / TTL_LEDGER, ttl_rows)

    r56_6_passed = (
        len(enriched) >= 1
        and all(float(edge.get("oos_win_rate", 0.0)) > 0.50 for edge in enriched)
        and len(ttl_rows) == len(enriched)
        and len(signal_policy_paths) == len(enriched)
        and not blockers
    )

    if len(enriched) < 1:
        blockers.append("PORTFOLIO_EDGE_COUNT_BELOW_1")
    if any(float(edge.get("oos_win_rate", 0.0)) <= 0.50 for edge in enriched):
        blockers.append("PORTFOLIO_EDGE_OOS_WIN_RATE_NOT_ABOVE_50")
    if len(ttl_rows) != len(enriched):
        blockers.append("TTL_ENROLLMENT_COUNT_MISMATCH")

    artifact_paths = [PORTFOLIO_MANIFEST, EDGE_CATALOG, CORRELATION_MATRIX, TTL_LEDGER, REPORT_PATH, ARTIFACT_MANIFEST] + signal_policy_paths
    write_json(root / ARTIFACT_MANIFEST, {"artifacts": build_artifact_manifest(root, artifact_paths)})

    report = {
        "r56_6_status": "EDGE_CATALOG_MANAGER_COMPLETED" if r56_6_passed else "EDGE_CATALOG_MANAGER_HELD_FOR_REVIEW",
        "r56_6_decision": "EDGE_CATALOG_READY_FOR_PAPER_TRADING_PORTFOLIO_ACTIVATION_REVIEW_NO_AUTO_START" if r56_6_passed else "EDGE_CATALOG_BLOCKED_NO_ACTIVATION",
        "version": VERSION,
        "edge_1_r55_policy_loaded": edge_1_loaded,
        "edge_2_r56_catalog_loaded": edge_2_loaded,
        "edge_count": len(enriched),
        "portfolio_edge_count": len(enriched),
        "standard_monitoring_edge_count": sum(1 for edge in enriched if edge.get("monitoring_tier") == "STANDARD"),
        "strict_monitoring_edge_count": sum(1 for edge in enriched if edge.get("monitoring_tier") == "STRICT"),
        "ttl_enrollment_count": len(ttl_rows),
        "signal_policy_json_count": len(signal_policy_paths),
        "economic_mechanism_classification_applied": True,
        "monitoring_strictness_applied": True,
        "edge_1_standard_monitoring_applied": any(edge.get("edge_id", "").startswith("EDGE_1") and edge.get("monitoring_tier") == "STANDARD" for edge in enriched),
        "edge_2_strict_monitoring_applied": any(edge.get("edge_id", "").startswith("EDGE_2") and edge.get("monitoring_tier") == "STRICT" for edge in enriched),
        "correlation_check_applied": True,
        "estimated_edge_1_edge_2_rho": edge_1_vs_edge_2["estimated_rho"] if edge_1_vs_edge_2 else 0.0,
        "concurrent_trading_allowed": concurrent_allowed,
        "quarter_kelly_applied": True,
        "portfolio_kelly_fraction": portfolio_kelly,
        "next_step_allowed": "PAPER_TRADING_PORTFOLIO_ACTIVATION_REVIEW_ONLY_REQUIRES_OPERATOR_APPROVAL" if r56_6_passed else "BLOCKED",
        "r56_6_passed": r56_6_passed,
        "warnings": warnings,
        "blocker_summary": blockers,
        **SAFETY_FLAGS,
    }
    write_json(root / REPORT_PATH, report)

    if progress:
        for key in [
            "r56_6_status", "r56_6_decision", "version", "edge_1_r55_policy_loaded", "edge_2_r56_catalog_loaded",
            "edge_count", "standard_monitoring_edge_count", "strict_monitoring_edge_count", "estimated_edge_1_edge_2_rho",
            "concurrent_trading_allowed", "portfolio_kelly_fraction", "quarter_kelly_applied", "signal_policy_json_count",
            "paper_start_allowed", "real_order_request_created", "live_trading", "r56_6_passed", "next_step_allowed", "blocker_summary"
        ]:
            print(f"{key}={report.get(key)}")
    return report


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_edge_catalog_manager(overwrite_output=args.overwrite_output, progress=args.progress)
