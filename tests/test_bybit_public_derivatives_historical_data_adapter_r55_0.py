import json
import tempfile
import unittest
from pathlib import Path

from research.bybit_public_derivatives_historical_data_adapter_r55_0 import (
    ACCOUNT_RATIO_ENDPOINT,
    FUNDING_ENDPOINT,
    OPEN_INTEREST_ENDPOINT,
    run_bybit_public_derivatives_historical_data_adapter,
)


def _fake_bybit_getter(url, params):
    symbol = params.get("symbol", "BTCUSDT")
    start = int(params.get("startTime", 0))
    limit = int(params.get("limit", 10))
    if url.endswith(OPEN_INTEREST_ENDPOINT):
        rows = []
        for i in range(limit):
            rows.append({"symbol": symbol, "openInterest": str(1000 + i), "timestamp": str(start + i * 3600000)})
        return {"retCode": 0, "retMsg": "OK", "result": {"list": rows, "nextPageCursor": ""}}
    if url.endswith(ACCOUNT_RATIO_ENDPOINT):
        rows = []
        for i in range(limit):
            rows.append({"symbol": symbol, "buyRatio": "0.55", "sellRatio": "0.45", "timestamp": str(start + i * 3600000)})
        return {"retCode": 0, "retMsg": "OK", "result": {"list": rows, "nextPageCursor": ""}}
    if url.endswith(FUNDING_ENDPOINT):
        rows = []
        for i in range(min(limit, 3)):
            rows.append({"symbol": symbol, "fundingRate": "0.0001", "fundingRateTimestamp": str(start + i * 8 * 3600000)})
        return {"retCode": 0, "retMsg": "OK", "result": {"list": rows}}
    return {"retCode": 10001, "retMsg": "unknown", "result": {"list": []}}


class R55BybitAdapterTests(unittest.TestCase):
    def test_adapter_writes_public_derivatives_files_without_api_key(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "out"
            report = run_bybit_public_derivatives_historical_data_adapter(
                output_dir=out,
                symbols=["BTCUSDT", "ETHUSDT"],
                target_days=1,
                end_ms=1710000000000,
                overwrite_output=True,
                http_getter=_fake_bybit_getter,
            )
            self.assertEqual(report["r55_0_status"], "BYBIT_PUBLIC_DERIVATIVES_HISTORICAL_DATA_ADAPTER_COMPLETED")
            self.assertFalse(report["api_key_required"])
            self.assertFalse(report["api_key_loaded"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["paper_start_allowed"])
            self.assertTrue((out / "r55_0_bybit_open_interest_1h.csv").exists())
            self.assertTrue((out / "r55_0_bybit_account_ratio_1h.csv").exists())
            self.assertTrue((out / "r55_0_bybit_funding_rate.csv").exists())
            self.assertEqual(report["fetch_failure_count"], 0)

    def test_failed_public_fetch_blocks_contract(self):
        def failing_getter(url, params):
            return {"retCode": 10006, "retMsg": "rate limit", "result": {"list": []}}
        with tempfile.TemporaryDirectory() as d:
            report = run_bybit_public_derivatives_historical_data_adapter(
                output_dir=Path(d),
                symbols=["BTCUSDT"],
                target_days=1,
                end_ms=1710000000000,
                overwrite_output=True,
                http_getter=failing_getter,
            )
            self.assertFalse(report["source_adapter_contract_passed"])
            self.assertIn("BYBIT_PUBLIC_FETCH_FAILURES", report["blocker_summary"])
            self.assertEqual(report["next_step_allowed"], "R55_0A_BYBIT_SOURCE_COVERAGE_REMEDIATION_NO_ACTIVATION")

    def test_report_is_reused_without_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            first = run_bybit_public_derivatives_historical_data_adapter(
                output_dir=out,
                symbols=["BTCUSDT"],
                target_days=1,
                end_ms=1710000000000,
                overwrite_output=True,
                http_getter=_fake_bybit_getter,
            )
            second = run_bybit_public_derivatives_historical_data_adapter(
                output_dir=out,
                symbols=["BTCUSDT"],
                target_days=1,
                end_ms=1710000000000,
                overwrite_output=False,
                http_getter=lambda url, params: (_ for _ in ()).throw(RuntimeError("should not be called")),
            )
            self.assertEqual(first["version"], second["version"])
            self.assertEqual(first["r55_0_status"], second["r55_0_status"])


if __name__ == "__main__":
    unittest.main()
