import json
from pathlib import Path
import tempfile
import unittest

from run import read_metrics, write_report


class ReportTests(unittest.TestCase):
    def test_retains_metrics_from_a_failed_load_test(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "summary.json"
            path.write_text(json.dumps({"metrics": {
                "http_reqs": {"count": 20, "rate": 10},
                "http_req_duration": {"p(95)": 502.5},
                "http_req_failed": {"value": 0.05},
                "checks": {"value": 0.95},
                "iterations": {"count": 10},
            }}), encoding="utf-8")
            metrics = read_metrics(path)
            self.assertEqual(metrics["p95"], 502.5)
            self.assertEqual(metrics["failure_rate"], 0.05)
            self.assertEqual(metrics["check_rate"], 0.95)

    def test_report_keeps_failed_example_without_inventing_metrics(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            settings = {"vus": 5, "duration": 30, "p95_ms": 500}
            result = {
                "example": "rust", "repository": "https://example.com",
                "scenario": "Product CRUD lifecycle", "errors": ["Compose: <startup failed>"],
            }
            write_report(output, settings, [result])
            report = (output / "index.html").read_text(encoding="utf-8")
            self.assertIn("0 passed · 1 failed", report)
            self.assertIn("&lt;startup failed&gt;", report)
            self.assertIn('href="rust/run.log"', report)
            self.assertNotIn("rust/summary.json", report)
            structured = json.loads((output / "report.json").read_text(encoding="utf-8"))
            self.assertNotIn("metrics", structured["examples"][0])
