from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.market_brain_contracts import (
    BrainDecision,
    BrainInput,
    BrainOutput,
    DriftSnapshot,
    EntryIntelligenceSnapshot,
    RegimeSnapshot,
    ShadowLearningSnapshot,
    foundation_output,
)
from research.market_brain_kernel import MarketBrainKernel, default_manifest, run_market_brain_kernel_source_of_truth


class R480MarketBrainKernelTests(unittest.TestCase):
    def test_foundation_kernel_returns_non_executable_output(self):
        kernel = MarketBrainKernel()
        output = kernel.evaluate(BrainInput(symbol="BTCUSDT", timeframe="1h"))
        self.assertEqual(output.decision, BrainDecision.FOUNDATION_ONLY)
        self.assertFalse(output.runtime_activation_allowed)
        self.assertFalse(output.real_money_allowed)
        self.assertFalse(output.live_trading_allowed)
        self.assertEqual(output.direction.value, "NONE")

    def test_contract_validation_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            BrainInput(symbol="BTC", timeframe="1h").validate()
        with self.assertRaises(ValueError):
            BrainInput(symbol="BTCUSDT", timeframe="2m").validate()
        with self.assertRaises(ValueError):
            BrainInput(symbol="BTCUSDT", timeframe="1h", source="PRIVATE_DATA").validate()

    def test_output_contract_blocks_activation_flags(self):
        output = BrainOutput(decision=BrainDecision.FOUNDATION_ONLY, runtime_activation_allowed=True)
        with self.assertRaises(ValueError):
            output.validate()
        self.assertEqual(foundation_output().decision, BrainDecision.FOUNDATION_ONLY)

    def test_manifest_is_source_of_truth_for_r48_layers(self):
        manifest = default_manifest()
        manifest.validate()
        self.assertEqual(manifest.allowed_timeframes, ("15m", "1h", "4h"))
        self.assertEqual(manifest.active_modules[0], "dynamic_regime_classifier")
        self.assertIn("online_shadow_learning", manifest.active_modules)
        self.assertFalse(manifest.private_connectivity_allowed)
        self.assertFalse(manifest.sizing_activation_allowed)

    def test_individual_snapshots_validate_ranges(self):
        RegimeSnapshot(confidence=1.0).validate()
        DriftSnapshot(kl_divergence=0.0, psi=0.0).validate()
        EntryIntelligenceSnapshot(confidence=0.5, timeframe_alignment_score=0.5, active_timeframes=("15m", "1h")).validate()
        ShadowLearningSnapshot(candidate_count=0).validate()
        with self.assertRaises(ValueError):
            RegimeSnapshot(confidence=1.1).validate()
        with self.assertRaises(ValueError):
            DriftSnapshot(kl_divergence=-0.1).validate()
        with self.assertRaises(ValueError):
            EntryIntelligenceSnapshot(timeframe_alignment_score=1.5).validate()
        with self.assertRaises(ValueError):
            ShadowLearningSnapshot(in_memory_only=False).validate()

    def test_smoke_report_writes_source_of_truth_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "research").mkdir()
            (root / "research" / "market_brain_kernel.py").write_text("# kernel\n", encoding="utf-8")
            (root / "research" / "market_brain_contracts.py").write_text("# contracts\n", encoding="utf-8")
            (root / "research" / "market_brain_constants.py").write_text("# constants\n", encoding="utf-8")
            out = root / "out"
            report = run_market_brain_kernel_source_of_truth(out, overwrite_output=True, project_root=root)
            self.assertTrue(report["source_of_truth_passed"])
            self.assertTrue((out / "r48_0_market_brain_kernel_report.json").exists())
            loaded = json.loads((out / "r48_0_market_brain_kernel_report.json").read_text(encoding="utf-8"))
            self.assertEqual(loaded["r48_0_decision"], "MARKET_BRAIN_KERNEL_SOURCE_OF_TRUTH_READY_FOR_REGIME_CLASSIFIER_REVIEW")
            self.assertFalse(loaded["strategy_logic_created"])
            self.assertFalse(loaded["xgboost_created"])


if __name__ == "__main__":
    unittest.main()
