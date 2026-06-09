import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data import r60_18_hf10_continuous_supervisor as sup
from tools.audit_r60_18_hf10_continuous_supervisor import run_audit


class R6018HF10ContinuousSupervisorTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_child_args_include_strict_allocation(self):
        args = sup.parse_args(["--run-hours", "1", "--cycle-run-hours", "0.01", "--allocation-usd", "29.4"])
        cmd = sup.build_child_args(args, 0.01)
        joined = " ".join(cmd)
        self.assertIn("data.virtual_paper_observation_runner_r60_18", joined)
        self.assertIn("--strict-only", cmd)
        self.assertIn("--allocation-usd", cmd)
        self.assertIn("29.4", cmd)

    def test_lock_lifecycle(self):
        with tempfile.TemporaryDirectory() as td:
            lock = Path(td) / "lock.json"
            with mock.patch("data.r60_18_hf10_continuous_supervisor.LOCK_PATH", lock), \
                 mock.patch("data.r60_18_hf10_continuous_supervisor.MEMORY_DIR", Path(td)):
                sup.acquire_lock(force=False)
                self.assertTrue(lock.exists())
                sup.release_lock()
                self.assertFalse(lock.exists())

    def test_write_and_read_json(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "x" / "status.json"
            sup.write_json(path, {"a": 1})
            self.assertEqual(sup.read_json(path)["a"], 1)


if __name__ == "__main__":
    unittest.main()
