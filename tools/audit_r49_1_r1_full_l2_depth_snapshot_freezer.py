from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/full_l2_depth_snapshot_freezer_r49_r1.py",
    "data/full_l2_depth_snapshot_freezer_r49_r1.py",
    "tests/test_full_l2_depth_snapshot_freezer_r49_r1.py",
    "docs/R49_1_R1_FULL_L2_DEPTH_SNAPSHOT_FREEZER.md",
    "README_R49_1_R1_FULL_L2_DEPTH_SNAPSHOT_FREEZER.txt",
]
REQUIRED_TERMS = {
    "research/full_l2_depth_snapshot_freezer_r49_r1.py": [
        "AsyncJsonlSerializer",
        "compute_order_book_imbalance",
        "compute_liquidity_density",
        "predict_vwap_slippage",
        "cryptographic_hash",
        "max_levels: int = 50",
    ],
    "data/full_l2_depth_snapshot_freezer_r49_r1.py": [
        "r49_l2_full_depth_snapshot.jsonl",
        "/api/v3/depth",
        "FULL_L2_DEPTH_SNAPSHOT_READY_FOR_STRICT_ALPHA_PORTFOLIO_RETRY_NO_RUNTIME_CHANGE",
        "FULL_L2_DEPTH_SNAPSHOT_BLOCKED_NO_PROXY_PASS",
        "runtime_parameters_published",
        "orders_not_created",
    ],
    "tests/test_full_l2_depth_snapshot_freezer_r49_r1.py": [
        "test_build_snapshot_freezes_50_levels_and_hashes",
        "test_async_jsonl_serializer_writes_payload",
        "test_vwap_slippage_predictor_buy_and_sell",
    ],
}
FORBIDDEN_PRIVATE_PATTERNS = [
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "apiKey",
    "secretKey",
    "SIGNED",
    "listenKey",
]


def main() -> int:
    failures = []
    pass_count = 0
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        if path.exists():
            pass_count += 1
        else:
            failures.append(f"MISSING_FILE:{rel}")
    for rel, terms in REQUIRED_TERMS.items():
        text = (ROOT / rel).read_text(encoding="utf-8") if (ROOT / rel).exists() else ""
        for term in terms:
            if term in text:
                pass_count += 1
            else:
                failures.append(f"MISSING_TERM:{rel}:{term}")
    combined = "\n".join((ROOT / rel).read_text(encoding="utf-8", errors="ignore") for rel in REQUIRED_FILES if (ROOT / rel).exists())
    for term in FORBIDDEN_PRIVATE_PATTERNS:
        if term in combined:
            failures.append(f"FORBIDDEN_PRIVATE_PATTERN:{term}")
        else:
            pass_count += 1
    # Governance / safety contract checks by exact public-only flags.
    safety_terms = [
        "private_endpoint_used",
        "signed_request_used",
        "account_endpoint_used",
        "order_endpoint_used",
        "paper_order_created",
        "real_order_created",
        "live_trading",
        "runtime_parameters_published",
        "proxy_used_count",
    ]
    data_text = (ROOT / "data/full_l2_depth_snapshot_freezer_r49_r1.py").read_text(encoding="utf-8")
    for term in safety_terms:
        if term in data_text:
            pass_count += 1
        else:
            failures.append(f"MISSING_SAFETY_FLAG:{term}")
    status = "PASS" if not failures else "FAIL"
    print(f"r49_1_r1_full_l2_depth_snapshot_freezer_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
