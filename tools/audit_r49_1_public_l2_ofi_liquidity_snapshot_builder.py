"""Static audit for r49.1 Public L2/OFI Liquidity Snapshot Builder."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    ROOT / "research" / "public_l2_ofi_liquidity_snapshot_builder_r49.py",
    ROOT / "data" / "public_l2_ofi_liquidity_snapshot_builder_r49.py",
    ROOT / "tests" / "test_public_l2_ofi_liquidity_snapshot_builder_r49.py",
    ROOT / "docs" / "R49_1_PUBLIC_L2_OFI_LIQUIDITY_SNAPSHOT_BUILDER.md",
]

REQUIRED_SNIPPETS = [
    "LocalL2LedgerSynchronizer",
    "fetch_public_depth_snapshot",
    "stdlib_websocket_text_stream",
    "@depth@100ms",
    "micro_price",
    "bid_depth_5bps_usd",
    "bid_depth_10bps_usd",
    "bid_depth_50bps_usd",
    "ofi_exponential_decay_lambda",
    "spoof_min_rest_ms",
    "spoof_exclusion_count",
    "available_liquidity_usd",
    "proxy_used",
    "PUBLIC_L2_OFI_LIQUIDITY_SNAPSHOT_BLOCKED_NO_PROXY_PASS",
    "private_endpoint_used",
    "order_endpoint_used",
    "runtime_parameters_published",
]

FORBIDDEN_SNIPPETS = [
    "/api/v3/order",
    "/api/v3/account",
    "/api/v3/myTrades",
    "/sapi/",
    "signed_request=True",
    "api_key_used=True",
    "paper_order_created=True",
    "real_order_created=True",
    "live_trading=True",
    "runtime_parameters_published=True",
]


def main() -> None:
    failures: list[str] = []
    for file_path in FILES:
        if not file_path.exists():
            failures.append(f"MISSING_FILE:{file_path.relative_to(ROOT)}")
    combined = "\n".join(path.read_text(encoding="utf-8") for path in FILES if path.exists())
    for snippet in REQUIRED_SNIPPETS:
        if snippet not in combined:
            failures.append(f"MISSING_REQUIRED_SNIPPET:{snippet}")
    for snippet in FORBIDDEN_SNIPPETS:
        if snippet in combined:
            failures.append(f"FORBIDDEN_SNIPPET_PRESENT:{snippet}")
    # No production assert in research/data modules.
    for path in FILES[:2]:
        if path.exists() and "assert " in path.read_text(encoding="utf-8"):
            failures.append(f"PRODUCTION_ASSERT_PRESENT:{path.relative_to(ROOT)}")
    pass_count = len(REQUIRED_SNIPPETS) + len(FILES) + len(FORBIDDEN_SNIPPETS) + 1 - len(failures)
    if pass_count < 0:
        pass_count = 0
    status = "PASS" if not failures else "FAIL"
    print(f"r49_1_public_l2_ofi_audit_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
