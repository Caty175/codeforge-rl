import csv
import json
import unittest
from reporting import render, totals


class Reports(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(task="a", agent="openai", model="openai/m", status=status,
                          cpu_sec=1, peak_bytes=i, api_calls=2, cost_usd=0.01)
                     for i, status in enumerate(["passed", "failed", "failed", "error"])]
        self.rows.append(dict(task="a", agent="anthropic", model="anthropic/m", status="passed"))

    def test_comparison(self):
        result = json.loads(render(self.rows, "json", 2))
        overall = result["overall"]
        self.assertEqual(overall["success_rate"], 0.5)
        self.assertAlmostEqual(overall["pass@1"], 2/3)
        self.assertAlmostEqual(overall["pass@2"], 2/3)
        self.assertEqual(overall["eligible@2"], 1)
        self.assertEqual(overall["peak_bytes"], 3)
        self.assertEqual(overall["cpu_sec"], 4)
        self.assertEqual(overall["api_calls"], 8)
        self.assertEqual(overall["cost_usd"], 0.04)
        self.assertEqual(overall["priced_runs"], 4)
        self.assertIsNone(result["groups"]["agent"]["anthropic"]["pass@2"])
        self.assertIsNone(totals([])["success_rate"])

    def test_exports(self):
        self.assertIn("66.7%", render(self.rows, "markdown", 2))
        self.assertEqual(len(list(csv.DictReader(render(self.rows, "csv").splitlines()))), 5)
        first = next(csv.DictReader(render(self.rows, "csv", 2, True).splitlines()))
        self.assertEqual(first["group"], "All")
        self.assertEqual(first["eligible@2"], "1")
