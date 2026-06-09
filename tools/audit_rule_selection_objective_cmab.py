from __future__ import annotations
from pathlib import Path

REQUIRED = [
    "research/rule_selection_objective_cmab_constants.py",
    "research/rule_selection_objective_cmab_engine.py",
    "tests/test_rule_selection_objective_cmab_static.py",
    "docs/RULE_SELECTION_OBJECTIVE_CMAB.md",
    "RUN_CLEANFULL_v0.45.6.11-r9-r9.ps1",
]
TOKENS = [
    "RuleSelectionObjective",
    "calculate_fitness",
    "Fitness_rule = E[R] / sigma_R - (lambda * MaxDD_recent) - C_execution",
    "select_optimal_rule",
    "compatible_rules_for_state",
    "_correlation_matrix_filter",
    "EXPLORATION_SMALL_PROXY",
    "rule_selection_objective_rule_fitness_history.csv",
    "global_under_tested",
    "_forward_integrity",
    "FORWARD_WINDOW_INTEGRITY_FAILED",
    "SYMBOL_CONCENTRATION_REPORT_FILENAME",
    "_symbol_concentration_cap_test",
    "_symbol_concentration_repair",
    "SYMBOL_ROBUSTNESS_REPORT_FILENAME",
    "SYMBOL_ADJUSTED_SELECTED_TRADES_FILENAME",
    "multi_symbol_robustness_passed",
    "TOP_SYMBOL_PNL_CONCENTRATION_TOO_HIGH",
    "POSITIVE_SYMBOL_DIVERSIFICATION_BELOW_MINIMUM",
    "row_index_fallback_dtype_safe",
]


def main():
    root = Path.cwd()
    fail=[]; passed=0
    for f in REQUIRED:
        if (root/f).exists(): passed+=1
        else: fail.append(f"missing:{f}")
    text=(root/"research/rule_selection_objective_cmab_engine.py").read_text(encoding="utf-8") if (root/"research/rule_selection_objective_cmab_engine.py").exists() else ""
    const=(root/"research/rule_selection_objective_cmab_constants.py").read_text(encoding="utf-8") if (root/"research/rule_selection_objective_cmab_constants.py").exists() else ""
    for t in TOKENS:
        if t in text or t in const: passed+=1
        else: fail.append(f"missing_token:{t}")
    if "MIN_ALPHA_POOL_RULES = 12" in const and const.count('"') >= 24: passed+=1
    else: fail.append("alpha_pool_literal_requirement_not_detected")
    if "No Real Money Execution" in text or "No Real Money Execution" in (root/"docs/RULE_SELECTION_OBJECTIVE_CMAB.md").read_text(encoding="utf-8"):
        passed += 1
    else:
        fail.append("no_real_money_execution_guard_text_missing")
    print(f"overall_status={'PASS' if not fail else 'FAIL'}")
    print(f"pass_count={passed}")
    print(f"fail_count={len(fail)}")
    for x in fail: print(x)
    raise SystemExit(1 if fail else 0)

if __name__ == "__main__":
    main()
