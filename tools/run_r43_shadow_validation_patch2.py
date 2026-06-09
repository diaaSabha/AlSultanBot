from research.paper_runtime_shadow_validation_controlled_micro_sizing_candidate import (
    run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate,
)

if __name__ == "__main__":
    report = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
        overwrite=True,
        progress=True,
    )
    raise SystemExit(0 if not report.get("real_order_request_created") and not report.get("live_trading_enabled") else 1)
