
import tempfile
import unittest
from pathlib import Path

from src.benchmark import evaluate_retrieval_benchmark
from src.memory_engine import MemoryStore


class RetrievalBenchmarkTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = MemoryStore(
            Path(self.tmp.name) / "memories.json"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_benchmark_aggregates_multiple_queries(self):
        first = self.store.add(
            "RetailIQ",
            "model",
            "Delivery risk prediction",
            "analytics",
            "2026-01-01",
            "project notes",
            0.9,
        )["memory"]

        second = self.store.add(
            "Driver Detection",
            "model",
            "Eye closure classification",
            "computer vision",
            "2026-01-01",
            "project notes",
            0.9,
        )["memory"]

        cases = [
            {
                "name": "Direct factual retrieval",
                "query": "RetailIQ delivery risk prediction",
                "relevant_ids": {first.memory_id},
            },
            {
                "name": "Second factual retrieval",
                "query": "Driver Detection eye closure classification",
                "relevant_ids": {second.memory_id},
            },
        ]

        result = evaluate_retrieval_benchmark(
            self.store,
            cases,
            k=3,
        )

        self.assertEqual(result["total_queries"], 2)
        self.assertEqual(result["ranking_query_count"], 2)
        self.assertEqual(result["empty_result_query_count"], 0)

        self.assertEqual(
            result["aggregate_metrics"]["mean_reciprocal_rank"],
            1.0,
        )

    def test_temporal_retrieval_uses_correct_memory(self):
        old = self.store.add(
            "Server A",
            "runtime",
            "Python 3.10",
            "",
            "2025-01-01",
            "infrastructure",
            0.9,
        )["memory"]

        current = self.store.add(
            "Server A",
            "runtime",
            "Python 3.12",
            "",
            "2026-01-01",
            "infrastructure",
            0.95,
        )["memory"]

        cases = [
            {
                "name": "Historical runtime",
                "query": "Server A runtime Python",
                "relevant_ids": {old.memory_id},
                "on_date": "2025-06-01",
            },
            {
                "name": "Current runtime",
                "query": "Server A runtime Python",
                "relevant_ids": {current.memory_id},
                "on_date": "2026-06-01",
            },
        ]

        result = evaluate_retrieval_benchmark(
            self.store,
            cases,
            k=3,
        )

        self.assertEqual(
            result["query_results"][0]["retrieved_ids"][0],
            old.memory_id,
        )
        self.assertEqual(
            result["query_results"][1]["retrieved_ids"][0],
            current.memory_id,
        )

    def test_conflicting_memories_are_both_relevant(self):
        first = self.store.add(
            "Database A",
            "version",
            "Version 14",
            "production",
            "2026-01-01",
            "deployment record",
            0.9,
        )["memory"]

        second = self.store.add(
            "Database A",
            "version",
            "Version 15",
            "production",
            "2026-01-01",
            "migration record",
            0.95,
        )["memory"]

        cases = [
            {
                "name": "Unresolved version conflict",
                "query": "Database A version production",
                "relevant_ids": {
                    first.memory_id,
                    second.memory_id,
                },
            }
        ]

        result = evaluate_retrieval_benchmark(
            self.store,
            cases,
            k=3,
        )

        retrieved = set(
            result["query_results"][0]["retrieved_ids"]
        )

        self.assertTrue(
            {first.memory_id, second.memory_id}.issubset(retrieved)
        )

    def test_no_answer_query_is_reported_separately(self):
        self.store.add(
            "RetailIQ",
            "model",
            "Delivery risk prediction",
            "",
            "2026-01-01",
            "project notes",
            0.9,
        )

        cases = [
            {
                "name": "Unrelated query",
                "query": "Astronomy black holes",
                "relevant_ids": set(),
            }
        ]

        result = evaluate_retrieval_benchmark(
            self.store,
            cases,
            k=3,
        )

        self.assertEqual(result["ranking_query_count"], 0)
        self.assertEqual(result["empty_result_query_count"], 1)
        self.assertEqual(
            result["empty_result_checks"]["passed"],
            1,
        )
        self.assertEqual(
            result["empty_result_checks"]["accuracy"],
            1.0,
        )
        self.assertEqual(result["aggregate_metrics"], {})

    
    def test_context_aware_benchmark_retrieval(self):
        analytics = self.store.add(
            "Project A",
            "status",
            "Analytics dashboard completed",
            "analytics",
            "2026-01-01",
            "project notes",
            0.9,
        )["memory"]

        development = self.store.add(
            "Project A",
            "status",
            "Development dashboard pending",
            "development",
            "2026-01-01",
            "project notes",
            0.9,
        )["memory"]

        cases = [
            {
                "name": "Analytics context",
                "query": "Project A status dashboard",
                "context": "analytics",
                "relevant_ids": {analytics.memory_id},
            }
        ]

        result = evaluate_retrieval_benchmark(
            self.store,
            cases,
            k=3,
        )

        retrieved = set(
            result["query_results"][0]["retrieved_ids"]
        )

        self.assertIn(analytics.memory_id, retrieved)
        self.assertNotIn(development.memory_id, retrieved)

    def test_invalid_k_is_rejected(self):
        cases = [
            {
                "query": "RetailIQ delivery risk",
                "relevant_ids": set(),
            }
        ]

        for invalid_k in [0, -1, True, 1.5]:
            with self.subTest(k=invalid_k):
                with self.assertRaises(ValueError):
                    evaluate_retrieval_benchmark(
                        self.store,
                        cases,
                        k=invalid_k,
                    )

    def test_invalid_relevant_ids_are_rejected(self):
        invalid_values = [None, "memory-1", 123]

        for invalid_value in invalid_values:
            with self.subTest(value=invalid_value):
                cases = [
                    {
                        "query": "RetailIQ delivery risk",
                        "relevant_ids": invalid_value,
                    }
                ]

                with self.assertRaises(ValueError):
                    evaluate_retrieval_benchmark(
                        self.store,
                        cases,
                    )

    def test_empty_query_is_rejected(self):
        cases = [
            {
                "query": "   ",
                "relevant_ids": set(),
            }
        ]

        with self.assertRaises(ValueError):
            evaluate_retrieval_benchmark(
                self.store,
                cases,
            )

    
    def test_unknown_relevant_memory_id_is_rejected(self):
        cases = [
            {
                "query": "RetailIQ delivery risk",
                "relevant_ids": {"unknown-memory-id"},
            }
        ]

        with self.assertRaisesRegex(ValueError, "Unknown relevant"):
            evaluate_retrieval_benchmark(self.store, cases)

    def test_unhashable_relevant_id_is_rejected(self):
        cases = [
            {
                "query": "RetailIQ delivery risk",
                "relevant_ids": [["invalid-id"]],
            }
        ]

        with self.assertRaisesRegex(ValueError, "non-empty strings"):
            evaluate_retrieval_benchmark(self.store, cases)

    def test_invalid_date_is_rejected(self):
        cases = [
            {
                "query": "RetailIQ delivery risk",
                "relevant_ids": set(),
                "on_date": "not-a-date",
            }
        ]

        with self.assertRaisesRegex(ValueError, "valid ISO date"):
            evaluate_retrieval_benchmark(self.store, cases)

    def test_non_string_date_is_rejected(self):
        cases = [
            {
                "query": "RetailIQ delivery risk",
                "relevant_ids": set(),
                "on_date": 20260101,
            }
        ]

        with self.assertRaisesRegex(ValueError, "ISO date string"):
            evaluate_retrieval_benchmark(self.store, cases)

    def test_invalid_benchmark_name_is_rejected(self):
        for invalid_name in ["", "   ", None, 123]:
            with self.subTest(name=invalid_name):
                cases = [
                    {
                        "name": invalid_name,
                        "query": "RetailIQ delivery risk",
                        "relevant_ids": set(),
                    }
                ]

                with self.assertRaisesRegex(ValueError, "benchmark name"):
                    evaluate_retrieval_benchmark(self.store, cases)

    def test_empty_cases_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "At least one"):
            evaluate_retrieval_benchmark(self.store, [])

    def test_invalid_case_type_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "dictionary"):
            evaluate_retrieval_benchmark(
                self.store,
                ["not-a-dictionary"],
            )

    
    def test_aggregate_metrics_average_non_perfect_queries(self):
        first = self.store.add(
            "RetailIQ",
            "model",
            "Delivery risk prediction",
            "",
            "2026-01-01",
            "benchmark",
            0.95,
        )["memory"]

        distractor = self.store.add(
            "RetailIQ",
            "classification",
            "Delivery risk classification",
            "",
            "2026-01-01",
            "benchmark",
            0.99,
        )["memory"]

        cases = [
            {
                "name": "First query",
                "query": "RetailIQ delivery risk prediction",
                "relevant_ids": {first.memory_id},
            },
            {
                "name": "Second query",
                "query": "RetailIQ delivery risk",
                "relevant_ids": {first.memory_id},
            },
        ]

        result = evaluate_retrieval_benchmark(
            self.store,
            cases,
            k=2,
        )

        metrics = result["aggregate_metrics"]

        self.assertAlmostEqual(metrics["precision_at_k"], 0.5)
        self.assertAlmostEqual(metrics["recall_at_k"], 1.0)
        self.assertAlmostEqual(
            metrics["mean_reciprocal_rank"],
            0.75,
        )

        self.assertEqual(
            result["query_results"][1]["retrieved_ids"][0],
            distractor.memory_id,
        )

    def test_no_answer_check_fails_when_memory_is_retrieved(self):
        self.store.add(
            "RetailIQ",
            "model",
            "Delivery risk prediction",
            "",
            "2026-01-01",
            "benchmark",
            0.9,
        )

        cases = [
            {
                "name": "Unexpected retrieval",
                "query": "RetailIQ delivery risk prediction",
                "relevant_ids": set(),
            }
        ]

        result = evaluate_retrieval_benchmark(
            self.store,
            cases,
        )

        self.assertEqual(result["empty_result_checks"]["passed"], 0)
        self.assertEqual(result["empty_result_checks"]["failed"], 1)
        self.assertEqual(result["empty_result_checks"]["accuracy"], 0.0)


if __name__ == "__main__":
    unittest.main()
