
import json
import tempfile
import unittest
from pathlib import Path

from research.bybit_derivatives_controlled_public_paper_observation_runner_r55_7 import (
    APPROVED_SIGNAL_FAMILY,
    run_bybit_derivatives_controlled_public_paper_observation_runner,
)


def _make_source(base: Path, approved: bool = True) -> Path:
    src = base / "source_r55_6"
    src.mkdir(parents=True, exist_ok=True)
    (src / "r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation_report.json").write_text(json.dumps({
        "operator_signed_off": approved,
        "controlled_paper_observation_allowed_now": approved,
        "virtual_paper_observation_started": approved,
        "approved_source_signal_family": APPROVED_SIGNAL_FAMILY,
        "max_paper_capital_usd": 10000,
        "max_paper_positions": 1,
    }), encoding="utf-8")
    (src / "r55_6_signal_policy.json").write_text(json.dumps({
        "approved_signal_family": APPROVED_SIGNAL_FAMILY,
        "approved_source_signal_direction": "SHORT",
    }), encoding="utf-8")
    (src / "r55_6_controlled_paper_observation_contract.json").write_text(json.dumps({
        "max_paper_capital_usd": 10000,
        "max_paper_positions": 1,
    }), encoding="utf-8")
    return src


def _fake_bybit_getter(url, params):
    symbol = params.get("symbol", "BTCUSDT")
    if "/v5/market/kline" in url:
        rows = []
        base = 1700000000000
        price = 100.0
        for i in range(220):
            # stable section then volatility expansion to trigger VOLATILE_TRANSITION proxy
            inc = 0.001 if i < 200 else (0.35 if i % 2 == 0 else -0.28)
            open_p = price
            close_p = max(1.0, price + inc)
            high = max(open_p, close_p) + 0.2
            low = min(open_p, close_p) - 0.2
            rows.append([str(base + i * 3600000), str(open_p), str(high), str(low), str(close_p), "1000", "100000"])
            price = close_p
        return {"retCode": 0, "result": {"list": rows}}
    if "/v5/market/open-interest" in url:
        base = 1700000000000
        rows = [{"timestamp": str(base + i * 3600000), "openInterest": str(1000000 + i * 1000)} for i in range(200)]
        return {"retCode": 0, "result": {"list": rows}}
    if "/v5/market/account-ratio" in url:
        base = 1700000000000
        rows = [{"timestamp": str(base + i * 3600000), "buyRatio": "0.6", "sellRatio": "0.4"} for i in range(200)]
        return {"retCode": 0, "result": {"list": rows}}
    if "/v5/market/funding/history" in url:
        base = 1700000000000
        rows = []
        for i in range(200):
            rate = 0.00005
            if i == 199:
                rate = 0.0012
            rows.append({"fundingRateTimestamp": str(base + i * 8 * 3600000), "fundingRate": str(rate)})
        return {"retCode": 0, "result": {"list": rows}}
    return {"retCode": 10001, "retMsg": "unknown"}


class R557ControlledPaperObservationRunnerTests(unittest.TestCase):
    def test_approved_runner_creates_virtual_observation_without_orders(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = _make_source(root, approved=True)
            out = root / "out"
            report = run_bybit_derivatives_controlled_public_paper_observation_runner(
                source_r55_6_dir=src,
                output_dir=out,
                symbols=["BTCUSDT"],
                overwrite_output=True,
                http_getter=_fake_bybit_getter,
            )
            self.assertTrue(report["controlled_public_paper_observation_runner_passed"])
            self.assertEqual(report["qualified_signal_count"], 1)
            self.assertEqual(report["new_observation_count"], 1)
            self.assertFalse(report["paper_order_created"])
            self.assertFalse(report["real_order_created"])
            self.assertFalse(report["runtime_parameters_published"])
            ledger = out / "r55_7_controlled_paper_observation_ledger.csv"
            self.assertTrue(ledger.exists())
            self.assertIn("OPEN_VIRTUAL_OBSERVATION", ledger.read_text(encoding="utf-8"))

    def test_duplicate_observation_not_readded(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = _make_source(root, approved=True)
            out = root / "out"
            first = run_bybit_derivatives_controlled_public_paper_observation_runner(
                source_r55_6_dir=src,
                output_dir=out,
                symbols=["BTCUSDT"],
                overwrite_output=True,
                http_getter=_fake_bybit_getter,
            )
            second = run_bybit_derivatives_controlled_public_paper_observation_runner(
                source_r55_6_dir=src,
                output_dir=out,
                symbols=["BTCUSDT"],
                overwrite_output=True,
                http_getter=_fake_bybit_getter,
            )
            self.assertEqual(first["total_observation_ledger_count"], 1)
            self.assertEqual(second["new_observation_count"], 0)
            self.assertEqual(second["duplicate_observation_count"], 1)
            self.assertEqual(second["total_observation_ledger_count"], 1)

    def test_unapproved_source_holds(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = _make_source(root, approved=False)
            out = root / "out"
            report = run_bybit_derivatives_controlled_public_paper_observation_runner(
                source_r55_6_dir=src,
                output_dir=out,
                symbols=["BTCUSDT"],
                overwrite_output=True,
                http_getter=_fake_bybit_getter,
            )
            self.assertFalse(report["controlled_public_paper_observation_runner_passed"])
            self.assertIn("OPERATOR_SIGNOFF_NOT_APPROVED", report["blocker_summary"])
            self.assertEqual(report["new_observation_count"], 0)
            self.assertFalse(report["paper_order_created"])
            self.assertFalse(report["real_order_created"])


if __name__ == "__main__":
    unittest.main()
