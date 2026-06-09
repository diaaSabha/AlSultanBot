
import csv
import tempfile
import unittest
from pathlib import Path

from research.professional_triple_barrier_labeler import (
    Candle,
    _compute_atr,
    _label_event,
    run_professional_triple_barrier_labeler_smoke,
)
from tools.audit_professional_triple_barrier_labeler import run_audit


def make_candles(symbol="BTCUSDT", timeframe="1h", count=80, start=1700000000000, base=100.0):
    candles = []
    price = base
    for index in range(count):
        open_price = price
        close = price * (1.001 if index % 2 == 0 else 0.9995)
        high = max(open_price, close) * 1.006
        low = min(open_price, close) * 0.994
        candles.append(Candle(symbol, timeframe, start + index * 3600000, "", open_price, high, low, close, 1000.0 + index))
        price = close
    return candles


class TestProfessionalTripleBarrierLabeler(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_ambiguous_touch_is_stop_first(self):
        candles = make_candles(count=30)
        atrs = _compute_atr(candles, 3)
        result = _label_event(
            candles=candles,
            atrs=atrs,
            signal_index=10,
            direction="LONG",
            horizon_bars=5,
            tp_atr_multiplier=0.2,
            sl_atr_multiplier=0.2,
            round_trip_cost_bps=20.0,
            required_net_bps=25.0,
            notional_usd=100.0,
            z_score=0.0,
            event_source="UNIT",
        )
        self.assertIsNotNone(result)
        self.assertTrue(result.ambiguous_touch)
        self.assertEqual(result.exit_reason, "AMBIGUOUS_STOP_FIRST")
        self.assertEqual(result.label, -1)

    def test_sub_hurdle_positive_time_limit_is_failure(self):
        candles = []
        start = 1700000000000
        for index in range(20):
            price = 100.0 + index * 0.001
            candles.append(Candle("BTCUSDT", "1h", start + index * 3600000, "", price, price * 1.0001, price * 0.9999, price * 1.00001, 1000.0))
        atrs = _compute_atr(candles, 3)
        result = _label_event(
            candles=candles,
            atrs=atrs,
            signal_index=5,
            direction="LONG",
            horizon_bars=3,
            tp_atr_multiplier=50.0,
            sl_atr_multiplier=50.0,
            round_trip_cost_bps=20.0,
            required_net_bps=25.0,
            notional_usd=100.0,
            z_score=0.0,
            event_source="UNIT",
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.label, -1)
        self.assertIn("HURDLE", result.exit_reason)

    def test_smoke_runner_with_fixture_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_dir = root / "data"
            data_dir.mkdir()
            symbols = ["BTCUSDT", "ETHUSDT"]
            for symbol in symbols:
                for timeframe in ["1h"]:
                    path = data_dir / f"real_binance_public_historical_klines_3y_{symbol}_{timeframe}.csv"
                    candles = make_candles(symbol=symbol, timeframe=timeframe, count=100, base=100.0 if symbol == "BTCUSDT" else 50.0)
                    with path.open("w", newline="", encoding="utf-8") as handle:
                        writer = csv.DictWriter(handle, fieldnames=["open_time", "open_time_utc", "open", "high", "low", "close", "volume"])
                        writer.writeheader()
                        for candle in candles:
                            writer.writerow({
                                "open_time": candle.open_time,
                                "open_time_utc": candle.open_time_utc,
                                "open": candle.open,
                                "high": candle.high,
                                "low": candle.low,
                                "close": candle.close,
                                "volume": candle.volume,
                            })
            config = {
                "version": "0.45.4.2",
                "step": "CleanFull v0.45.4.2",
                "data_policy": {
                    "source_data_directory": str(data_dir.relative_to(Path.cwd())) if str(data_dir).startswith(str(Path.cwd())) else str(data_dir),
                    "csv_filename_template": "real_binance_public_historical_klines_3y_{symbol}_{timeframe}.csv",
                    "symbols": symbols,
                    "timeframes": ["1h"],
                    "smoke_lookback_days": 360,
                    "full_lookback_days": 360,
                    "minimum_files_loaded_smoke": 2,
                    "minimum_event_labels_smoke": 4,
                },
                "labeling_policy": {
                    "atr_period": 3,
                    "event_step_bars_by_timeframe": {"1h": 10},
                    "max_events_per_cell_smoke": 8,
                    "max_events_per_cell_full": 0,
                    "directions": ["LONG", "SHORT"],
                    "horizon_bars_by_timeframe": {"1h": 5},
                    "tp_atr_multiplier": 2.0,
                    "sl_atr_multiplier": 1.0,
                    "entry_price_policy": "NEXT_BAR_OPEN_AFTER_SIGNAL_CLOSE",
                    "ambiguous_touch_policy": "CONSERVATIVE_STOP_FIRST_AND_FLAG_FOR_REVIEW",
                    "event_source": "UNIFORM_RESEARCH_EVENT_GRID_NOT_STRATEGY_TRIGGER",
                },
                "cost_hurdle_policy": {
                    "round_trip_cost_bps": 20.0,
                    "minimum_extra_edge_bps": 5.0,
                    "required_net_bps": 25.0,
                    "notional_usd_per_event": 100.0,
                },
                "cross_sectional_policy": {
                    "z_score_lookback_bars": 3,
                    "minimum_symbols_per_timestamp": 2,
                },
                "output_policy": {
                    "memory_report_directory": str((root / "memory").relative_to(Path.cwd())) if str(root / "memory").startswith(str(Path.cwd())) else str(root / "memory"),
                    "run_id": "UNIT-TB",
                    "report_filename": "report.json",
                    "event_labels_filename": "labels.csv",
                    "summary_filename": "summary.csv",
                    "symbol_timeframe_summary_filename": "by_cell.csv",
                    "ambiguous_events_filename": "ambiguous.csv",
                },
            }
            # Use paths under the project root for the safe path policy.
            # If tempfile is outside cwd, rewrite to local temporary fixture under tests.
            if Path(config["data_policy"]["source_data_directory"]).is_absolute():
                fixture_root = Path("tests") / "_tmp_professional_tb_fixture"
                if fixture_root.exists():
                    import shutil
                    shutil.rmtree(fixture_root)
                fixture_data = fixture_root / "data"
                fixture_data.mkdir(parents=True)
                for file in data_dir.glob("*.csv"):
                    (fixture_data / file.name).write_text(file.read_text(encoding="utf-8"), encoding="utf-8")
                config["data_policy"]["source_data_directory"] = str(fixture_data)
                config["output_policy"]["memory_report_directory"] = str(fixture_root / "memory")
            report = run_professional_triple_barrier_labeler_smoke(overwrite=True, progress=False, smoke=True, config_override=config)
            self.assertEqual(report["labeling_status"], "PROFESSIONAL_TRIPLE_BARRIER_LABELER_SMOKE_COMPLETED")
            self.assertGreater(report["event_label_count"], 0)
            self.assertFalse(report["network_used"])
            self.assertFalse(report["strategy_runtime_executed"])


if __name__ == "__main__":
    unittest.main()
