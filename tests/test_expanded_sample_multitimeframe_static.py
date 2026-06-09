import unittest

from tools.audit_expanded_sample_multitimeframe_validation import audit
from research.expanded_sample_multitimeframe_constants import (
    REAL_DATA_ONLY,
    VIRTUAL_TRADER_ONLY,
    REAL_MONEY_EXECUTION_ENABLED,
    REAL_ORDER_REQUEST_CREATED,
    LIVE_TRADING_ENABLED,
    API_KEY_REQUIRED,
)


class ExpandedSampleMultiTimeframeStaticTests(unittest.TestCase):
    def test_audit_passes(self):
        report = audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_governance_flags_are_locked(self):
        self.assertTrue(REAL_DATA_ONLY)
        self.assertTrue(VIRTUAL_TRADER_ONLY)
        self.assertFalse(REAL_MONEY_EXECUTION_ENABLED)
        self.assertFalse(REAL_ORDER_REQUEST_CREATED)
        self.assertFalse(LIVE_TRADING_ENABLED)
        self.assertFalse(API_KEY_REQUIRED)

    def test_engine_exports_runner(self):
        from research.expanded_sample_multitimeframe_engine import run_expanded_sample_multitimeframe_validation
        self.assertTrue(callable(run_expanded_sample_multitimeframe_validation))

    def test_discovery_function_exists(self):
        from research.expanded_sample_multitimeframe_engine import discover_candle_files
        self.assertTrue(callable(discover_candle_files))


if __name__ == "__main__":
    unittest.main()
