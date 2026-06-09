
from __future__ import annotations

"""
r60.0 — Institutional Runner v2 Clean Foundation + r59 Runtime Deprecation

Purpose:
- Deprecate r59 runtime as an official execution/observation runner.
- Start r60 Institutional Portfolio Observation Runner v2 as a clean independent foundation.
- Preserve r59 artifacts as read-only reference only.
- Establish the seven-layer institutional runner contract.
- Keep strict public-paper boundaries.

This step does NOT:
- Start a runner.
- Open paper positions.
- Create paper orders.
- Use private endpoints.
- Use signed requests.
- Use API keys.
- Create real orders.
- Enable live trading.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.60-r60.0"
STEP_NAME = "Institutional Runner v2 Clean Foundation + r59 Runtime Deprecation"

R60_ROOT = Path("memory/institutional_runner_v2")
CONTRACT_PATH = R60_ROOT / "r60_0_institutional_runner_v2_contract.json"
LAYER_MAP_PATH = R60_ROOT / "r60_0_layer_map.json"
R59_DEPRECATION_PATH = R60_ROOT / "r60_0_r59_runtime_deprecation_manifest.json"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_0_source_of_truth.json"

DEPRECATED_R59_RUNTIME_MODULE = "data.regime_gated_runner_v2_r59_0_r5"
DEPRECATED_R59_RUNTIME_FILE = "data/regime_gated_runner_v2_r59_0_r5.py"

REFERENCE_ONLY_R59_ARTIFACTS = [
    "memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/r59_0_regime_evidence_latest.json",
    "memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/r59_0_regime_bridge_latest.json",
    "memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/r59_0_bull_entry_timing_latest.json",
    "memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/r59_0_r4_edge_permission_ledger.csv",
    "memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/r59_0_r4_portfolio_pnl_timeseries.csv",
    "memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/latest_runtime_status.json",
]

EDGE_CATALOG_REFERENCE = [
    {
        "edge_id": "Edge #1",
        "edge_name": "TREND_BULL_LONG_PUBLIC_OBSERVATION",
        "edge_type": "TREND_BULL_LONG",
        "symbol": "BTCUSDT",
        "direction": "LONG",
        "r60_status": "REFERENCE_SEED_ONLY_NOT_ACTIVATED",
    },
    {
        "edge_id": "Edge #1",
        "edge_name": "TREND_BULL_LONG_PUBLIC_OBSERVATION",
        "edge_type": "TREND_BULL_LONG",
        "symbol": "BNBUSDT",
        "direction": "LONG",
        "r60_status": "REFERENCE_SEED_ONLY_NOT_ACTIVATED",
    },
    {
        "edge_id": "Edge #2",
        "edge_name": "FUNDING_UNWIND_SHORT_PUBLIC_OBSERVATION",
        "edge_type": "FUNDING_SHORT",
        "symbol": "ETHUSDT",
        "direction": "SHORT",
        "r60_status": "REFERENCE_SEED_ONLY_NOT_ACTIVATED",
    },
    {
        "edge_id": "Edge #3",
        "edge_name": "VOLATILITY_PULLBACK_LONG_PUBLIC_OBSERVATION",
        "edge_type": "VOLATILITY_PULLBACK",
        "symbol": "SOLUSDT",
        "direction": "LONG",
        "r60_status": "REFERENCE_SEED_ONLY_NOT_ACTIVATED",
    },
]

COST_ASSUMPTION_REFERENCE = {
    "fee_bps_round_trip": 7.0,
    "spread_bps_round_trip": 2.0,
    "slippage_bps_round_trip": 2.0,
    "total_cost_bps_round_trip": 11.0,
    "source": "r59 reference assumption only",
}

R60_LAYERS = [
    {
        "layer": 1,
        "name": "Market Data Engine v2",
        "purpose": "Multi-timeframe public market snapshot, book data, recent trade pressure, freshness checks.",
        "planned_step": "r60.1",
        "status": "PLANNED_NOT_IMPLEMENTED_IN_R60_0",
    },
    {
        "layer": 2,
        "name": "Regime Classifier v2",
        "purpose": "Multi-timeframe resolved_regime, confidence, reason codes, stability and flip diagnostics.",
        "planned_step": "r60.2",
        "status": "PLANNED_NOT_IMPLEMENTED_IN_R60_0",
    },
    {
        "layer": 3,
        "name": "Signal Generator v2",
        "purpose": "Per-edge signal scores using RSI/MACD/Bollinger/relative strength/book/taker inputs.",
        "planned_step": "r60.3",
        "status": "PLANNED_NOT_IMPLEMENTED_IN_R60_0",
    },
    {
        "layer": 4,
        "name": "Entry Quality Gate v2",
        "purpose": "Signal quality, spread, anti-chasing, book confirmation, liquidity, cost/reward approval.",
        "planned_step": "r60.4",
        "status": "PLANNED_NOT_IMPLEMENTED_IN_R60_0",
    },
    {
        "layer": 5,
        "name": "Portfolio Risk Manager v2",
        "purpose": "Correlation guard, exposure, budget allocation, portfolio heat, loss cooldown.",
        "planned_step": "r60.5",
        "status": "PLANNED_NOT_IMPLEMENTED_IN_R60_0",
    },
    {
        "layer": 6,
        "name": "Position Manager v2",
        "purpose": "ATR stop, TP1/TP2 paper lifecycle, HWM trailing, early adverse exit, profit lock.",
        "planned_step": "r60.6",
        "status": "PLANNED_NOT_IMPLEMENTED_IN_R60_0",
    },
    {
        "layer": 7,
        "name": "Execution Cycle v2",
        "purpose": "Public-paper dry cycle and later controlled paper observation cycle; no real orders.",
        "planned_step": "r60.7+",
        "status": "PLANNED_NOT_IMPLEMENTED_IN_R60_0",
    },
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def governance_locks() -> Dict[str, object]:
    return {
        "public_data_only": True,
        "paper_only": True,
        "api_key_required": False,
        "api_key_used": False,
        "real_credentials_loaded": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "withdrawal_endpoint_used": False,
        "paper_order_request_created": False,
        "paper_position_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "budget_expansion_allowed_now": False,
        "leverage_enabled": False,
        "runtime_publish_allowed": False,
        "runner_execution_started": False,
        "paper_runtime_started": False,
        "r59_runtime_start_allowed": False,
        "r60_runtime_start_allowed": False,
    }


def build_contract() -> Dict[str, object]:
    locks = governance_locks()
    return {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "contract_status": "INSTITUTIONAL_RUNNER_V2_CLEAN_FOUNDATION_CREATED",
        "contract_decision": "R60_FOUNDATION_READY_FOR_MARKET_DATA_ENGINE_V2_NO_RUNTIME_START",
        "architecture": "SEVEN_LAYER_INSTITUTIONAL_PORTFOLIO_OBSERVATION_RUNNER_V2",
        "r59_runtime_deprecated": True,
        "r59_runtime_deprecated_module": DEPRECATED_R59_RUNTIME_MODULE,
        "r59_runtime_deprecated_file": DEPRECATED_R59_RUNTIME_FILE,
        "r59_runtime_reference_only": True,
        "r59_runtime_patch_allowed": False,
        "r59_24h_run_allowed": False,
        "r59_runner_delete_now": False,
        "r59_runner_reason_not_deleted": "PRESERVE_REFERENCE_ARTIFACTS_AND_TEST_COMPATIBILITY",
        "r60_clean_independent_runtime_required": True,
        "r60_may_read_r59_reference_artifacts": True,
        "r60_may_import_or_execute_r59_runner": False,
        "r60_may_call_r59_runner_module": False,
        "r60_dashboard_compatibility_required": True,
        "edge_catalog_reference": EDGE_CATALOG_REFERENCE,
        "cost_assumption_reference": COST_ASSUMPTION_REFERENCE,
        "runner_v2_layers": R60_LAYERS,
        "next_step_allowed": "r60.1_MARKET_DATA_ENGINE_V2_PUBLIC_SNAPSHOT_ONLY",
        "blocker_summary": [],
        "r60_0_passed": True,
        **locks,
    }


def build_layer_map() -> Dict[str, object]:
    return {
        "step_name": "r60.0 Institutional Runner v2 Layer Map",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "layer_count": len(R60_LAYERS),
        "layers": R60_LAYERS,
        "integration_order": [
            "r60.1 Market Data Engine v2",
            "r60.2 Multi-Timeframe Regime Classifier v2",
            "r60.3 Signal Generator v2",
            "r60.4 Entry Quality Gate v2",
            "r60.5 Portfolio Risk Manager v2",
            "r60.6 Position Manager v2",
            "r60.7 Dry Cycle Integration",
            "r60.8 5-Cycle Paper Smoke",
            "r60.9 30-Cycle Observation",
            "r60.10 3H/6H Observation",
            "r60.11 24H Observation",
        ],
        "r60_0_passed": True,
    }


def build_r59_deprecation_manifest() -> Dict[str, object]:
    return {
        "step_name": "r59 Runtime Deprecation Manifest",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "deprecated_runtime_module": DEPRECATED_R59_RUNTIME_MODULE,
        "deprecated_runtime_file": DEPRECATED_R59_RUNTIME_FILE,
        "deprecation_status": "DEPRECATED_REFERENCE_ONLY",
        "official_runtime_role": "NONE",
        "reference_role": "READ_ONLY_HISTORICAL_DIAGNOSTIC_REFERENCE",
        "do_not_run_as_official_runner": True,
        "do_not_patch_for_strategy_logic": True,
        "do_not_start_24h_observation": True,
        "do_not_add_new_edges": True,
        "allowed_reference_artifacts": REFERENCE_ONLY_R59_ARTIFACTS,
        "r60_replacement_path": "memory/institutional_runner_v2",
        "r60_0_passed": True,
        **governance_locks(),
    }


def build_source_of_truth() -> Dict[str, object]:
    return {
        "step_name": "r60.0 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "FOUNDATION_ONLY_NOT_STARTED",
        "deprecated_runtime_family": "r59",
        "deprecated_runtime_status": "REFERENCE_ONLY",
        "next_implementation_step": "r60.1 Market Data Engine v2 / Multi-Timeframe Public Snapshot",
        "source_of_truth_rules": [
            "r60 runner must not import r59 runner module.",
            "r60 runner may read r59 edge catalog lessons as reference only.",
            "r60 runner must maintain public-paper boundaries.",
            "r60 runner must write dashboard-compatible artifacts.",
            "r60.0 does not start observation runtime.",
            "r60.0 does not open paper positions.",
            "r60.0 does not create any order request.",
        ],
        "r60_0_passed": True,
        **governance_locks(),
    }


def write_json(path: Path, payload: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def run_foundation(overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    contract = build_contract()
    layer_map = build_layer_map()
    deprecation = build_r59_deprecation_manifest()
    source_of_truth = build_source_of_truth()

    outputs = {
        CONTRACT_PATH: contract,
        LAYER_MAP_PATH: layer_map,
        R59_DEPRECATION_PATH: deprecation,
        SOURCE_OF_TRUTH_PATH: source_of_truth,
    }
    for path, payload in outputs.items():
        if path.exists() and not overwrite:
            # Still rewrite r60.0 because it is a deterministic foundation refresh, but keep the flag visible.
            payload["existing_file_refreshed_without_runtime_start"] = True
        write_json(path, payload)

    report = {
        "r60_0_status": "INSTITUTIONAL_RUNNER_V2_CLEAN_FOUNDATION_COMPLETED",
        "r60_0_decision": "R60_FOUNDATION_READY_FOR_R60_1_MARKET_DATA_ENGINE_V2_NO_RUNTIME_START",
        "version": VERSION,
        "contract_created": CONTRACT_PATH.exists(),
        "layer_map_created": LAYER_MAP_PATH.exists(),
        "r59_deprecation_manifest_created": R59_DEPRECATION_PATH.exists(),
        "source_of_truth_created": SOURCE_OF_TRUTH_PATH.exists(),
        "r59_runtime_deprecated": True,
        "r59_runtime_reference_only": True,
        "r59_runtime_patch_allowed": False,
        "r59_24h_run_allowed": False,
        "r60_clean_independent_runtime_required": True,
        "runner_v2_layer_count": len(R60_LAYERS),
        "next_step_allowed": "r60.1_MARKET_DATA_ENGINE_V2_PUBLIC_SNAPSHOT_ONLY",
        "blocker_summary": [],
        "r60_0_passed": True,
        **governance_locks(),
    }

    if progress:
        print(f"r60.0 contract_created={report['contract_created']}")
        print(f"r60.0 r59_runtime_deprecated={report['r59_runtime_deprecated']}")
        print(f"r60.0 runner_v2_layer_count={report['runner_v2_layer_count']}")
        print(f"r60.0 next_step_allowed={report['next_step_allowed']}")

    return report


def main(argv=None) -> int:
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    report = run_foundation(overwrite=args.overwrite, progress=args.progress)

    for key in [
        "r60_0_status",
        "r60_0_decision",
        "version",
        "contract_created",
        "layer_map_created",
        "r59_deprecation_manifest_created",
        "source_of_truth_created",
        "r59_runtime_deprecated",
        "r59_runtime_reference_only",
        "r59_runtime_patch_allowed",
        "r59_24h_run_allowed",
        "r60_clean_independent_runtime_required",
        "runner_v2_layer_count",
        "paper_runtime_started",
        "runner_execution_started",
        "paper_position_created",
        "paper_order_request_created",
        "real_order_request_created",
        "real_order_submitted",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "live_trading",
        "r60_0_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={report[key]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
