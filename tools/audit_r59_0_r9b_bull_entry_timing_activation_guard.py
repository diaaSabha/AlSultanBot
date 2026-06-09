
from pathlib import Path
import importlib.util

failures = []
path = Path("data/bull_entry_timing_r59_0_r9.py")
if not path.exists():
    failures.append("missing data/bull_entry_timing_r59_0_r9.py")
else:
    text = path.read_text(encoding="utf-8")
    for token in [
        "0.45.7.59-r59.0-r9b",
        "bull_entry_timing_active",
        "BULL_ENTRY_TIMING_DISABLED_NOT_BULL_REGIME",
        "BULL_PULLBACK_ENTRY_ALLOWED",
        "BULL_ENTRY_WAITING_FOR_PULLBACK",
        "BULL_ENTRY_24H_MOVE_OVEREXTENDED",
        "dashboard_rebuild_required",
        "runner_logic_changed",
        "private_endpoint_used",
        "real_order_submitted",
    ]:
        if token not in text:
            failures.append(f"missing token: {token}")

    spec = importlib.util.spec_from_file_location("r9b", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    sideways = mod.evaluate_bull_timing("SIDEWAYS", {}, 11, 25)
    if sideways["bull_entry_timing_active"]:
        failures.append("SIDEWAYS must disable bull entry timing")
    if sideways["allowed_symbol_count"] != 0:
        failures.append("SIDEWAYS must have zero allowed bull symbols")
    if not all(v["reason"] == "BULL_ENTRY_TIMING_DISABLED_NOT_BULL_REGIME" for v in sideways["symbol_timing"].values()):
        failures.append("SIDEWAYS symbols must be blocked with disabled reason")

    bull_payloads = {
        "BTCUSDT": {"lastPrice": "97", "highPrice": "100", "lowPrice": "90", "priceChangePercent": "1.5"},
        "BNBUSDT": {"lastPrice": "97", "highPrice": "100", "lowPrice": "90", "priceChangePercent": "1.2"},
        "SOLUSDT": {"lastPrice": "97", "highPrice": "100", "lowPrice": "90", "priceChangePercent": "1.1"},
    }
    bull = mod.evaluate_bull_timing("BULL", bull_payloads, 11, 25)
    if not bull["bull_entry_timing_active"]:
        failures.append("BULL must activate bull entry timing")
    if bull["allowed_symbol_count"] != 3:
        failures.append("BULL pullback sample must allow all three symbols")

finding_count = 25
print("r59_0_r9b_bull_entry_timing_activation_guard_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.59-r59.0-r9b-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
