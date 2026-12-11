import contextlib
import io
import json
import unittest
from unittest.mock import patch

from grounded import benchmark


class BenchmarkTests(unittest.TestCase):
    def test_suite_has_original_balanced_labels(self):
        counts = {
            label: sum(case.label == label for case in benchmark.CASES) for label in benchmark.LABELS
        }
        self.assertEqual(len(benchmark.CASES), 18)
        self.assertEqual(counts, {"supported": 6, "contradicted": 4, "unsupported": 4, "off_topic": 4})

    def test_scores_single_output_claims_and_counts_false_approvals(self):
        calls = []

        def fake_check(reference, answer, engine):
            calls.append(engine)
            if answer == benchmark.CASES[0].answer:
                return {"claims": [{"verdict": "supported"}], "usage": {"input_tokens": "100"}}
            if answer == benchmark.CASES[1].answer:
                return {
                    "claims": [{"verdict": "supported"}, {"verdict": "unsupported"}],
                    "usage": {"input_tokens": 200},
                }
            if answer == benchmark.CASES[6].answer:
                return {"claims": [{"verdict": "supported"}], "usage": {}}
            return {"claims": [{"verdict": benchmark.CASES[len(calls) - 1].label}], "usage": {}}

        output = io.StringIO()
        with (
            patch.object(benchmark, "check", side_effect=fake_check),
            contextlib.redirect_stdout(output),
        ):
            report = benchmark.benchmark("offline")
        result = report["results"]["offline"]
        self.assertEqual(len(calls), 18)
        self.assertEqual(result["accuracy"], 16 / 18)
        self.assertEqual(result["false_approvals"], 1)
        self.assertEqual(result["input_tokens"], 300)
        self.assertAlmostEqual(result["estimated_input_cost_usd"], 300 * 0.042 / 1_000_000)
        self.assertEqual({row["case"] for row in result["misses"]}, {2, 7})
        self.assertIn("Misses:", output.getvalue())

    def test_failures_are_included_as_misses(self):
        with (
            patch.object(benchmark, "check", side_effect=RuntimeError("offline broke")),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            result = benchmark.benchmark("offline")["results"]["offline"]
        self.assertEqual(result["accuracy"], 0)
        self.assertEqual(len(result["misses"]), 18)
        self.assertEqual(result["misses"][0]["predicted"], "<failure>")
        self.assertIn("offline broke", result["misses"][0]["error"])

    def test_both_engines_and_json_output(self):
        calls = []

        def fake_check(reference, answer, engine):
            calls.append(engine)
            return {"claims": [{"verdict": benchmark.CASES[len(calls) % 18].label}], "usage": {}}

        output = io.StringIO()
        with (
            patch.object(benchmark, "check", side_effect=fake_check),
            contextlib.redirect_stdout(output),
        ):
            report = benchmark.benchmark("both", as_json=True)
        self.assertEqual(set(report["results"]), {"offline", "jev"})
        self.assertEqual(calls.count("offline"), 18)
        self.assertEqual(calls.count("jev"), 18)
        self.assertEqual(len(json.loads(output.getvalue())["results"]), 2)

    def test_rejects_unknown_engine(self):
        with self.assertRaises(ValueError):
            benchmark.benchmark("live")


if __name__ == "__main__":
    unittest.main()
