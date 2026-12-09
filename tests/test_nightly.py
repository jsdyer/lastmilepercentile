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
        n.validate("2026-01-05", [good + [2.5, 100]])
        for rows in (
            [good + [11, 12]],
            [good + [-1, 15]],
            [good + [5, None]],
            [],
            [good, good],
            [good + ["extra"]],
            [good[:3] + [99, 1]],
            [good[:4] + [float("nan")]],
        ):
            with self.assertRaises(ValueError):
                n.validate("2026-01-05", rows)

    def test_saved_day_never_resubmitted(self):
        with patch.object(
            n.Path, "read_text", return_value='{"2026-01-05":[]}'
        ), patch.object(
            n, "post", return_value={"statistics": {"totalBytesProcessed": "123"}}
        ) as p:
            n.collect("2026-01-05", True)
            self.assertEqual(p.call_count, 1)

    def test_billable_request_has_hard_limit_and_rejects_truncation(self):
        results = [
            {"statistics": {"totalBytesProcessed": "123"}},
            {"jobComplete": True, "pageToken": "more"},
        ]
        with patch.object(n.Path, "read_text", return_value="{}"), patch.object(
            n, "post", side_effect=results
        ) as p:
            with self.assertRaises(ValueError):
                n.collect("2026-01-05", True)
            self.assertEqual(
                p.call_args.args[1]["maximumBytesBilled"], str(64 * 1024**3)
            )


class Ideas(unittest.TestCase):
    def test_all_estimates_are_dry_runs(self):
        from scripts import estimate_ideas

        with patch.object(
            n, "post", return_value={"statistics": {"totalBytesProcessed": "100"}}
        ) as send:
            estimate_ideas.preview("2026-12-07")
        self.assertEqual(send.call_count, 8)
        for call in send.call_args_list:
            self.assertEqual(call.args[0], "jobs")
            self.assertIs(call.args[1]["configuration"]["dryRun"], True)
            self.assertFalse(call.args[1]["configuration"]["query"]["useLegacySql"])
