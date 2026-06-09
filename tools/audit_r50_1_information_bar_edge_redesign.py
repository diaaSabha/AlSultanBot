"""Static audit for r50.1 Institutional Information-Bar Edge Redesign."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "research" / "information_bar_edge_redesign_r50_1.py"
TEST = ROOT / "tests" / "test_information_bar_edge_redesign_r50_1.py"
DOC = ROOT / "docs" / "R50_1_INFORMATION_BAR_EDGE_REDESIGN.md"

checks = []
failures = []


def check(name, condition, detail=""):
    checks.append((name, bool(condition), detail))
    if not condition:
        failures.append(f"{name}:{detail}")


text = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
check("module_exists", MODULE.exists(), str(MODULE))
check("tests_exist", TEST.exists(), str(TEST))
check("docs_exist", DOC.exists(), str(DOC))
check("version_r50_1", 'VERSION = "0.45.7.50-r50.1"' in text)
check("maker_only_simulation", "MAKER_ONLY_SIMULATION_NO_REAL_ORDERS" in text and "real_maker_order_created" in text)
check("taker_fallback_disabled", "TAKER_FALLBACK_ALLOWED = False" in text)
check("larger_edge_horizon", "FIXED_EDGE_HORIZON_EVENT_BARS = 12" in text and "MIN_EXPECTED_MOVE_BPS_FLOOR" in text)
check("lower_trade_frequency", "COOLDOWN_EVENT_BARS" in text and "DYNAMIC_THRESHOLD_BASE" in text)
check("expected_move_vs_friction_gate", "MIN_EXPECTED_MOVE_TO_FRICTION_MULTIPLE" in text and "EXPECTED_MOVE_NOT_LARGE_ENOUGH_VS_FRICTION" in text)
check("cost_drag_prefilter_20", "COST_DRAG_PREFILTER_GATE_PERCENT = 20.0" in text and "EXPECTED_COST_DRAG_PREFILTER_ABOVE_20_PERCENT" in text)
check("ofi_confirmation", "_event_imbalance_score" in text and "OFI_CONFIRMATION_TOO_WEAK" in text)
check("fracdiff_confirmation", "fractional_diff_weights" in text and "FRACDIFF_CONFIRMATION_TOO_WEAK" in text)
check("volatility_regime_confirmation", "_volatility_regime_score" in text and "VOLATILITY_REGIME_NOT_CONFIRMED" in text)
check("adverse_selection_filter", "ADVERSE_SELECTION_FILTER_BLOCKED" in text and "maker_fill_probability" in text)
check("event_driven_async_replay", "async_ingest_candidate_bars" in text and "EVENT_DRIVEN_ASYNC_INFORMATION_BARS_FIRST" in text)
check("no_grid_search", '"grid_search_allowed": False' in text)
check("no_threshold_tuning", '"threshold_tuning_allowed": False' in text)
check("no_runtime_publish", '"runtime_publish_allowed": False' in text)
check("no_orders", '"orders_not_created": True' in text and '"order_intent_created": False' in text)
check("no_paper_start", '"paper_trading_started": False' in text and '"paper_start_disabled_unless_passed": True' in text)
check("pnl_gross_formula", "pnl_gross = (exit_price - decision_price)" in text)
check("friction_total_formula", "friction_total = fee_total + slippage_cost + adverse_selection_cost" in text)
check("pnl_net_formula", "pnl_net = pnl_gross - friction_total" in text)
check("cost_drag_survival", "cost_drag = 999.0 if abs_gross <= 0 else (friction_total / abs_gross) * 100.0" in text)
check("failure_classifications", "FAILED_KILLED_BY_FRICTION" in text and "FAILED_MARGINAL_EDGE" in text and "FAILED_NO_DIRECTIONAL_EDGE" in text)
check("source_lineage_resolver", "select_event_source" in text and "r9_geometry_rows_candidate_lineage" in text)
check("console_surgical_summary", "--- REDESIGN CONSTRAINTS ---" in text and "--- FINAL VERDICT ---" in text)
check("report_outputs", "r50_1_information_bar_edge_redesign_report.json" in text)

pass_count = sum(1 for _, ok, _ in checks if ok)
fail_count = sum(1 for _, ok, _ in checks if not ok)
status = "PASS" if fail_count == 0 else "FAIL"
print(f"r50_1_edge_redesign_audit_status={status}")
print(f"pass_count={pass_count}")
print(f"fail_count={fail_count}")
print(f"failures={failures}")
if fail_count:
    sys.exit(1)
