from pathlib import Path

files = [
    Path("data/regime_evidence_audit_r59_0_r7.py"),
    Path("dashboard/legacy_branded_dashboard_r59_0_r4b.py"),
    Path("tests/test_regime_evidence_audit_r59_0_r7.py"),
    Path("R59_0_R7_COMMANDS.txt"),
]
failures = [f"missing {p}" for p in files if not p.exists()]
checks = {
    "data/regime_evidence_audit_r59_0_r7.py": [
        "r59_0_regime_evidence_latest.json",
        "btc_24h_change_percent",
        "market_breadth_up_count",
        "average_abs_24h_move_percent",
        "reason_codes",
        "private_endpoint_used",
        "real_order_submitted",
        "live_trading",
    ],
    "dashboard/legacy_branded_dashboard_r59_0_r4b.py": [
        "r59_0_regime_evidence_latest.json",
        "Regime Evidence Audit",
        "Evidence Regime",
        "BTC 24H %",
        "Breadth U/D",
        "Vol Proxy %",
        "source_regime_evidence_loaded",
    ],
}
for path, tokens in checks.items():
    p = Path(path)
    text = p.read_text(encoding="utf-8") if p.exists() else ""
    for token in tokens:
        if token not in text:
            failures.append(f"missing token {token} in {path}")
finding_count = len(files) + sum(len(v) for v in checks.values())
print("r59_0_r7_regime_evidence_dashboard_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.59-r59.0-r7-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
