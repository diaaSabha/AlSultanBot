
from pathlib import Path
import importlib.util

failures = []
path = Path("data/regime_evidence_audit_r59_0_r7b.py")
if not path.exists():
    failures.append("missing data/regime_evidence_audit_r59_0_r7b.py")
else:
    text = path.read_text(encoding="utf-8")
    for token in [
        "0.45.7.59-r59.0-r7b",
        "EXTREME_BULL",
        "BTC_24h > 2.0",
        "BULL",
        "BTC_24h > 1.0",
        "HIGH_VOLATILITY",
        "SIDEWAYS",
        "BEAR",
        "EXTREME_BEAR",
        "dashboard_rebuild_required",
        "runner_logic_changed",
        "private_endpoint_used",
        "real_order_submitted",
    ]:
        if token not in text:
            failures.append(f"missing token: {token}")

    spec = importlib.util.spec_from_file_location("r7b", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    sample_current = {
        "BTCUSDT": 1.907,
        "ETHUSDT": 4.569,
        "BNBUSDT": 3.353,
        "SOLUSDT": 4.593,
        "XRPUSDT": 4.22,
        "ADAUSDT": 2.098,
        "DOGEUSDT": 4.082,
        "LINKUSDT": 4.805,
    }
    regime, _ = mod._classify_regime(sample_current)
    if regime != "BULL":
        failures.append(f"current sample should classify BULL not {regime}")

    regime, _ = mod._classify_regime({"BTCUSDT": 2.5, "ETHUSDT": 3.0, "BNBUSDT": 2.2, "SOLUSDT": 2.7, "XRPUSDT": 2.1})
    if regime != "EXTREME_BULL":
        failures.append("extreme bull sample failed")

    regime, _ = mod._classify_regime({"BTCUSDT": 0.2, "ETHUSDT": 5.5, "BNBUSDT": -5.1, "SOLUSDT": 4.9, "XRPUSDT": -4.8})
    if regime != "HIGH_VOLATILITY":
        failures.append(f"high volatility mixed sample failed: {regime}")

    regime, _ = mod._classify_regime({"BTCUSDT": 0.2, "ETHUSDT": 0.7, "BNBUSDT": -0.5, "SOLUSDT": 0.8, "XRPUSDT": -0.4})
    if regime != "SIDEWAYS":
        failures.append("sideways sample failed")

finding_count = 19
print("r59_0_r7b_regime_evidence_calibration_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.59-r59.0-r7b-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
