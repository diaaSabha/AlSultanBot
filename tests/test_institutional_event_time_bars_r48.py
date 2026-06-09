import csv
import tempfile
import unittest
from pathlib import Path

from research.institutional_event_time_bars import (
    ExecutionFill,
    InformationBarConfig,
    L2Quote,
    PortfolioExposure,
    Trade,
    build_all_information_bars,
    compute_adaptive_tca,
    compute_beta_hedge_review,
    compute_l2_ofi,
    detect_banned_kline_columns,
    fractional_diff_diagnostics,
    load_trades_from_csv,
    run_final_mile_contracts,
    run_institutional_event_time_bars_rebuild,
    summarize_information_bars,
    validate_source_quality,
)


def make_trades(symbol="BTCUSDT", n=360):
    rows = []
    price = 100.0
    for i in range(n):
        price += ((i % 9) - 4) * 0.04 + (0.02 if i % 17 == 0 else 0.0)
        qty = 0.5 + (i % 11) * 0.03
        rows.append(Trade(symbol=symbol, trade_id=i + 1, timestamp_ms=1700000000000 + i * 100, price=round(price, 6), quantity=round(qty, 6), is_buyer_maker=(i % 3 == 0)))
    return rows


class R489R8R1StrictEventTimeBarsTests(unittest.TestCase):
    def test_rejects_kline_columns_at_loader(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad_klines.csv"
            with p.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=["symbol", "open_time", "open", "high", "low", "close", "volume"])
                writer.writeheader()
                writer.writerow({"symbol": "BTCUSDT", "open_time": 1, "open": 1, "high": 2, "low": 1, "close": 2, "volume": 3})
            with self.assertRaises(ValueError) as ctx:
                load_trades_from_csv(p, strict_no_klines=True)
            self.assertIn("KLINE_TIMEFRAME_SOURCE_REJECTED", str(ctx.exception))
            self.assertTrue(detect_banned_kline_columns(["symbol", "open_time", "close"]))

    def test_source_quality_contract_and_information_diagnostics(self):
        trades = make_trades("ETHUSDT", 420) + make_trades("BTCUSDT", 420)
        header = ["symbol", "trade_id", "timestamp_ms", "price", "quantity", "is_buyer_maker"]
        quality = validate_source_quality(trades, header)
        self.assertTrue(quality.source_quality_contract_passed)
        cfg = InformationBarConfig(target_tick_count=30, target_trade_count_for_calibration=30, adaptive_dollar_target_window=30, imbalance_min_ticks=10, imbalance_initial_expected_ticks=30)
        bars, imbalance_diags = build_all_information_bars(trades, cfg)
        self.assertTrue({"tick", "volume", "dollar", "tick_imbalance", "volume_imbalance", "dollar_imbalance"}.issubset({b.bar_type for b in bars}))
        self.assertTrue(imbalance_diags)
        summary = summarize_information_bars(bars)
        self.assertTrue(all("dollar_value_cv" in r and "duration_cv" in r and "return_variance_stability" in r and "event_density_stability" in r for r in summary))

    def test_fractional_diff_grid_review_no_runtime_tuning(self):
        trades = make_trades("SOLUSDT", 500)
        cfg = InformationBarConfig(target_tick_count=25, target_trade_count_for_calibration=25, adaptive_dollar_target_window=25, imbalance_min_ticks=10, imbalance_initial_expected_ticks=25)
        bars, _ = build_all_information_bars(trades, cfg)
        diags = fractional_diff_diagnostics(bars, cfg)
        self.assertTrue(diags)
        self.assertTrue(all(d.runtime_tuning_used is False for d in diags))
        self.assertTrue(any(d.memory_preservation_correlation is not None for d in diags))

    def test_final_mile_contracts_review_only(self):
        quotes = [
            L2Quote("BTCUSDT", 1000, 100.0, 5.0, 100.1, 4.0),
            L2Quote("BTCUSDT", 1100, 100.1, 6.0, 100.1, 3.0),
            L2Quote("BTCUSDT", 1200, 100.1, 8.0, 100.2, 2.0),
        ]
        ofi_rows, ofi_report = compute_l2_ofi(quotes, 100)
        self.assertTrue(ofi_report["ofi_formula_contract_passed"])
        self.assertFalse(ofi_report["sizing_green_light_sent"])
        fills = [ExecutionFill("BTCUSDT", "D1", 1000, 100.0, 1001, 100.05, "BUY", 1.0)]
        tca_rows, tca_report = compute_adaptive_tca(fills, 0.2)
        self.assertTrue(tca_report["realized_slippage_bps_calculated"])
        self.assertFalse(tca_report["cost_floor_runtime_updated"])
        beta_rows, beta_report = compute_beta_hedge_review([PortfolioExposure("ETHUSDT", 1000.0, 1.2)], 0.3)
        self.assertTrue(beta_report["hedge_review_required"])
        self.assertFalse(beta_report["hedge_order_created"])

    def test_full_run_strict_report_passes_without_runtime_side_effects(self):
        trades = make_trades("BTCUSDT", 420) + make_trades("ETHUSDT", 420)
        cfg = InformationBarConfig(target_tick_count=30, target_trade_count_for_calibration=30, adaptive_dollar_target_window=30, imbalance_min_ticks=10, imbalance_initial_expected_ticks=30, fractional_diff_threshold=1e-3)
        with tempfile.TemporaryDirectory() as td:
            report = run_institutional_event_time_bars_rebuild(
                trades,
                output_dir=Path(td),
                cfg=cfg,
                overwrite_output=True,
                source_header=["symbol", "trade_id", "timestamp_ms", "price", "quantity", "is_buyer_maker"],
                l2_quotes=[L2Quote("BTCUSDT", 1000, 100.0, 5.0, 100.1, 4.0), L2Quote("BTCUSDT", 1100, 100.1, 6.0, 100.1, 3.0)],
                fills=[ExecutionFill("BTCUSDT", "D1", 1000, 100.0, 1001, 100.04, "BUY", 1.0)],
                exposures=[PortfolioExposure("ETHUSDT", 1000.0, 1.1)],
            )
        self.assertTrue(report["r48_9_r8_r1_passed"])
        self.assertEqual(report["institutional_time_engine_verdict"], "READY")
        self.assertTrue(report["strict_kline_rejection_enforced"])
        self.assertTrue(report["source_quality_contract_passed"])
        self.assertTrue(report["adaptive_dollar_target_per_symbol_created"])
        self.assertTrue(report["fractional_diff_d_grid_review_created"])
        self.assertTrue(report["l2_order_book_contract_created"])
        self.assertTrue(report["adaptive_tca_contract_created"])
        self.assertTrue(report["beta_hedging_contract_created"])
        self.assertTrue(report["xai_contract_created"])
        self.assertFalse(report["paper_order_created"])
        self.assertFalse(report["real_order_created"])
        self.assertFalse(report["hedge_order_created"])
        self.assertFalse(report["runtime_parameters_published"])


if __name__ == "__main__":
    unittest.main()
