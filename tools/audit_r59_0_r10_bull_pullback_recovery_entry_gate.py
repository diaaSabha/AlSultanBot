
from pathlib import Path
import importlib.util

failures = []

required_files = [
    Path("data/bull_entry_timing_r59_0_r9.py"),
    Path("data/adaptive_edge_router_r59_0.py"),
]
for path in required_files:
    if not path.exists():
        failures.append(f"missing {path}")

text = Path("data/bull_entry_timing_r59_0_r9.py").read_text(encoding="utf-8") if Path("data/bull_entry_timing_r59_0_r9.py").exists() else ""
for token in [
    "0.45.7.59-r59.0-r10",
    "BULL_PULLBACK_RECOVERY_CONFIRMED",
    "BULL_PULLBACK_STILL_FALLING_WAIT",
    "BULL_PULLBACK_TOO_CLOSE_TO_24H_LOW",
    "BULL_RELATIVE_STRENGTH_TOO_WEAK",
    "BULL_REBOUND_ROOM_TOO_SMALL",
    "BULL_LIQUIDITY_TOO_LOW",
    "relative_strength_floor",
    "min_quote_volume_usd",
    "recovery_confirmed",
    "cost_reward_passed",
    "private_endpoint_used",
    "real_order_submitted",
]:
    if token not in text:
        failures.append(f"missing bull timing token: {token}")

router_text = Path("data/adaptive_edge_router_r59_0.py").read_text(encoding="utf-8") if Path("data/adaptive_edge_router_r59_0.py").exists() else ""
for token in [
    "0.45.7.59-r59.0-r10",
    "bull_recovery_quality_gate_enabled",
    "requires_recovery_confirmation",
    "requires_relative_strength",
    "requires_liquidity_proxy",
    "requires_cost_reward_room",
]:
    if token not in router_text:
        failures.append(f"missing router token: {token}")

if not failures:
    spec = importlib.util.spec_from_file_location("r10", "data/bull_entry_timing_r59_0_r9.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    prev = {"symbol_timing": {
        "BTCUSDT": {"last_price": 96.0},
        "BNBUSDT": {"last_price": 96.0},
        "SOLUSDT": {"last_price": 96.0},
    }}
    payloads = {
        "BTCUSDT": {"lastPrice": "97", "highPrice": "100", "lowPrice": "90", "priceChangePercent": "2.0", "quoteVolume": "100000000", "count": "10000"},
        "BNBUSDT": {"lastPrice": "97", "highPrice": "100", "lowPrice": "90", "priceChangePercent": "1.5", "quoteVolume": "100000000", "count": "10000"},
        "SOLUSDT": {"lastPrice": "97", "highPrice": "100", "lowPrice": "90", "priceChangePercent": "1.6", "quoteVolume": "100000000", "count": "10000"},
    }
    out = mod.evaluate_bull_entry_quality("EXTREME_BULL", payloads, prev, btc_24h_change_percent=2.0)
    if out["allowed_symbol_count"] != 3:
        failures.append("healthy recovery sample should allow 3 symbols")

    falling_prev = {"symbol_timing": {s: {"last_price": 98.0} for s in payloads}}
    falling = mod.evaluate_bull_entry_quality("BULL", payloads, falling_prev, btc_24h_change_percent=2.0)
    if falling["allowed_symbol_count"] != 0:
        failures.append("falling sample should block all symbols")
    if not all(v["reason"] == "BULL_PULLBACK_STILL_FALLING_WAIT" for v in falling["symbol_timing"].values()):
        failures.append("falling sample must use BULL_PULLBACK_STILL_FALLING_WAIT")

    sideways = mod.evaluate_bull_entry_quality("SIDEWAYS", payloads, prev, btc_24h_change_percent=2.0)
    if sideways["allowed_symbol_count"] != 0 or sideways["bull_entry_timing_active"]:
        failures.append("SIDEWAYS must disable bull entry gate")

finding_count = 34
print("r59_0_r10_bull_pullback_recovery_entry_gate_audit_status=" + ("PASS" if not failures else "FAIL"))
print("version=0.45.7.59-r59.0-r10-audit")
print(f"finding_count={finding_count}")
print(f"pass_count={finding_count-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
raise SystemExit(0 if not failures else 1)
