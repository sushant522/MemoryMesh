
import tempfile
import unittest
from pathlib import Path

from src.evaluation import retrieval_metrics
from src.memory_engine import MemoryStore


class RetrievalEvaluationTests(unittest.TestCase):
    def test_retrieval_metrics_with_relevant_memories_and_distractor(self):
        relevant_one = self.store.add(
            "RetailIQ",
            "model",
            "Delivery risk prediction",
            "",
            "2026-01-01",
            "project notes",
            0.9,
        )["memory"]

        relevant_two = self.store.add(
            "RetailIQ",
            "metric",
            "Late delivery rate",
            "",
            "2026-01-01",
            "project notes",
            0.8,
        )["memory"]

        self.store.add(
            "RetailIQ",
            "dashboard",
            "Sales and customer analytics",
            "",
            "2026-01-01",
            "project notes",
            0.8,
        )

        results = self.store.retrieve(
            "RetailIQ delivery risk",
            "2026-06-01",
            limit=3,
        )

        retrieved_ids = [
            memory.memory_id
            for memory, _ in results
        ]

        metrics = retrieval_metrics(
            retrieved_ids,
            {relevant_one.memory_id, relevant_two.memory_id},
            k=3,
        )

        self.assertAlmostEqual(
            metrics["precision_at_k"],
            2 / 3,
        )
        self.assertEqual(
            metrics["recall_at_k"],
            1.0,
        )

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = MemoryStore(Path(self.tmp.name) / "memories.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_relevant_memory_ranks_first(self):
        relevant = self.store.add(
            "RetailIQ",
            "model",
            "Delivery risk prediction",
            "",
            "2026-01-01",
            "project notes",
            0.9,
        )["memory"]

        self.store.add(
            "RetailIQ",
            "dashboard",
            "Sales and customer analytics",
            "",
            "2026-01-01",
            "project notes",
            0.8,
        )

        results = self.store.retrieve(
            "RetailIQ delivery risk prediction",
            "2026-06-01",
        )

        retrieved_ids = [
            memory.memory_id
            for memory, _ in results
        ]

        metrics = retrieval_metrics(
            retrieved_ids,
            {relevant.memory_id},
            k=3,
        )

        self.assertEqual(retrieved_ids[0], relevant.memory_id)
        self.assertEqual(metrics["mean_reciprocal_rank"], 1.0)


if __name__ == "__main__":
    unittest.main()
