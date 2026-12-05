import json
import tempfile
import unittest
from pathlib import Path

from scripts.run_retrieval_benchmark import run_benchmark, validate_cases


class BenchmarkRunnerTests(unittest.TestCase):
    def test_runner_is_reproducible_and_reports_hard_negatives(self):
        root = Path(__file__).resolve().parents[1]
        dataset_path = root / "benchmarks" / "retrieval_cases.json"
        user_store_path = root / "data" / "memories.json"
        user_store_before = user_store_path.read_bytes() if user_store_path.exists() else None

        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            first_report_path = temp / "first.json"
            second_report_path = temp / "second.json"

            first = run_benchmark(dataset_path, first_report_path)
            second = run_benchmark(dataset_path, second_report_path)

            self.assertEqual(first, second)
            self.assertEqual(first["total_fixtures"], 22)
            self.assertEqual(first["total_queries"], 71)
            self.assertEqual(first["hard_negative_checks"]["total_labels"], 16)
            self.assertEqual(first["hard_negative_checks"]["retrieved"], 0)
            self.assertEqual(first["hard_negative_checks"]["retrieval_rate"], 0.0)
            self.assertEqual(first["aggregate_metrics"]["top1_accuracy"], 1.0)
            self.assertTrue(all(case["hard_negative_hits"] == 0 for case in first["cases"]))
            self.assertEqual(first["empty_result_checks"]["accuracy"], 1.0)
            self.assertEqual(json.loads(first_report_path.read_text()), first)

        user_store_after = user_store_path.read_bytes() if user_store_path.exists() else None
        self.assertEqual(user_store_after, user_store_before)

    def test_case_validation_rejects_relevant_hard_negative_overlap(self):
        with self.assertRaisesRegex(ValueError, "both relevant and hard negatives"):
            validate_cases(
                [{
                    "id": "BAD-01",
                    "expects_no_answer": False,
                    "relevant_keys": ["memory-a"],
                    "hard_negative_keys": ["memory-a"],
                }],
                {"memory-a": "memory-id-a"},
            )


if __name__ == "__main__":
    unittest.main()
