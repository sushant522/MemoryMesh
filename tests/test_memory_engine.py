import tempfile
import unittest
from pathlib import Path

from src.memory_engine import MemoryStore


class MemoryEngineTests(unittest.TestCase):
    def test_query_context_excludes_other_explicit_contexts(self):
        self.store.add(
            "Server A", "runtime", "Python 3.10",
            "production", "2025-01-01", "prod source", 0.8
        )
        self.store.add(
            "Server A", "runtime", "Python 3.12",
            "staging", "2025-01-01", "stage source", 0.9
        )
        self.store.add(
            "Server A", "owner", "Platform team",
            "", "2025-01-01", "general source", 0.8
        )

        results = self.store.retrieve(
            "Server A runtime production", "2025-06-01"
        )
        values = {memory.value for memory, _ in results}

        self.assertIn("Python 3.10", values)
        self.assertNotIn("Python 3.12", values)
        self.assertIn("Platform team", values)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = MemoryStore(Path(self.tmp.name) / "memories.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_first_memory_returns_add(self):
        result = self.store.add(
            "Server A",
            "runtime",
            "Python 3.12",
            "prod",
            "2026-01-01",
            "source",
            0.8,
        )
        self.assertEqual(result["operation"], "add")

    def test_later_fact_replaces_and_preserves_history(self):
        self.store.add(
            "Server A",
            "runtime",
            "Python 3.10",
            "production",
            "2025-01-01",
            "inventory",
            0.9,
        )
        result = self.store.add(
            "Server A",
            "runtime",
            "Python 3.12",
            "production",
            "2026-01-01",
            "migration",
            0.95,
        )
        self.assertEqual(result["operation"], "replace")

        old = [
            m for m in self.store.memories
            if m.value == "Python 3.10"
        ][0]

        self.assertEqual(old.valid_to, "2026-01-01")
        self.assertEqual(old.status, "historical")

    def test_exact_duplicate_rejected(self):
        self.store.add(
            "Server A", "runtime", "Python 3.12",
            "", "2026-01-01", "source", 0.8
        )
        result = self.store.add(
            "Server A", "runtime", "Python 3.12",
            "", "2026-01-01", "source2", 0.9
        )

        self.assertEqual(result["operation"], "reject")
        self.assertEqual(len(self.store.memories), 1)

    def test_same_time_conflict_coexists(self):
        self.store.add(
            "Server A", "runtime", "Python 3.10",
            "", "2026-01-01", "source A", 0.8
        )
        result = self.store.add(
            "Server A", "runtime", "Python 3.12",
            "", "2026-01-01", "source B", 0.8
        )

        self.assertEqual(result["operation"], "coexist")
        self.assertEqual(len(self.store.conflict_groups()), 1)

        explanation = result["explanation"]
        self.assertEqual(explanation["conflict_type"], "same_date_disagreement")
        self.assertEqual(explanation["resolution_status"], "unresolved")
        self.assertEqual(explanation["claim_count"], 2)
        self.assertEqual(
            explanation["conflict_group"],
            result["memory"].conflict_group,
        )

        claims = explanation["claims"]
        self.assertEqual(
            {claim["value"] for claim in claims},
            {"Python 3.10", "Python 3.12"},
        )
        self.assertEqual(
            {claim["source"] for claim in claims},
            {"source A", "source B"},
        )
        self.assertEqual(
            {claim["confidence"] for claim in claims},
            {0.8},
        )
        self.assertTrue(
            all(claim["valid_from"] == "2026-01-01" for claim in claims)
        )


    def test_retrieval_respects_temporal_validity(self):
        self.store.add(
            "Server A", "runtime", "Python 3.10",
            "", "2025-01-01", "source", 0.8
        )
        self.store.add(
            "Server A", "runtime", "Python 3.12",
            "", "2026-01-01", "source", 0.9
        )

        historical = self.store.retrieve(
            "Server A runtime", "2025-06-01"
        )
        current = self.store.retrieve(
            "Server A runtime", "2026-06-01"
        )

        self.assertEqual(historical[0][0].value, "Python 3.10")
        self.assertEqual(current[0][0].value, "Python 3.12")

    def test_backdated_fact_gets_end_date_before_future_fact(self):
        self.store.add(
            "Server A", "runtime", "Python 3.10",
            "prod", "2025-01-01", "source", 0.8
        )
        self.store.add(
            "Server A", "runtime", "Python 3.12",
            "prod", "2026-01-01", "source", 0.9
        )
        result = self.store.add(
            "Server A", "runtime", "Python 3.9",
            "prod", "2024-01-01", "late-discovered source", 0.7
        )

        self.assertEqual(result["operation"], "insert")

        backdated = result["memory"]
        self.assertEqual(backdated.valid_to, "2025-01-01")

        self.assertEqual(
            self.store.retrieve(
                "Server A runtime", "2024-06-01", "prod"
            )[0][0].value,
            "Python 3.9",
        )
        self.assertEqual(
            self.store.retrieve(
                "Server A runtime", "2025-06-01", "prod"
            )[0][0].value,
            "Python 3.10",
        )
        self.assertEqual(
            self.store.retrieve(
                "Server A runtime", "2026-06-01", "prod"
            )[0][0].value,
            "Python 3.12",
        )

    def test_correction_only_changes_fact_covering_correction_date(self):
        self.store.add(
            "Server A", "runtime", "Python 3.10",
            "prod", "2025-01-01", "source", 0.8
        )
        self.store.add(
            "Server A", "runtime", "Python 3.12",
            "prod", "2026-01-01", "source", 0.9
        )
        result = self.store.add(
            "Server A", "runtime", "Python 3.11",
            "prod", "2025-06-01", "correction", 0.95,
            correction=True,
        )

        self.assertEqual(result["operation"], "modify")
        self.assertEqual(result["memory"].valid_to, "2026-01-01")

        self.assertEqual(
            self.store.retrieve(
                "Server A runtime", "2025-03-01", "prod"
            )[0][0].value,
            "Python 3.10",
        )
        self.assertEqual(
            self.store.retrieve(
                "Server A runtime", "2025-08-01", "prod"
            )[0][0].value,
            "Python 3.11",
        )
        self.assertEqual(
            self.store.retrieve(
                "Server A runtime", "2026-08-01", "prod"
            )[0][0].value,
            "Python 3.12",
        )

    def test_correction_without_covering_memory_is_rejected(self):
        result = self.store.add(
            "Server A", "runtime", "Python 3.12",
            "prod", "2026-01-01", "source", 0.8,
            correction=True,
        )

        self.assertEqual(result["operation"], "reject")
        self.assertEqual(len(self.store.memories), 0)

    def test_dependency_must_exist(self):
        with self.assertRaises(ValueError):
            self.store.add(
                "Server A",
                "runtime",
                "Python 3.12",
                depends_on=["missing-id"],
            )

    def test_invalid_confidence_rejected(self):
        for confidence in (-0.1, 1.1, float("nan")):
            with self.subTest(confidence=confidence):
                with self.assertRaises(ValueError):
                    self.store.add(
                        "Server A",
                        "runtime",
                        "Python 3.12",
                        confidence=confidence,
                    )

    def test_context_filter_excludes_other_explicit_contexts(self):
        self.store.add(
            "Server A", "runtime", "Python 3.10",
            "production", "2025-01-01", "prod source", 0.8
        )
        self.store.add(
            "Server A", "runtime", "Python 3.12",
            "staging", "2025-01-01", "stage source", 0.9
        )
        self.store.add(
            "Server A", "owner", "Platform team",
            "", "2025-01-01", "general source", 0.8
        )

        results = self.store.retrieve(
            "Server A runtime owner", "2025-06-01", "production"
        )
        values = {memory.value for memory, _ in results}

        self.assertIn("Python 3.10", values)
        self.assertNotIn("Python 3.12", values)
        self.assertIn("Platform team", values)

    def test_empty_query_returns_no_memories(self):
        self.store.add(
            "Server A", "runtime", "Python 3.12",
            "", "2026-01-01", "source", 0.8
        )

        self.assertEqual(self.store.retrieve("   "), [])

    def test_retrieval_limit_must_be_positive(self):
        with self.assertRaises(ValueError):
            self.store.retrieve("Server A", limit=0)

    def test_unrelated_query_does_not_return_memories(self):
        self.store.add(
            "Server A", "runtime", "Python 3.12",
            "", "2026-01-01", "source", 0.8
        )

        self.assertEqual(
            self.store.retrieve(
                "weather forecast tomorrow", "2026-06-01"
            ),
            [],
        )

    def test_date_inputs_are_canonicalized(self):
        result = self.store.add(
            "Server A", "runtime", "Python 3.12",
            "", "20260101", "source", 0.8
        )

        self.assertEqual(result["memory"].valid_from, "2026-01-01")

        found = self.store.retrieve("Server A runtime", "20260601")
        self.assertEqual(found[0][0].value, "Python 3.12")

    def test_same_day_correction_supersedes_old_claim(self):
        self.store.add(
            "Server A", "runtime", "Python 3.10",
            "prod", "2026-01-01", "source A", 0.8
        )
        result = self.store.add(
            "Server A", "runtime", "Python 3.12",
            "prod", "2026-01-01", "correction", 0.95,
            correction=True,
        )

        self.assertEqual(result["operation"], "modify")

        old = result["previous"][0]
        self.assertEqual(old.status, "superseded")

        self.assertEqual(
            self.store.retrieve(
                "Server A runtime", "2026-02-01", "prod"
            )[0][0].value,
            "Python 3.12",
        )

    def test_retrieval_limit_must_be_positive_integer(self):
        for invalid_limit in (0, -1, 1.5, True):
            with self.subTest(limit=invalid_limit):
                with self.assertRaises(ValueError):
                    self.store.retrieve(
                        "Server A", limit=invalid_limit
                    )

    def test_memory_store_persists_and_reloads(self):
        self.store.add(
            "Server A", "runtime", "Python 3.12",
            "prod", "2026-01-01", "deployment record", 0.9
        )

        reloaded = MemoryStore(
            Path(self.tmp.name) / "memories.json"
        )

        self.assertEqual(len(reloaded.memories), 1)
        self.assertEqual(reloaded.memories[0].value, "Python 3.12")
        self.assertEqual(
            reloaded.memories[0].source, "deployment record"
        )

    def test_confidence_rejects_boolean(self):
        with self.assertRaises(ValueError):
            self.store.add(
                "Server A",
                "runtime",
                "Python 3.12",
                confidence=True,
            )


if __name__ == "__main__":
    unittest.main()
