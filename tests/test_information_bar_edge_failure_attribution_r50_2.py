import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.information_bar_edge_failure_attribution_r50_2 import (
    EXPECTED_CANDIDATE_COUNT,
    run_information_bar_edge_failure_attribution,
)

CANDIDATES = [
    ("ADAUSDT", "dollar_imbalance", 1, "R50_1_COST_AWARE_DOLLAR_IMPULSE_MAKER"),
    ("ADAUSDT", "volume_imbalance", 2, "R50_1_OFI_FRACDIFF_VOL_CONFIRMED_MAKER"),
    ("ADAUSDT", "tick_imbalance", 3, "R50_1_FRACDIFF_EVENT_TREND_FILTER"),
    ("LINKUSDT", "volume_imbalance", 4, "R50_1_OFI_FRACDIFF_VOL_CONFIRMED_MAKER"),
    ("LINKUSDT", "dollar_imbalance", 5, "R50_1_COST_AWARE_DOLLAR_IMPULSE_MAKER"),
]


def write_csv(path: Path, rows, fieldnames):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def build_fixture(root: Path, missing_decisions: bool = False):
    r50 = root / "r50_1"
    r50.mkdir(parents=True, exist_ok=True)
    event_rows_path = root / "events.csv"

    report = {
        "r50_1_status": "INSTITUTIONAL_INFORMATION_BAR_EDGE_REDESIGN_COMPLETED",
        "r50_1_decision": "EDGE_REDESIGN_HELD_EDGE_NOT_PROVEN_NO_RUNTIME_CHANGE",
        "r50_1_passed": False,
        "surviving_candidates_count": 0,
        "failed_candidates_count": 5,
    }
    (r50 / "r50_1_information_bar_edge_redesign_report.json").write_text(json.dumps(report), encoding="utf-8")

    summary_rows = []
    trade_rows = []
    decision_rows = []
    event_rows = []

    for sym, bt, rank, name in CANDIDATES:
        pnl_gross = -50.0 - rank
        pnl_net = pnl_gross - 8.0
        summary_rows.append({
            "symbol": sym,
            "bar_type": bt,
            "candidate_rank": rank,
            "candidate_name": name,
            "source_candidate_name": "SRC",
            "trade_count": 30,
            "gross_win_rate_percent": 40.0,
            "post_cost_net_win_rate_percent": 38.0,
            "pnl_gross_usd": pnl_gross,
            "friction_total_usd": 8.0,
            "pnl_net_usd": pnl_net,
            "cost_drag_percent": 8.5,
            "status": "FAILED_NO_DIRECTIONAL_EDGE",
        })
        price = 100.0 + rank
        for i in range(70):
            # downward drift despite long-ish OFI to create directional failure diagnostics
            close = price - i * 0.05
            event_rows.append({
                "symbol": sym,
                "bar_type": bt,
                "bar_id": i,
                "end_time_ms": 1000 + i,
                "close": round(close, 8),
            })
        for i in range(30):
            direction = "LONG" if i % 2 == 0 else "SHORT"
            pnl_g = -1.0 if direction == "LONG" else 0.2
            pnl_n = pnl_g - 0.2
            signal_bar_id = i + 1
            trade_rows.append({
                "symbol": sym,
                "bar_type": bt,
                "candidate_rank": rank,
                "candidate_name": name,
                "signal_bar_id": signal_bar_id,
                "signal_event_time_ms": 1000 + signal_bar_id,
                "direction": direction,
                "decision_price": 100.0,
                "execution_vwap": 100.0,
                "exit_price": 99.9 if direction == "LONG" else 99.8,
                "simulated_size_quantity": 10,
                "pnl_gross_usd": pnl_g,
                "pnl_net_usd": pnl_n,
                "friction_total_usd": 0.2,
                "alpha_confidence": 0.9,
                "expected_move_bps": 120,
                "expected_cost_drag_percent": 2.0,
                "ofi_score": 0.8 if direction == "LONG" else -0.8,
                "fracdiff_score": 1.0,
                "volatility_regime_score": 0.9,
                "adverse_selection_score": 0.6 if i % 3 == 0 else 0.1,
                "maker_fill_probability": 0.6 if i % 4 == 0 else 0.8,
                "adverse_selection_cost_usd": 0.03,
            })
        if not missing_decisions:
            for i in range(40):
                decision_rows.append({
                    "symbol": sym,
                    "bar_type": bt,
                    "candidate_rank": rank,
                    "signal_bar_id": i,
                    "signal_event_time_ms": 1000 + i,
                    "direction": "LONG",
                    "alpha_gate_passed": "True" if i < 10 else "False",
                    "block_reason": "" if i < 10 else "OFI_FRACDIFF_NOT_ALIGNED;ADVERSE_SELECTION_FILTER_BLOCKED",
                    "ofi_score": 0.8,
                    "fracdiff_score": 1.0,
                    "volatility_regime_score": 0.9,
                    "alpha_confidence": 0.9,
                })

    write_csv(r50 / "r50_1_candidate_redesign_survival_summary.csv", summary_rows, [
        "symbol", "bar_type", "candidate_rank", "candidate_name", "source_candidate_name", "trade_count",
        "gross_win_rate_percent", "post_cost_net_win_rate_percent", "pnl_gross_usd", "friction_total_usd", "pnl_net_usd",
        "cost_drag_percent", "status",
    ])
    write_csv(r50 / "r50_1_redesigned_alpha_replay_trades.csv", trade_rows, [
        "symbol", "bar_type", "candidate_rank", "candidate_name", "signal_bar_id", "signal_event_time_ms", "direction",
        "decision_price", "execution_vwap", "exit_price", "simulated_size_quantity", "pnl_gross_usd", "pnl_net_usd",
        "friction_total_usd", "alpha_confidence", "expected_move_bps", "expected_cost_drag_percent", "ofi_score",
        "fracdiff_score", "volatility_regime_score", "adverse_selection_score", "maker_fill_probability", "adverse_selection_cost_usd",
    ])
    if not missing_decisions:
        write_csv(r50 / "r50_1_alpha_gate_decisions.csv", decision_rows, [
            "symbol", "bar_type", "candidate_rank", "signal_bar_id", "signal_event_time_ms", "direction", "alpha_gate_passed",
            "block_reason", "ofi_score", "fracdiff_score", "volatility_regime_score", "alpha_confidence",
        ])
    else:
        write_csv(r50 / "r50_1_alpha_gate_decisions.csv", [], [
            "symbol", "bar_type", "candidate_rank", "direction", "alpha_gate_passed", "block_reason", "ofi_score", "fracdiff_score", "volatility_regime_score",
        ])

    write_csv(event_rows_path, event_rows, ["symbol", "bar_type", "bar_id", "end_time_ms", "close"])
    return r50, event_rows_path


class R502AttributionTests(unittest.TestCase):
    def run_fixture(self, missing_decisions: bool = False):
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        r50, events = build_fixture(root, missing_decisions=missing_decisions)
        out = root / "out"
        report = run_information_bar_edge_failure_attribution(
            r50_1_report_path=r50 / "r50_1_information_bar_edge_redesign_report.json",
            r50_1_summary_path=r50 / "r50_1_candidate_redesign_survival_summary.csv",
            r50_1_trades_path=r50 / "r50_1_redesigned_alpha_replay_trades.csv",
            r50_1_decisions_path=r50 / "r50_1_alpha_gate_decisions.csv",
            event_rows_path=events,
            output_dir=out,
            overwrite_output=True,
            progress=False,
        )
        return tmp, out, report

    def test_runs_and_passes_as_diagnostic(self):
        tmp, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        self.assertTrue(report["r50_2_passed"])
        self.assertEqual(report["candidate_count"], EXPECTED_CANDIDATE_COUNT)
        self.assertTrue(report["directional_signal_diagnostics_created"])
        self.assertEqual(report["redesign_created"], False)

    def test_creates_required_artifacts(self):
        tmp, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        for name in [
            "r50_2_information_bar_edge_failure_attribution_report.json",
            "r50_2_console_diagnostic_summary.txt",
            "r50_2_candidate_failure_attribution.csv",
            "r50_2_directional_signal_diagnostics.csv",
            "r50_2_alpha_gate_failure_breakdown.csv",
            "r50_2_horizon_diagnostic.csv",
            "r50_2_regime_breakdown.csv",
            "r50_2_adverse_selection_postmortem.csv",
            "r50_2_integrity_audit.csv",
            "r50_2_source_status.csv",
        ]:
            self.assertTrue((out / name).exists(), name)

    def test_no_tuning_and_no_orders(self):
        tmp, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        self.assertFalse(report["grid_search_allowed"])
        self.assertFalse(report["threshold_tuning_allowed"])
        self.assertFalse(report["parameter_tuning_used"])
        self.assertFalse(report["order_intent_created"])
        self.assertFalse(report["paper_trading_started"])

    def test_candidate_attribution_root_cause(self):
        tmp, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        with (out / "r50_2_candidate_failure_attribution.csv").open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r["primary_root_cause"] == "DIRECTIONAL_ALPHA_INVERSION_OR_LAG" for r in rows))

    def test_alpha_gate_breakdown(self):
        tmp, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        with (out / "r50_2_alpha_gate_failure_breakdown.csv").open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertTrue(any(r["block_reason"] == "OFI_FRACDIFF_NOT_ALIGNED" for r in rows))
        self.assertTrue(any(r["block_reason"] == "ADVERSE_SELECTION_FILTER_BLOCKED" for r in rows))

    def test_horizon_diagnostic_is_diagnostic_only(self):
        tmp, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        with (out / "r50_2_horizon_diagnostic.csv").open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertTrue(rows)
        self.assertTrue(all(r["horizon_diagnostic_only"] == "True" for r in rows))
        self.assertTrue(all(r["selected_for_runtime"] == "False" for r in rows))

    def test_missing_decisions_blocks(self):
        tmp, out, report = self.run_fixture(missing_decisions=True)
        self.addCleanup(tmp.cleanup)
        self.assertFalse(report["r50_2_passed"])
        self.assertIn("R50_1_ALPHA_GATE_DECISIONS_MISSING_OR_INVALID", report["source_blockers"])

    def test_integrity_audit_passes(self):
        tmp, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        with (out / "r50_2_integrity_audit.csv").open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertTrue(rows)
        self.assertTrue(all(r["passed"] == "True" for r in rows))

    def test_console_contains_final_verdict(self):
        tmp, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        text = (out / "r50_2_console_diagnostic_summary.txt").read_text(encoding="utf-8")
        self.assertIn("--- FINAL VERDICT ---", text)
        self.assertIn("diagnostic_mode=FAILURE_ATTRIBUTION_ONLY", text)


if __name__ == "__main__":
    unittest.main()
