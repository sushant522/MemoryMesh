"""Run the MemoryMesh retrieval benchmark in an isolated temporary store.

Usage from the repository root:
    python scripts/run_retrieval_benchmark.py

The runner never reads or writes data/memories.json. It rebuilds the benchmark
fixtures in a temporary directory and writes only the benchmark report.
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.benchmark import evaluate_retrieval_benchmark
from src.memory_engine import MemoryStore


def load_dataset(path: Path) -> tuple[dict, str]:
    raw = path.read_bytes()
    dataset = json.loads(raw.decode("utf-8"))
    if not isinstance(dataset, dict):
        raise ValueError("Benchmark dataset root must be a JSON object.")
    required = {"benchmark_name", "default_k", "memory_fixtures", "cases"}
    missing = required - dataset.keys()
    if missing:
        raise ValueError(f"Benchmark dataset is missing keys: {sorted(missing)}")
    if not isinstance(dataset["memory_fixtures"], list) or not dataset["memory_fixtures"]:
        raise ValueError("memory_fixtures must be a non-empty list.")
    if not isinstance(dataset["cases"], list) or not dataset["cases"]:
        raise ValueError("cases must be a non-empty list.")
    return dataset, hashlib.sha256(raw).hexdigest()


def build_fixture_store(dataset: dict, store_path: Path) -> tuple[MemoryStore, dict[str, str]]:
    store = MemoryStore(store_path)
    key_to_id: dict[str, str] = {}

    for index, fixture in enumerate(dataset["memory_fixtures"], start=1):
        if not isinstance(fixture, dict):
            raise ValueError(f"Fixture {index} must be a JSON object.")
        if fixture.get("operation", "add") != "add":
            raise ValueError(
                f"Unsupported fixture operation for {fixture.get('key')!r}: "
                f"{fixture.get('operation')!r}"
            )
        key = fixture.get("key")
        if not isinstance(key, str) or not key.strip():
            raise ValueError(f"Fixture {index} has an invalid key.")
        if key in key_to_id:
            raise ValueError(f"Duplicate fixture key: {key}")

        result = store.add(
            entity=fixture["entity"],
            attribute=fixture["attribute"],
            value=fixture["value"],
            context=fixture.get("context", ""),
            valid_from=fixture.get("valid_from"),
            source=fixture.get("source", "Benchmark fixture"),
            confidence=fixture.get("confidence", 0.8),
            correction=fixture.get("correction", False),
            depends_on=fixture.get("depends_on"),
        )
        memory = result.get("memory")
        if memory is None:
            raise RuntimeError(
                f"Fixture {key!r} was not added; engine returned "
                f"operation={result.get('operation')!r}, reason={result.get('reason')!r}"
            )
        key_to_id[key] = memory.memory_id

    return store, key_to_id


def validate_cases(cases: list[dict], key_to_id: dict[str, str]) -> None:
    seen_ids: set[str] = set()
    for index, case in enumerate(cases, start=1):
        if not isinstance(case, dict):
            raise ValueError(f"Case {index} must be a JSON object.")
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError(f"Case {index} has an invalid id.")
        if case_id in seen_ids:
            raise ValueError(f"Duplicate case id: {case_id}")
        seen_ids.add(case_id)

        relevant = case.get("relevant_keys")
        hard_negatives = case.get("hard_negative_keys", [])
        if not isinstance(relevant, list) or not isinstance(hard_negatives, list):
            raise ValueError(f"{case_id}: relevant_keys and hard_negative_keys must be lists.")
        unknown = (set(relevant) | set(hard_negatives)) - key_to_id.keys()
        if unknown:
            raise ValueError(f"{case_id} references unknown fixture keys: {sorted(unknown)}")
        overlap = set(relevant) & set(hard_negatives)
        if overlap:
            raise ValueError(f"{case_id} labels fixtures as both relevant and hard negatives: {sorted(overlap)}")
        if bool(case.get("expects_no_answer", False)) != (len(relevant) == 0):
            raise ValueError(f"{case_id}: expects_no_answer must match empty relevant_keys.")
        if hard_negatives and not relevant:
            raise ValueError(f"{case_id}: no-answer cases cannot define hard negatives.")


def grouped_metrics(cases: list[dict], group_key: str) -> dict:
    groups: dict[str, list[dict]] = defaultdict(list)
    for case in cases:
        groups[str(case[group_key])].append(case)

    output = {}
    for name, group in sorted(groups.items()):
        ranking = [case for case in group if case["metrics"] is not None]
        hard_labels = sum(len(case["hard_negative_keys"]) for case in group)
        hard_hits = sum(case["hard_negative_hits"] for case in group)
        output[name] = {
            "query_count": len(group),
            "ranking_query_count": len(ranking),
            "precision_at_k": mean(c["metrics"]["precision_at_k"] for c in ranking) if ranking else None,
            "recall_at_k": mean(c["metrics"]["recall_at_k"] for c in ranking) if ranking else None,
            "mean_reciprocal_rank": mean(c["metrics"]["mean_reciprocal_rank"] for c in ranking) if ranking else None,
            "top1_accuracy": mean(float(c["top1_correct"]) for c in ranking) if ranking else None,
            "hard_negative_retrieval_rate": hard_hits / hard_labels if hard_labels else None,
            "no_answer_passed": sum(c["status"] == "NO_ANSWER_PASS" for c in group),
            "no_answer_failed": sum(c["status"] == "NO_ANSWER_FAIL" for c in group),
        }
    return output


def run_benchmark(dataset_path: Path, report_path: Path) -> dict:
    dataset, dataset_sha256 = load_dataset(dataset_path)
    k = dataset["default_k"]
    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        raise ValueError("default_k must be a positive integer.")

    # The temporary path makes benchmark execution independent of the user's
    # normal data/memories.json file and prevents benchmark fixtures leaking.
    with tempfile.TemporaryDirectory(prefix="memorymesh-benchmark-") as temp_dir:
        store_path = Path(temp_dir) / "benchmark_memories.json"
        store, key_to_id = build_fixture_store(dataset, store_path)
        validate_cases(dataset["cases"], key_to_id)

        evaluator_cases = []
        for case in dataset["cases"]:
            evaluator_cases.append({
                "name": case["id"],
                "query": case["query"],
                "on_date": case.get("on_date"),
                "context": case.get("context", ""),
                "relevant_ids": [key_to_id[key] for key in case["relevant_keys"]],
            })

        evaluated = evaluate_retrieval_benchmark(store, evaluator_cases, k=k)
        by_name = {item["name"]: item for item in evaluated["query_results"]}
        id_to_key = {memory_id: key for key, memory_id in key_to_id.items()}

        report_cases = []
        case_sensitivity_mismatches = []
        for source_case in dataset["cases"]:
            evaluated_case = by_name[source_case["id"]]
            retrieved_ids = evaluated_case["retrieved_ids"]
            retrieved_keys = [id_to_key[memory_id] for memory_id in retrieved_ids]
            relevant_keys = source_case["relevant_keys"]
            hard_negative_keys = source_case.get("hard_negative_keys", [])
            retrieved_set = set(retrieved_keys)
            hard_hits = len(retrieved_set & set(hard_negative_keys))

            if relevant_keys:
                metrics = evaluated_case["metrics"]
                status = "RANKING_EVALUATED"
                top1_correct = bool(retrieved_keys and retrieved_keys[0] in relevant_keys)
            else:
                metrics = None
                status = "NO_ANSWER_PASS" if evaluated_case["empty_result_check"]["passed"] else "NO_ANSWER_FAIL"
                top1_correct = None

            upper = store.retrieve(
                query=source_case["query"].upper(),
                on_date=source_case.get("on_date"),
                context=source_case.get("context", ""),
                limit=k,
            )
            upper_keys = [id_to_key[memory.memory_id] for memory, _ in upper]
            if upper_keys != retrieved_keys:
                case_sensitivity_mismatches.append({
                    "id": source_case["id"],
                    "original_retrieved_keys": retrieved_keys,
                    "uppercase_retrieved_keys": upper_keys,
                })

            report_cases.append({
                "id": source_case["id"],
                "scenario": source_case["scenario"],
                "difficulty": source_case["difficulty"],
                "query": source_case["query"],
                "relevant_keys": relevant_keys,
                "hard_negative_keys": hard_negative_keys,
                "retrieved_keys": retrieved_keys,
                "metrics": metrics,
                "top1_correct": top1_correct,
                "hard_negative_hits": hard_hits,
                "hard_negative_retrieval_rate": hard_hits / len(hard_negative_keys) if hard_negative_keys else None,
                "status": status,
            })

        ranking_cases = [case for case in report_cases if case["metrics"] is not None]
        no_answer_passed = sum(case["status"] == "NO_ANSWER_PASS" for case in report_cases)
        no_answer_failed = sum(case["status"] == "NO_ANSWER_FAIL" for case in report_cases)
        hard_negative_total = sum(len(case["hard_negative_keys"]) for case in report_cases)
        hard_negative_hits = sum(case["hard_negative_hits"] for case in report_cases)
        top1_correct_count = sum(case["top1_correct"] is True for case in ranking_cases)

        report = {
            "benchmark_name": dataset["benchmark_name"],
            "benchmark_runner_version": 2,
            "dataset_sha256": dataset_sha256,
            "total_fixtures": len(dataset["memory_fixtures"]),
            "total_queries": len(report_cases),
            "k": k,
            "aggregate_metrics": {
                "precision_at_k": mean(c["metrics"]["precision_at_k"] for c in ranking_cases) if ranking_cases else None,
                "recall_at_k": mean(c["metrics"]["recall_at_k"] for c in ranking_cases) if ranking_cases else None,
                "mean_reciprocal_rank": mean(c["metrics"]["mean_reciprocal_rank"] for c in ranking_cases) if ranking_cases else None,
                "top1_accuracy": top1_correct_count / len(ranking_cases) if ranking_cases else None,
            },
            "hard_negative_checks": {
                "total_labels": hard_negative_total,
                "retrieved": hard_negative_hits,
                "retrieval_rate": hard_negative_hits / hard_negative_total if hard_negative_total else None,
                "queries_with_retrieved_hard_negative": sum(c["hard_negative_hits"] > 0 for c in report_cases),
            },
            "empty_result_checks": {
                "passed": no_answer_passed,
                "failed": no_answer_failed,
                "accuracy": no_answer_passed / (no_answer_passed + no_answer_failed) if no_answer_passed + no_answer_failed else None,
            },
            "by_scenario": grouped_metrics(report_cases, "scenario"),
            "by_difficulty": grouped_metrics(report_cases, "difficulty"),
            "case_sensitivity": {
                "tested": len(report_cases),
                "passed": len(report_cases) - len(case_sensitivity_mismatches),
                "mismatches": case_sensitivity_mismatches,
            },
            "cases": report_cases,
        }

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main() -> int:
    dataset_path = ROOT / "benchmarks" / "retrieval_cases.json"
    report_path = ROOT / "reports" / "retrieval_benchmark_report.json"
    report = run_benchmark(dataset_path, report_path)

    print(f"Benchmark: {report['benchmark_name']}")
    print(f"Fixtures: {report['total_fixtures']} | Queries: {report['total_queries']} | k={report['k']}")
    print("Aggregate metrics:")
    for name, value in report["aggregate_metrics"].items():
        print(f"  {name}: {value:.4f}" if value is not None else f"  {name}: n/a")
    empty = report["empty_result_checks"]
    print(f"No-answer checks: {empty['passed']}/{empty['passed'] + empty['failed']} passed")
    hard = report["hard_negative_checks"]
    print(f"Hard negatives retrieved: {hard['retrieved']}/{hard['total_labels']}")
    sensitivity = report["case_sensitivity"]
    print(f"Case sensitivity: {sensitivity['passed']}/{sensitivity['tested']} passed")

    failures = [case for case in report["cases"] if case["status"] == "NO_ANSWER_FAIL"]
    failures += [case for case in report["cases"] if case["metrics"] is not None and case["metrics"]["recall_at_k"] < 1.0]
    failures += [case for case in report["cases"] if case["hard_negative_hits"] > 0]
    if failures:
        print("Failures / hard-negative leaks:")
        for case in failures:
            print(f"  {case['id']}: retrieved={case['retrieved_keys']} expected={case['relevant_keys']} hard_negatives={case['hard_negative_keys']}")
    else:
        print("Failures / hard-negative leaks: none")
    print(f"Report saved: {report_path.relative_to(ROOT)}")

    return 1 if failures or sensitivity["mismatches"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
