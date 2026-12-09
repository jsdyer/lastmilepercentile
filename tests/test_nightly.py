import unittest
from unittest.mock import patch
from scripts import nightly as n


class Night(unittest.TestCase):
    def test_limits(self):
        with patch.object(
            n,
            "post",
            return_value={"statistics": {"totalBytesProcessed": str(n.CAP + 1)}},
        ) as p:
            with self.assertRaises(ValueError):
                n.collect("2026-01-05", True)
            self.assertEqual(p.call_count, 1)
            self.assertTrue(p.call_args.args[1]["configuration"]["dryRun"])

    def test_preview(self):
        with patch.object(
            n, "post", return_value={"statistics": {"totalBytesProcessed": "120"}}
        ) as p:
            n.collect("2026-01-05", False)
            self.assertEqual(p.call_count, 1)

    def test_public(self):
        good = ["NS", "Halifax", 123, 100, 10.4]
        n.validate("2026-01-05", [good])
        for rows in (
            [],
            [good, good],
            [good + ["extra"]],
            [good[:3] + [99, 1]],
            [good[:4] + [float("nan")]],
        ):
            with self.assertRaises(ValueError):
                n.validate("2026-01-05", rows)
