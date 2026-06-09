"""
Audit for AlSultanBot r60.14 public-paper observation data collection.
Run:
    python tools/audit_r60_14_live_public_paper_observation_data_collection.py
"""

from pathlib import Path
import ast
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "data" / "live_public_paper_observation_data_collection_r60_14.py"
TEST = ROOT / "tests" / "test_live_public_paper_observation_data_collection_r60_14.py"

BANNED_SUBSTRINGS = [
    "/api/v3/order",
    "/api/v3/account",
    "/api/v3/myTrades",
    "/api/v3/userDataStream",
    "X-MBX-APIKEY",
    "HMAC",
    "SIGNED",
    "requests.post",
    "requests.delete",
    "create_order",
    "real_order_submitted = True",
    "live_trading = True",
]


def fail(msg, failures):
    failures.append(msg)


def main():
    failures = []
    if not MODULE.exists():
        fail(f"Missing module: {MODULE}", failures)
    if not TEST.exists():
        fail(f"Missing test: {TEST}", failures)

    if MODULE.exists():
        text = MODULE.read_text(encoding="utf-8")

        for banned in BANNED_SUBSTRINGS:
            if banned in text:
                fail(f"Banned substring found in module: {banned}", failures)

        try:
            tree = ast.parse(text)
        except SyntaxError as exc:
            fail(f"Syntax error: {exc}", failures)
            tree = None

        required_tokens = [
            "VERSION = \"0.45.7.60-r60.14\"",
            "BASELINE_EXIT_ENGINE = \"r60.13-r2\"",
            "\"hard_hwm_safety_guard_enabled\": False",
            "\"negative_streak_limit\": None",
            "Paper Observation Only / Public Data Only",
        ]

        for token in required_tokens:
            if token not in text:
                fail(f"Required token missing: {token}", failures)

        if "fetch_public_price" not in text or "fetch_public_klines" not in text:
            fail("Public fetch functions missing", failures)

        if "EXIT_PROFIT_LOCK_BREACH_R60_13_R2_BASELINE" not in text:
            fail("r60.13-r2 profit lock baseline close reason missing", failures)

    print("r60_14_live_public_paper_observation_data_collection_audit_status=" + ("PASS" if not failures else "FAIL"))
    print(f"pass_count={12 if not failures else max(0, 12 - len(failures))}")
    print(f"fail_count={len(failures)}")
    print("failures=" + json.dumps(failures, indent=2))

    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
