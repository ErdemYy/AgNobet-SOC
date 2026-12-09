"""Exercise the demo budget without forcing real Windows resource pressure."""

from dataclasses import replace
import unittest
from unittest.mock import patch

from windows_budget import GIB, MIB, BudgetError, Snapshot, admit, keep_running, startup_window


class BudgetTests(unittest.TestCase):
    sample = Snapshot(4 * GIB, 4 * GIB, 4 * GIB, 100, 200)

    def next(self, **changes):
        return replace(self.sample, idle=180, total=300, **changes)

    def test_measured_admission_below_six_gib(self):
        admit(self.sample, self.next())

    def test_separate_ram_commit_and_disk_rejections(self):
        for field, amount, reason in (
            ("ram", 2 * GIB, "RAM"), ("commit", GIB, "commit"), ("disk", 256 * MIB, "512 MiB"),
        ):
            with self.subTest(field=field), self.assertRaisesRegex(BudgetError, reason):
                admit(self.sample, self.next(**{field: amount}))

    def test_excessive_cpu_load_is_rejected(self):
        with self.assertRaisesRegex(BudgetError, "CPU"):
            admit(self.sample, replace(self.sample, idle=102, total=300))

    def test_watching_a_shrinking_reserve_fails_closed(self):
        with self.assertRaisesRegex(BudgetError, "güvenli"):
            keep_running(self.next(ram=GIB))
        with self.assertRaisesRegex(BudgetError, "Disk"):
            keep_running(self.next(disk=1))

    def test_startup_retries_transient_cpu_sample_and_rejects_missing_evidence(self):
        with patch("windows_budget.time.sleep"), patch(
            "windows_budget.snapshot", side_effect=[self.sample, self.sample, self.next()]
        ):
            self.assertEqual(startup_window(None), (self.sample, self.next()))
        with patch("windows_budget.time.sleep"), patch("windows_budget.snapshot", return_value=self.sample):
            with self.assertRaisesRegex(BudgetError, "Kararlı"):
                startup_window(None)


if __name__ == "__main__":
    unittest.main()
