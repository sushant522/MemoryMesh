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
        self.assertNotIn("Platform team", values)

        general_results = self.store.retrieve(
            "Server A owner production", "2025-06-01"
        )
        self.assertIn(
            "Platform team",
            {memory.value for memory, _ in general_results},
        )

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = MemoryStore(Path(self.tmp.name) / "memories.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_all_decisions_include_consistent_evidence(self):
        first = self.store.add(
            "Server X", "database", "PostgreSQL",
            "production", "2026-01-01", "inventory", 0.95
        )
        self.assertEqual(first["operation"], "add")

        replaced = self.store.add(
            "Server X", "database", "MySQL",
            "production", "2026-03-01", "migration", 0.9
        )
        self.assertEqual(replaced["operation"], "replace")

        self.store.add(
            "Server Z", "database", "PostgreSQL",
            "production", "2026-03-01", "future inventory", 0.9
        )
        inserted = self.store.add(
            "Server Z", "database", "SQLite",
            "production", "2026-02-01", "backdated record", 0.8
        )
        self.assertEqual(inserted["operation"], "insert")

        conflict = self.store.add(
            "Server Y", "database", "PostgreSQL",
            "production", "2026-01-01", "inventory", 0.95
        )
        coexist = self.store.add(
            "Server Y", "database", "MySQL",
            "production", "2026-01-01", "migration", 0.85
        )
        self.assertEqual(coexist["operation"], "coexist")

        corrected = self.store.add(
            "Server Y", "database", "PostgreSQL",
            "production", "2026-01-01", "verified correction", 0.99,
            correction=True,
        )
        self.assertEqual(corrected["operation"], "modify")

        rejected = self.store.add(
            "Server Y", "database", "PostgreSQL",
            "production", "2026-01-01", "duplicate input", 0.7
        )
        self.assertEqual(rejected["operation"], "reject")

        results = [first, replaced, inserted, coexist, corrected, rejected]
        for result in results:
            with self.subTest(operation=result["operation"]):
                evidence = result["decision_evidence"]
                self.assertEqual(evidence["decision"], result["operation"].upper())
                self.assertTrue(evidence["reason"])
                self.assertTrue(evidence["trigger"])
                self.assertIn("temporal_effect", evidence)
                self.assertIs(evidence["history_preserved"], True)
                self.assertIn("affected_memories", evidence)
                self.assertIn("new_memory", evidence)

        self.assertEqual(replaced["decision_evidence"]["affected_memories"][0]["value"], "PostgreSQL")
        self.assertEqual(coexist["decision_evidence"]["decision"], "COEXIST")
        self.assertEqual(corrected["decision_evidence"]["provenance"]["source"], "verified correction")
        self.assertEqual(
            rejected["decision_evidence"]["new_memory"]["memory_id"],
            rejected["memory"].memory_id,
        )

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


    def test_known_entity_with_unrelated_subject_returns_no_memories(self):
        fixtures = [
            ("RetailIQ", "delivery_sla", "Delivery window 2 days",
             "operations"),
            ("Database A", "version", "PostgreSQL 15", "production"),
            ("Project Orion", "status", "Analytics dashboard completed",
             "analytics"),
            ("Cloud Backup", "encryption", "AES 256 encryption enabled",
             "infrastructure"),
            ("Server A", "runtime", "Python 3.12", "infrastructure"),
            ("API Gateway", "timeout", "Timeout 20 seconds", "production"),
        ]

        for entity, attribute, value, context in fixtures:
            self.store.add(
                entity, attribute, value, context,
                "2026-01-01", "regression test", 0.9
            )

        unrelated_queries = [
            "RetailIQ lunar crater mineralogy",
            "RetailIQ delivery SLA chlorophyll photosynthesis",
            "Database A medieval pottery kiln",
            "Project Orion quantum entanglement photon",
            "Cloud Backup coral reef biodiversity",
            "Server A Python runtime ornithology taxonomy",
            "API Gateway timeout ancient Roman architecture",
        ]

        for query in unrelated_queries:
            with self.subTest(query=query):
                self.assertEqual(
                    self.store.retrieve(query, "2026-06-01"),
                    [],
                    f"Unrelated subject unexpectedly retrieved memories: {query}",
                )

    def test_retrieval_preserves_both_matching_conflicting_claims(self):
        first = self.store.add(
            "Database A", "version", "PostgreSQL 14",
            "production", "2026-01-01", "source A", 0.9
        )["memory"]

        second = self.store.add(
            "Database A", "version", "PostgreSQL 15",
            "production", "2026-01-01", "source B", 0.95
        )["memory"]

        results = self.store.retrieve(
            "Database A PostgreSQL version production",
            "2026-06-01",
        )

        retrieved_ids = {
            memory.memory_id for memory, _ in results
        }

        self.assertIn(first.memory_id, retrieved_ids)
        self.assertIn(second.memory_id, retrieved_ids)

    def test_context_independent_memory_does_not_bypass_fact_matching(self):
        self.store.add(
            "RetailIQ", "model", "Delivery risk prediction",
            "", "2026-01-01", "project notes", 0.9
        )

        results = self.store.retrieve(
            "RetailIQ quantum entanglement",
            "2026-06-01",
            context="analytics",
        )

        self.assertEqual(results, [])

    def test_explicit_multiword_attribute_excludes_other_attributes(self):
        self.store.add(
            "RetailIQ", "model", "Late delivery prediction",
            "analytics", "2026-01-01", "model record", 0.9
        )
        sla = self.store.add(
            "RetailIQ", "delivery_sla", "Delivery window 2 days",
            "operations", "2026-01-01", "SLA record", 0.95
        )["memory"]

        results = self.store.retrieve(
            "RetailIQ delivery SLA",
            "2026-06-01",
        )
        retrieved_ids = {memory.memory_id for memory, _ in results}

        self.assertIn(sla.memory_id, retrieved_ids)
        self.assertEqual(len(results), 1)

    def test_return_only_context_clause_selects_target_in_comparison_query(self):
        analytics = self.store.add(
            "Project Orion", "status", "Analytics dashboard completed",
            "analytics", "2026-01-01", "analytics update", 0.94
        )["memory"]
        development = self.store.add(
            "Project Orion", "status", "Development dashboard pending",
            "development", "2026-01-01", "development update", 0.91
        )["memory"]

        results = self.store.retrieve(
            "Compare Project Orion analytics and development dashboard status, "
            "but return only the analytics context",
            "2026-06-01",
        )

        self.assertEqual(
            [memory.memory_id for memory, _ in results],
            [analytics.memory_id],
        )
        self.assertNotIn(development.memory_id, [memory.memory_id for memory, _ in results])

    def test_explicit_single_token_attribute_excludes_hard_negative_attributes(self):
        relevant = self.store.add(
            "RetailIQ", "model", "Late delivery prediction logistic regression",
            "analytics", "2026-01-01", "model record", 0.96
        )["memory"]
        distractor = self.store.add(
            "RetailIQ", "dashboard", "Delivery performance dashboard",
            "analytics", "2026-01-01", "dashboard record", 0.90
        )["memory"]

        results = self.store.retrieve(
            "RetailIQ delivery model",
            "2026-06-01",
        )

        self.assertEqual(
            [memory.memory_id for memory, _ in results],
            [relevant.memory_id],
        )
        self.assertNotIn(distractor.memory_id, [memory.memory_id for memory, _ in results])


    def test_explicitly_excluded_attribute_is_not_retrieved(self):
        relevant = self.store.add(
            "RetailIQ", "model", "Delivery risk prediction",
            "analytics", "2026-01-01", "model source", 0.95
        )["memory"]
        excluded = self.store.add(
            "RetailIQ", "dashboard", "Delivery performance dashboard",
            "analytics", "2026-01-01", "dashboard source", 0.90
        )["memory"]

        results = self.store.retrieve(
            "RetailIQ delivery prediction rather than dashboard",
            "2026-06-01",
        )
        result_ids = {memory.memory_id for memory, _ in results}

        self.assertIn(relevant.memory_id, result_ids)
        self.assertNotIn(excluded.memory_id, result_ids)

    def test_rather_than_excludes_competing_attribute(self):
        relevant = self.store.add(
            "Driver Drowsiness", "model",
            "Eye closure detection classification",
            "computer vision", "2026-01-01", "model source", 0.95
        )["memory"]
        excluded = self.store.add(
            "Driver Drowsiness", "blink_count",
            "Blink count tracking",
            "computer vision", "2026-01-01", "tracking source", 0.90
        )["memory"]

        results = self.store.retrieve(
            "Driver Drowsiness eye closure classification rather than blink count tracking",
            "2026-06-01",
        )
        result_ids = {memory.memory_id for memory, _ in results}

        self.assertIn(relevant.memory_id, result_ids)
        self.assertNotIn(excluded.memory_id, result_ids)

    def test_not_only_is_not_treated_as_an_exclusion_clause(self):
        self.store.add(
            "Server A", "runtime", "Python 3.12",
            "production", "2026-01-01", "runtime source", 0.95
        )

        results = self.store.retrieve(
            "Server A runtime, not only its runtime version",
            "2026-06-01",
        )

        self.assertTrue(any(memory.value == "Python 3.12" for memory, _ in results))

    def test_explicit_single_token_attribute_preserves_matching_conflicts(self):
        first = self.store.add(
            "Database A", "version", "PostgreSQL 14",
            "production", "2026-01-01", "source A", 0.90
        )["memory"]
        second = self.store.add(
            "Database A", "version", "PostgreSQL 15",
            "production", "2026-01-01", "source B", 0.95
        )["memory"]
        self.store.add(
            "Database A", "backup", "Backup retention 30 days",
            "production", "2026-01-01", "backup source", 0.99
        )

        results = self.store.retrieve(
            "Database A production version",
            "2026-06-01",
        )
        retrieved_ids = {memory.memory_id for memory, _ in results}
        self.assertEqual(retrieved_ids, {first.memory_id, second.memory_id})

    def test_correction_can_confirm_one_existing_conflicting_claim(self):
        first = self.store.add(
            "Database A", "version", "PostgreSQL 14",
            "production", "2026-01-01", "deployment record", 0.9
        )["memory"]
        second = self.store.add(
            "Database A", "version", "PostgreSQL 15",
            "production", "2026-01-01", "migration record", 0.95
        )["memory"]

        result = self.store.add(
            "Database A", "version", "PostgreSQL 14",
            "production", "2026-01-01", "verified correction", 0.99,
            correction=True,
        )

        self.assertEqual(result["operation"], "modify")
        corrected = result["memory"]
        self.assertNotEqual(corrected.memory_id, first.memory_id)
        self.assertEqual(corrected.value, "PostgreSQL 14")
        self.assertEqual(corrected.source, "verified correction")
        self.assertEqual(first.status, "superseded")
        self.assertEqual(second.status, "superseded")
        self.assertEqual(corrected.status, "active")

        retrieved = self.store.retrieve(
            "Database A PostgreSQL version production",
            "2026-06-01",
        )
        self.assertEqual([memory.memory_id for memory, _ in retrieved], [corrected.memory_id])

    def test_correction_of_existing_value_without_conflict_is_rejected(self):
        self.store.add(
            "Database A", "version", "PostgreSQL 14",
            "production", "2026-01-01", "deployment record", 0.9
        )

        result = self.store.add(
            "Database A", "version", "PostgreSQL 14",
            "production", "2026-01-01", "duplicate correction", 0.99,
            correction=True,
        )

        self.assertEqual(result["operation"], "reject")
        self.assertEqual(len(self.store.memories), 1)


if __name__ == "__main__":
    unittest.main()
