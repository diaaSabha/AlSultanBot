
import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.bybit_expanded_derivatives_dataset_builder_r55_1 import run_bybit_expanded_derivatives_dataset_builder


def _write_csv(path: Path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for row in rows:
            w.writerow(row)


class R55BybitExpandedDatasetBuilderTests(unittest.TestCase):
    def _make_sources(self, root: Path, symbols=("BTCUSDT", "ETHUSDT"), n=64):
        r53 = root / "r53"
        r55 = root / "r55"
        r53.mkdir(); r55.mkdir()
        (r53 / "r53_0_label_first_signal_quality_rebuild_report.json").write_text(json.dumps({"dataset_contract_passed": True}), encoding="utf-8")
        (r55 / "r55_0_bybit_public_derivatives_historical_data_adapter_report.json").write_text(json.dumps({"source_adapter_contract_passed": True}), encoding="utf-8")
        base = 1_700_000_000_000
        features = []
        oi = []
        account = []
        funding = []
        for sym in symbols:
            for i in range(n):
                ts = base + i * 3_600_000
                features.append({
                    "symbol": sym, "interval": "1h", "row_index": i, "label_time": "", "entry_time": "",
                    "open_time_ms": ts, "close_time_ms": ts + 3_599_999, "entry_open_time_ms": ts + 3_600_000,
                    "close": 100 + i, "long_label": int(i % 3 == 0), "short_label": int(i % 4 == 0),
                    "long_net_r": 1 if i % 3 == 0 else -1, "short_net_r": 1 if i % 4 == 0 else -1,
                    "cost_r_estimate": 0.25, "regime_label": "TREND_BULL", "original_r48_reference_direction": "LONG"
                })
                oi.append({"symbol": sym, "timestamp_ms": ts, "open_interest": 1000 + i, "source": "bybit_open_interest"})
                buy = 0.55 + (i % 5) * 0.01
                sell = 1 - buy
                account.append({"symbol": sym, "timestamp_ms": ts, "long_account_ratio": buy, "short_account_ratio": sell, "long_short_account_ratio": buy / sell, "source": "bybit_account_ratio"})
                if i % 8 == 0:
                    funding.append({"symbol": sym, "timestamp_ms": ts, "funding_rate": 0.0001, "source": "bybit_funding_rate"})
        _write_csv(r53 / "r53_0_label_first_feature_dataset.csv", features, list(features[0].keys()))
        _write_csv(r55 / "r55_0_bybit_open_interest_1h.csv", oi, ["symbol", "timestamp_ms", "open_interest", "source"])
        _write_csv(r55 / "r55_0_bybit_account_ratio_1h.csv", account, ["symbol", "timestamp_ms", "long_account_ratio", "short_account_ratio", "long_short_account_ratio", "source"])
        _write_csv(r55 / "r55_0_bybit_funding_rate.csv", funding, ["symbol", "timestamp_ms", "funding_rate", "source"])
        return r53, r55

    def test_builder_joins_bybit_features_without_network_or_activation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r53, r55 = self._make_sources(root, symbols=("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT"), n=9000)
            out = root / "out"
            report = run_bybit_expanded_derivatives_dataset_builder(r53_source_dir=r53, r55_source_dir=r55, output_dir=out, overwrite_output=True)
            self.assertTrue(report["dataset_contract_passed"])
            self.assertEqual(report["next_step_allowed"], "R55_2_BYBIT_DERIVATIVES_FEATURE_ATTRIBUTION_NO_ACTIVATION")
            self.assertFalse(report["network_used"])
            self.assertFalse(report["paper_start_allowed"])
            self.assertFalse(report["runtime_parameters_published"])
            rows = list(csv.DictReader((out / "r55_1_bybit_expanded_derivatives_feature_dataset.csv").open(encoding="utf-8")))
            self.assertIn("bybit_oi", rows[0])
            self.assertIn("bybit_long_short_account_ratio", rows[0])
            self.assertIn("bybit_funding_rate_8h", rows[0])
            self.assertIn("bybit_oi_price_divergence", rows[0])

    def test_missing_source_report_blocks_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r53, r55 = self._make_sources(root, symbols=("BTCUSDT",), n=20)
            (r55 / "r55_0_bybit_public_derivatives_historical_data_adapter_report.json").unlink()
            report = run_bybit_expanded_derivatives_dataset_builder(r53_source_dir=r53, r55_source_dir=r55, output_dir=root / "out", overwrite_output=True)
            self.assertFalse(report["dataset_contract_passed"])
            self.assertIn("R55_0_REPORT_NOT_LOADED", report["blocker_summary"])

    def test_low_derivative_coverage_blocks_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r53, r55 = self._make_sources(root, symbols=("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT"), n=9000)
            # Remove OI rows to force coverage failure while preserving source report pass.
            _write_csv(r55 / "r55_0_bybit_open_interest_1h.csv", [], ["symbol", "timestamp_ms", "open_interest", "source"])
            report = run_bybit_expanded_derivatives_dataset_builder(r53_source_dir=r53, r55_source_dir=r55, output_dir=root / "out", overwrite_output=True)
            self.assertFalse(report["dataset_contract_passed"])
            self.assertIn("BYBIT_DERIVATIVE_COVERAGE_BELOW_GATE", report["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
