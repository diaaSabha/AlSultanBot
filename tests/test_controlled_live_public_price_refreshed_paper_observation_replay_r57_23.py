from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data import controlled_live_public_price_refreshed_paper_observation_replay_r57_23 as mod
from tools.audit_r57_23_controlled_live_public_price_refreshed_paper_observation_replay import run_audit


class R57_23PublicPriceRefreshedReplayTests(unittest.TestCase):
    def _seed_source(self, root: Path) -> Path:
        source_dir = root / "memory" / "auto_edge_discovery_engine_r56" / "r57_22_24h_regime_aware_paper_observation_final_attribution"
        source_dir.mkdir(parents=True, exist_ok=True)
        report = {
            "r57_22_passed": True,
            "selected_regime_v2": "EXTREME_BULL",
            "selected_confidence_tier": "LOW",
            "total_allocated_budget_usd": 500.0,
            "total_unrealized_pnl_usd": 33.001005,
            "session_hwm_usd": 33.001005,
            "budget_expansion_allowed_now": False,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "live_trading": False,
            "network_used": False,
        }
        (source_dir / "r57_22_24h_regime_aware_paper_observation_final_attribution_report.json").write_text(json.dumps(report), encoding="utf-8")
        with (source_dir / "r57_22_position_attribution.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["paper_position_id", "symbol", "direction", "regime_v2", "confidence_tier", "applied_budget_usd", "paper_unrealized_pnl_usd", "pnl_contribution_percent", "position_state", "paper_order_request_created", "real_order_request_created"])
            writer.writerow(["R57_19_PAPER_01_BTCUSDT", "BTCUSDT", "LONG", "EXTREME_BULL", "LOW", "250.0", "13.15717", "39.868998", "OPEN_PAPER_OBSERVATION", "False", "False"])
            writer.writerow(["R57_19_PAPER_02_BNBUSDT", "BNBUSDT", "LONG", "EXTREME_BULL", "LOW", "125.0", "6.715795", "20.350274", "OPEN_PAPER_OBSERVATION", "False", "False"])
            writer.writerow(["R57_19_PAPER_03_SOLUSDT", "SOLUSDT", "LONG", "EXTREME_BULL", "LOW", "125.0", "13.12804", "39.780728", "OPEN_PAPER_OBSERVATION", "False", "False"])
        (source_dir / "r57_22_regime_attribution.csv").write_text("regime_v2,confidence_tier\nEXTREME_BULL,LOW\n", encoding="utf-8")
        (source_dir / "r57_22_risk_attribution.csv").write_text("risk_component,status\nHWM,MONITORED\n", encoding="utf-8")
        (source_dir / "r57_22_next_step_recommendation.json").write_text(json.dumps({"budget_expansion_allowed_now": False}), encoding="utf-8")
        return source_dir

    def test_audit_passes(self) -> None:
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_refreshed_replay_outputs_with_local_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = self._seed_source(root)
            out = root / "memory" / "auto_edge_discovery_engine_r56" / mod.OUTPUT_DIR_NAME
            with patch.object(mod, "SOURCE_R57_22_REPORT", src / "r57_22_24h_regime_aware_paper_observation_final_attribution_report.json"), \
                 patch.object(mod, "SOURCE_R57_22_POSITION_ATTRIBUTION", src / "r57_22_position_attribution.csv"), \
                 patch.object(mod, "SOURCE_R57_22_REGIME_ATTRIBUTION", src / "r57_22_regime_attribution.csv"), \
                 patch.object(mod, "SOURCE_R57_22_RISK_ATTRIBUTION", src / "r57_22_risk_attribution.csv"), \
                 patch.object(mod, "SOURCE_R57_22_NEXT_STEP", src / "r57_22_next_step_recommendation.json"), \
                 patch.object(mod, "REFRESHED_PRICE_SNAPSHOT_CSV", out / "r57_23_refreshed_price_snapshot.csv"), \
                 patch.object(mod, "REFRESHED_POSITION_PNL_CSV", out / "r57_23_refreshed_position_pnl.csv"), \
                 patch.object(mod, "FLAT_VS_REFRESHED_ATTRIBUTION_CSV", out / "r57_23_flat_vs_refreshed_attribution.csv"), \
                 patch.object(mod, "HWM_REVIEW_CSV", out / "r57_23_hwm_profit_locking_review.csv"), \
                 patch.object(mod, "CIRCUIT_BREAKER_REVIEW_CSV", out / "r57_23_circuit_breaker_review.csv"), \
                 patch.object(mod, "SAFETY_BOUNDARY_REVIEW_CSV", out / "r57_23_safety_boundary_review.csv"), \
                 patch.object(mod, "NEXT_STEP_RECOMMENDATION_JSON", out / "r57_23_next_step_recommendation.json"), \
                 patch.object(mod, "DASHBOARD_STATUS_JSON", out / "r57_23_dashboard_status.json"), \
                 patch.object(mod, "REPORT_FILE", out / "r57_23_controlled_live_public_price_refreshed_paper_observation_replay_report.json"):
                result = mod.run(output_dir=out, overwrite=True, operator_id="LOCAL_OPERATOR", allow_public_network=False)
            self.assertTrue(result["r57_23_passed"])
            self.assertFalse(result["paper_order_request_created"])
            self.assertFalse(result["real_order_request_created"])
            self.assertFalse(result["live_trading"])
            self.assertFalse(result["budget_expansion_allowed_now"])
            self.assertTrue((out / "r57_23_refreshed_position_pnl.csv").exists())
            with (out / "r57_23_safety_boundary_review.csv").open(encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertTrue(all(str(row["passed"]).lower() == "true" for row in rows))

    def test_public_fetch_path_mocked_without_order_creation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = self._seed_source(root)
            out = root / "memory" / "auto_edge_discovery_engine_r56" / mod.OUTPUT_DIR_NAME
            def fake_fetch(symbol: str, timeout: int = 8) -> dict:
                return {"symbol": symbol, "refreshed_price": mod.REFERENCE_MARK_PRICE_BY_SYMBOL.get(symbol, 1.0), "provider": "binance", "public_route": "/api/v3/ticker/price", "fetch_status": "OK", "latency_ms": 1.0, "error": ""}
            with patch.object(mod, "SOURCE_R57_22_REPORT", src / "r57_22_24h_regime_aware_paper_observation_final_attribution_report.json"), \
                 patch.object(mod, "SOURCE_R57_22_POSITION_ATTRIBUTION", src / "r57_22_position_attribution.csv"), \
                 patch.object(mod, "REFRESHED_PRICE_SNAPSHOT_CSV", out / "r57_23_refreshed_price_snapshot.csv"), \
                 patch.object(mod, "REFRESHED_POSITION_PNL_CSV", out / "r57_23_refreshed_position_pnl.csv"), \
                 patch.object(mod, "FLAT_VS_REFRESHED_ATTRIBUTION_CSV", out / "r57_23_flat_vs_refreshed_attribution.csv"), \
                 patch.object(mod, "HWM_REVIEW_CSV", out / "r57_23_hwm_profit_locking_review.csv"), \
                 patch.object(mod, "CIRCUIT_BREAKER_REVIEW_CSV", out / "r57_23_circuit_breaker_review.csv"), \
                 patch.object(mod, "SAFETY_BOUNDARY_REVIEW_CSV", out / "r57_23_safety_boundary_review.csv"), \
                 patch.object(mod, "NEXT_STEP_RECOMMENDATION_JSON", out / "r57_23_next_step_recommendation.json"), \
                 patch.object(mod, "DASHBOARD_STATUS_JSON", out / "r57_23_dashboard_status.json"), \
                 patch.object(mod, "REPORT_FILE", out / "r57_23_controlled_live_public_price_refreshed_paper_observation_replay_report.json"), \
                 patch.object(mod, "_fetch_public_binance_price", side_effect=fake_fetch):
                result = mod.run(output_dir=out, overwrite=True, operator_id="LOCAL_OPERATOR", allow_public_network=True)
            self.assertTrue(result["network_used"])
            self.assertEqual(result["successful_public_response_count"], 3)
            self.assertFalse(result["paper_order_request_created"])
            self.assertFalse(result["real_order_submitted"])


if __name__ == "__main__":
    unittest.main()
