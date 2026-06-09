"""Static audit for r50.3 Microstructure-Aware Directional Repair."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "research" / "information_bar_microstructure_repair_r50_3.py"
TEST = ROOT / "tests" / "test_information_bar_microstructure_repair_r50_3.py"
DOC = ROOT / "docs" / "R50_3_MICROSTRUCTURE_AWARE_DIRECTIONAL_REPAIR.md"
DATA = ROOT / "data" / "information_bar_microstructure_repair_r50_3.py"

checks = []
failures = []

def check(name, condition, detail=""):
    checks.append((name, bool(condition), detail))
    if not condition:
        failures.append(f"{name}:{detail}")

text = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
check("module_exists", MODULE.exists(), str(MODULE))
check("data_entrypoint_exists", DATA.exists(), str(DATA))
check("tests_exist", TEST.exists(), str(TEST))
check("docs_exist", DOC.exists(), str(DOC))
check("version_r50_3", 'VERSION = "0.45.7.50-r50.3"' in text)
check("r50_2_inputs", "DEFAULT_R50_2_REPORT" in text and "r50_2_candidate_failure_attribution.csv" in text)
check("three_alpha_models", "MID_VOLATILITY_MICRO_MAKER_REVERSION" in text and "OFI_SPIKE_EXHAUSTION_FADE" in text and "CANCEL_IF_TOUCHED_L2_GUARDED_MAKER" in text)
check("maker_only_no_real_orders", '"real_maker_order_created": False' in text and 'TAKER_FALLBACK_ALLOWED = False' in text)
check("high_volatility_hard_gate", "HIGH_VOLATILITY_HARD_GATE_BLOCKED" in text and "high_volatility_zero_trade_gate" in text)
check("mid_volatility_isolation", "MID_VOLATILITY_ALLOWED" in text and "mid_volatility_isolation_used" in text)
check("micro_horizon_fixed", "FIXED_MICRO_HORIZON_EVENT_BARS = 3" in text)
check("backup_horizon_diagnostic_only", "DIAGNOSTIC_BACKUP_HORIZON_EVENT_BARS = 6" in text and "BACKUP_HORIZON_REPORTED_ONLY_NOT_SELECTED" in text)
check("ofi_spike_fade", "OFI_SPIKE_THRESHOLD" in text and "OFI_SPIKE_EXHAUSTION_FADE" in text)
check("cancel_if_touched", "CANCEL_FAST_APPROACH_BPS" in text and "CANCEL_IF_TOUCHED_PRICE_MOVING_INTO_RESTING_ORDER" in text)
check("no_tuning", '"grid_search_allowed": False' in text and '"threshold_tuning_allowed": False' in text and '"parameter_tuning_used": False' in text)
check("no_runtime", '"runtime_publish_allowed": False' in text and '"runtime_parameters_published": False' in text)
check("no_orders", '"orders_not_created": True' in text and '"order_intent_created": False' in text)
check("no_paper_start", '"paper_start_disabled": True' in text and '"paper_trading_started": False' in text)
check("cost_drag_gate", "COST_DRAG_GATE_PERCENT = 20.0" in text)
check("strict_pass_gates", "MIN_GROSS_WIN_RATE_FOR_PASS" in text and "MIN_NET_WIN_RATE_FOR_PASS" in text and "MIN_TRADE_COUNT_FOR_PASS" in text)
check("event_driven_replay", "async_event_stream" in text and "EVENT_DRIVEN_ASYNC_INFORMATION_BARS_FIRST" in text)
check("outputs", "r50_3_microstructure_directional_repair_report.json" in text and "r50_3_microstructure_replay_trades.csv" in text and "r50_3_cancel_if_touched_guard_audit.csv" in text)
check("integrity_audit", "def build_integrity_audit" in text and "r50_3_integrity_audit.csv" in text)
check("console_summary", "--- MICROSTRUCTURE REPAIR CONSTRAINTS ---" in text and "--- FINAL VERDICT ---" in text)

pass_count = sum(1 for _, ok, _ in checks if ok)
fail_count = sum(1 for _, ok, _ in checks if not ok)
status = "PASS" if fail_count == 0 else "FAIL"
print(f"r50_3_microstructure_repair_audit_status={status}")
print(f"pass_count={pass_count}")
print(f"fail_count={fail_count}")
print(f"failures={failures}")
if fail_count:
    sys.exit(1)
