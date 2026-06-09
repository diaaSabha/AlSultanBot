from __future__ import annotations

from pathlib import Path

VERSION = "0.45.7.58-r58.1-r6-audit"
MODULE = Path("data/regime_gated_legacy_24h_paper_observation_runner_r58_1_r6.py")
TEST = Path("tests/test_regime_gated_legacy_observation_runner_r58_1_r6.py")

REQUIRED_MODULE_SNIPPETS = [
    "VERSION = \"0.45.7.58-r58.1-r6\"",
    "Regime-Gated Legacy 24H Paper Observation Runner",
    "REGIME_GATE_V2_BLOCKED_SHORT_IN_EXTREME_BULL",
    "FUNDING_UNWIND_SHORT_PUBLIC_OBSERVATION",
    "EXTREME_BULL",
    "candidate_gate",
    "open_observations_for_cycle",
    "close_due_observations",
    "latest_supervised_heartbeat.json",
    "latest_runtime_status.json",
    "r58_1_r6_regime_gate_rejections.csv",
    "r58_1_r6_closed_observations.csv",
    "r58_1_r6_open_observations.csv",
    "r58_1_r6_portfolio_pnl_timeseries.csv",
    "dashboard_snapshot.html",
    "paper_only",
    "public_data_only",
    "api_key_required",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "real_order_submitted",
    "live_trading",
    "paper_order_request_created",
    "real_order_request_created",
    "BINANCE_PUBLIC_24HR_TICKER",
    "urllib.request",
]

FORBIDDEN_SNIPPETS = [
    "api/v3/order",
    "api/v3/account",
    "apiKey",
    "X-MBX-APIKEY",
    "hmac",
    "signature=",
    "subprocess.Popen",
    "os.system(",
]


def main() -> int:
    failures = []
    findings = []
    if not MODULE.exists():
        failures.append(f"missing module: {MODULE}")
        text = ""
    else:
        text = MODULE.read_text(encoding="utf-8")
        findings.append("module_present")
    if not TEST.exists():
        failures.append(f"missing tests: {TEST}")
    else:
        findings.append("tests_present")

    for snippet in REQUIRED_MODULE_SNIPPETS:
        if snippet not in text:
            failures.append(f"missing required snippet: {snippet}")
        else:
            findings.append(f"required:{snippet}")

    for snippet in FORBIDDEN_SNIPPETS:
        if snippet in text:
            failures.append(f"forbidden snippet found: {snippet}")
        else:
            findings.append(f"forbidden_absent:{snippet}")

    # Contract-level checks
    gate_ok = "if regime == \"EXTREME_BULL\" and direction == \"SHORT\"" in text
    if not gate_ok:
        failures.append("explicit EXTREME_BULL short-block gate not found")
    else:
        findings.append("explicit_extreme_bull_short_gate_present")

    no_orders_ok = all(token in text for token in [
        '"order_endpoint_used": False',
        '"real_order_submitted": False',
        '"private_endpoint_used": False',
        '"signed_request_used": False',
    ])
    if not no_orders_ok:
        failures.append("no-order lock fields missing")
    else:
        findings.append("no_order_locks_present")

    status = "PASS" if not failures else "FAIL"
    print(f"r58_1_r6_regime_gated_legacy_observation_runner_audit_status={status}")
    print(f"version={VERSION}")
    print(f"finding_count={len(findings) + len(failures)}")
    print(f"pass_count={len(findings)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
