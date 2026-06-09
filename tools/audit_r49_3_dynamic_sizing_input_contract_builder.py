"""Static audit for AlSultanBot r49.3 Dynamic Sizing Input Contract Builder."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    ROOT / "research" / "dynamic_sizing_input_contract_builder_r49.py",
    ROOT / "data" / "dynamic_sizing_input_contract_builder_r49.py",
    ROOT / "tests" / "test_dynamic_sizing_input_contract_builder_r49.py",
    ROOT / "docs" / "R49_3_DYNAMIC_SIZING_INPUT_CONTRACT_BUILDER.md",
    ROOT / "README_R49_3_DYNAMIC_SIZING_INPUT_CONTRACT_BUILDER.txt",
]
REQUIRED_MARKERS = {
    "frozen dataclass immutable compiler": "@dataclass(frozen=True)",
    "SizingInputContract_v1": "SizingInputContract_v1",
    "cryptographic seal": "seal_hash_sha256",
    "source hashes": "source_hashes",
    "Super-State Aggregator": "super_state_aggregator_created",
    "Latency Sync Guard": "latency_sync_guard_created",
    "Absolute Risk Capacity": "available_risk_capacity_usd",
    "Input Quality Ratio": "input_quality_ratio",
    "Timestamp Coherence": "delta_t_sync_ms",
    "No Proxy Pass": "NO_PROXY_PASS",
    "dynamic sizing input artifact": "r49_dynamic_sizing_input.csv",
    "alpha trigger required": "r49_alpha_trigger_snapshot.csv",
    "portfolio state required": "r49_portfolio_state.csv",
    "L2 OFI required": "r49_l2_ofi_liquidity_snapshot.csv",
    "TCA required": "r49_tca_cost_model.csv",
    "NATR candidate required": "r48_9_r9_r1_extended_information_bar_geometry_candidates.csv",
    "no orders": "paper_order_created",
    "no runtime publish": "runtime_parameters_published",
}
FORBIDDEN_MARKERS = [
    "/api/v3/order",
    "/sapi/",
    "apiKey",
    "secretKey",
    "create_order(",
    "new_order(",
    "requests.post",
]


def main() -> int:
    failures = []
    for path in REQUIRED_FILES:
        if not path.exists():
            failures.append(f"missing file: {path.relative_to(ROOT)}")
    combined = "\n".join(path.read_text(encoding="utf-8") for path in REQUIRED_FILES if path.exists())
    for name, marker in REQUIRED_MARKERS.items():
        if marker not in combined:
            failures.append(f"missing marker: {name} :: {marker}")
    for marker in FORBIDDEN_MARKERS:
        if marker in combined:
            failures.append(f"forbidden marker present: {marker}")
    pass_count = len(REQUIRED_FILES) + len(REQUIRED_MARKERS) + len(FORBIDDEN_MARKERS) - len(failures)
    print(f"r49_3_dynamic_sizing_input_contract_audit_status={'PASS' if not failures else 'FAIL'}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
