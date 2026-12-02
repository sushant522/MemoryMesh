import unittest

from src.evaluation import retrieval_metrics


class RetrievalEvaluationTests(unittest.TestCase):
    def test_duplicate_retrieved_ids_do_not_inflate_precision(self):
        retrieved = ["m1", "m1", "m2"]
        relevant = {"m1", "m2"}

        metrics = retrieval_metrics(
            retrieved,
            relevant,
            k=3,
        )

        self.assertAlmostEqual(
            metrics["precision_at_k"],
            2 / 3,
        )
        self.assertEqual(metrics["recall_at_k"], 1.0)

    def test_retrieval_metrics_for_ranked_results(self):
        retrieved = ["m1", "m2", "m3"]
        relevant = {"m2", "m3", "m4"}

        metrics = retrieval_metrics(
            retrieved,
            relevant,
            k=2,
        )

        self.assertEqual(metrics["precision_at_k"], 0.5)
        self.assertAlmostEqual(
            metrics["recall_at_k"],
            1 / 3,
        )
        self.assertEqual(
            metrics["mean_reciprocal_rank"],
            0.5,
        )


if __name__ == "__main__":
    unittest.main()
