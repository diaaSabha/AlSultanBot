
import json
import tempfile
import time
import unittest
from pathlib import Path

from research.live_public_pre_paper_profitability_replay_gate import (
    VERSION,
    LivePublicCandle,
    compute_replay_metrics,
    load_source_r48_8,
    run_live_public_pre_paper_profitability_replay_gate,
    run_frozen_live_public_replay,
)


def _approval_file(root: Path, approved=True) -> Path:
    path = root / "memory" / "operator_signoff_controlled_paper_pilot" / "r48_8_operator_approval_report.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": "0.45.7.48-r48.8-r3",
        "r48_8_passed": approved,
        "operator_signed_off": approved,
        "operator_decision": "APPROVED" if approved else "PENDING",
        "operator_acknowledgements_complete": approved,
        "paper_pilot_approved_now": approved,
        "next_controlled_paper_pilot_start_allowed": approved,
        "paper_pilot_start_allowed": False,
        "paper_trading_gate_open": False,
        "paper_order_created": False,
        "real_order_created": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "max_paper_capital_usd": 10000.0,
        "max_paper_positions": 4,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _candles(symbol="BTCUSDT", n=420, drift=0.0009, wave=0.006, interval="5m"):
    now = int(time.time() * 1000) - n * 300_000
    price = 100.0
    rows = []
    for i in range(n):
        # Alternating pullback + trend sequence to generate closed replay trades.
        impulse = drift + (wave if (i % 18) in (0, 1, 2, 3, 4, 5, 6) else -wave * 0.35)
        new_price = max(1.0, price * (1.0 + impulse))
        high = max(price, new_price) * 1.004
        low = min(price, new_price) * 0.996
        rows.append(LivePublicCandle(symbol=symbol, interval=interval, open_time_ms=now + i * 300_000, close_time_ms=now + (i + 1) * 300_000 - 1, open=price, high=high, low=low, close=new_price, volume=1000.0 + (i % 25) * 10.0))
        price = new_price
    return rows


class R489R1LivePublicReplayGateTests(unittest.TestCase):
    def test_source_approval_loader_requires_operator_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            approval = _approval_file(root, approved=False)
            status = load_source_r48_8(approval)
            self.assertTrue(status.report_loaded)
            self.assertFalse(status.approved_for_separate_start_package)
            self.assertIn("OPERATOR_NOT_SIGNED_OFF", status.blockers)

    def test_replay_generates_closed_trades_from_live_public_candle_fixture(self):
        candles = []
        for symbol in ["BTCUSDT", "ETHUSDT", "BNBUSDT"]:
            candles.extend(_candles(symbol=symbol, n=500))
        trades = run_frozen_live_public_replay(candles)
        metrics = compute_replay_metrics(trades)
        self.assertGreater(metrics.closed_trade_count, 0)
        self.assertTrue(all(t.fee_r > 0 and t.slippage_r > 0 for t in trades))

    def test_gate_held_when_r48_8_approval_missing_even_with_candles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_live_public_pre_paper_profitability_replay_gate(output_dir=root / "out", source_approval_path=root / "missing.json", overwrite_output=True, injected_candles=_candles(), live_public_network_required=False)
            self.assertFalse(report.source_r48_8_report_loaded)
            self.assertFalse(report.replay_gate_passed)
            self.assertIn("SOURCE_R48_8_APPROVAL_REPORT_NOT_FOUND", report.blocker_summary)

    def test_gate_runs_without_network_when_injected_fixture_is_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            approval = _approval_file(root, approved=True)
            candles = []
            for symbol in ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT"]:
                candles.extend(_candles(symbol=symbol, n=500))
            report = run_live_public_pre_paper_profitability_replay_gate(output_dir=root / "out", source_approval_path=approval, overwrite_output=True, injected_candles=candles, live_public_network_required=False)
            self.assertEqual(report.version, VERSION)
            self.assertTrue(report.source_r48_8_approved)
            self.assertFalse(report.private_endpoint_used)
            self.assertFalse(report.order_endpoint_used)
            self.assertFalse(report.real_order_created)
            self.assertFalse(report.paper_trading_started)
            self.assertTrue(report.fees_and_slippage_included)
            self.assertTrue(report.no_parameter_tuning_during_replay)

    def test_boundary_flags_are_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            approval = _approval_file(root, approved=True)
            report = run_live_public_pre_paper_profitability_replay_gate(output_dir=root / "out", source_approval_path=approval, overwrite_output=True, injected_candles=_candles(symbol="BTCUSDT", n=300), live_public_network_required=False)
            self.assertTrue(report.public_data_only)
            self.assertTrue(report.live_public_market_data_used)
            self.assertFalse(report.historical_file_replay_only)
            self.assertFalse(report.api_key_required)
            self.assertFalse(report.api_key_used)
            self.assertFalse(report.private_endpoint_used)
            self.assertFalse(report.signed_request_used)
            self.assertFalse(report.account_endpoint_used)
            self.assertFalse(report.order_endpoint_used)
            self.assertFalse(report.withdrawal_endpoint_used)
            self.assertFalse(report.paper_order_created)
            self.assertFalse(report.real_order_created)
            self.assertFalse(report.live_trading)

    def test_report_artifacts_are_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            approval = _approval_file(root, approved=True)
            report = run_live_public_pre_paper_profitability_replay_gate(output_dir=root / "out", source_approval_path=approval, overwrite_output=True, injected_candles=_candles(symbol="BTCUSDT", n=300), live_public_network_required=False)
            self.assertTrue(Path(report.r48_9_r1_report_path).exists())
            self.assertTrue((root / "out" / "r48_9_r1_replay_trades.csv").exists())
            self.assertTrue((root / "out" / "r48_9_r1_live_public_fetch_manifest.csv").exists())

    def test_no_forbidden_endpoint_text_in_source(self):
        text = Path("research/live_public_pre_paper_profitability_replay_gate.py").read_text(encoding="utf-8")
        forbidden = ["/api/v3/order", "create_order(", "send_order(", "signed_request=True", "api_key_used=True", "live_trading=True", "paper_trading_started=True"]
        for token in forbidden:
            self.assertNotIn(token, text)


if __name__ == "__main__":
    unittest.main()
