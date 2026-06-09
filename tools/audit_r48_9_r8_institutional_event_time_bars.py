from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "research" / "institutional_event_time_bars.py"
CLI = ROOT / "data" / "institutional_event_time_bars_r48_rebuild.py"
TESTS = ROOT / "tests" / "test_institutional_event_time_bars_r48.py"
DOC = ROOT / "docs" / "R48_9_R8_R1_STRICT_INSTITUTIONAL_EVENT_TIME_BARS_FINAL_MILE.md"
README = ROOT / "README_R48_9_R8_R1_STRICT_EVENT_TIME_FINAL_MILE.txt"

REQUIRED_STRINGS = [
    "0.45.7.48-r48.9-r8-r1",
    "BANNED_KLINE_COLUMNS",
    "KLINE_TIMEFRAME_SOURCE_REJECTED",
    "validate_source_quality",
    "adaptive_dollar_targets_by_symbol",
    "dollar_value_cv",
    "volume_cv",
    "duration_cv",
    "return_variance_stability",
    "event_density_stability",
    "fractional_diff_diagnostics",
    "memory_preservation_correlation",
    "stationarity_proxy_variance_ratio",
    "runtime_tuning_used",
    "ImbalanceDiagnostic",
    "expected_ticks_before",
    "expected_imbalance_before",
    "threshold_drift_percent",
    "imbalance_closure_reason_distribution",
    "compute_l2_ofi",
    "ofi_e_t",
    "compute_adaptive_tca",
    "realized_slippage_bps",
    "expected_cost_ema_bps",
    "compute_beta_hedge_review",
    "hedge_notional_review_only",
    "xai_shapley_review_from_bars",
    "REVIEW_ONLY_NO_TRADE_DECISION",
    "paper_order_created",
    "real_order_created",
    "hedge_order_created",
    "runtime_parameters_published",
]

FORBIDDEN_STRINGS = [
    "api/v3/order",
    "api/v3/account",
    "sapi/",
    "fapi/v1/order",
    "X-MBX-APIKEY",
    "SIGNED",
    "paper_trading_started=True",
    "live_trading=True",
    "paper_order_created=True",
    "real_order_created=True",
    "hedge_order_created=True",
]


def main() -> None:
    failures = []
    checks = []
    for p in [MODULE, CLI, TESTS, DOC, README]:
        ok = p.exists()
        checks.append((f"exists:{p.relative_to(ROOT)}", ok))
        if not ok:
            failures.append(f"MISSING:{p.relative_to(ROOT)}")
    text = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
    cli_text = CLI.read_text(encoding="utf-8") if CLI.exists() else ""
    combined = text + "\n" + cli_text
    for needle in REQUIRED_STRINGS:
        ok = needle in combined
        checks.append((f"required:{needle}", ok))
        if not ok:
            failures.append(f"MISSING_REQUIRED_STRING:{needle}")
    for needle in FORBIDDEN_STRINGS:
        ok = needle not in combined
        checks.append((f"forbidden_absent:{needle}", ok))
        if not ok:
            failures.append(f"FORBIDDEN_STRING_FOUND:{needle}")
    try:
        tree = ast.parse(text)
        names = {node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
        for required_name in [
            "Trade", "L2Quote", "ExecutionFill", "PortfolioExposure", "InformationBar",
            "ImbalanceDiagnostic", "SourceQualityResult", "validate_source_quality",
            "build_dollar_bars", "build_imbalance_bars_with_diagnostics",
            "fractional_diff_diagnostics", "compute_l2_ofi", "compute_adaptive_tca",
            "compute_beta_hedge_review", "xai_shapley_review_from_bars",
            "run_institutional_event_time_bars_rebuild",
        ]:
            ok = required_name in names
            checks.append((f"ast_symbol:{required_name}", ok))
            if not ok:
                failures.append(f"MISSING_AST_SYMBOL:{required_name}")
    except SyntaxError as exc:
        failures.append(f"SYNTAX_ERROR:{exc}")
    status = "PASS" if not failures else "FAIL"
    print(f"r48_9_r8_r1_audit_status={status}")
    print(f"pass_count={sum(1 for _, ok in checks if ok)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
