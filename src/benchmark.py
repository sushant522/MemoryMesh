
from datetime import date
from statistics import mean

from src.evaluation import retrieval_metrics


def evaluate_retrieval_benchmark(store, cases, k=5):
    """Evaluate retrieval against labeled benchmark queries."""

    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        raise ValueError("k must be a positive integer.")

    if not isinstance(cases, (list, tuple)):
        raise ValueError("cases must be a list or tuple.")

    if not cases:
        raise ValueError("At least one benchmark case is required.")

    known_ids = {
        memory.memory_id for memory in store.memories
    }

    query_results = []
    ranking_metrics = []
    empty_result_checks = []

    for index, case in enumerate(cases, start=1):
        if not isinstance(case, dict):
            raise ValueError("Each benchmark case must be a dictionary.")

        if "query" not in case or "relevant_ids" not in case:
            raise ValueError(
                "Each case must contain query and relevant_ids."
            )

        query = case["query"]
        relevant_ids = case["relevant_ids"]
        name = case.get("name", f"Query {index}")
        context = case.get("context", "")
        on_date = case.get("on_date")

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Each query must be a non-empty string.")

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Each benchmark name must be a non-empty string.")

        if not isinstance(context, str):
            raise ValueError("context must be a string.")

        if on_date is not None:
            if not isinstance(on_date, str):
                raise ValueError("on_date must be an ISO date string.")

            try:
                on_date = date.fromisoformat(on_date).isoformat()
            except ValueError as exc:
                raise ValueError(
                    "on_date must be a valid ISO date."
                ) from exc

        if not isinstance(
            relevant_ids, (set, frozenset, list, tuple)
        ):
            raise ValueError(
                "relevant_ids must be a set, list, or tuple."
            )

        if any(
            not isinstance(memory_id, str) or not memory_id.strip()
            for memory_id in relevant_ids
        ):
            raise ValueError(
                "Relevant memory IDs must be non-empty strings."
            )

        relevant_ids = set(relevant_ids)

        unknown_ids = relevant_ids - known_ids

        if unknown_ids:
            raise ValueError(
                f"Unknown relevant memory ID(s): "
                f"{', '.join(sorted(unknown_ids))}"
            )

        retrieved = store.retrieve(
            query=query,
            on_date=on_date,
            context=context,
            limit=k,
        )

        retrieved_ids = [
            memory.memory_id for memory, _ in retrieved
        ]

        result = {
            "name": name,
            "query": query,
            "retrieved_ids": retrieved_ids,
            "relevant_ids": sorted(relevant_ids),
        }

        if not relevant_ids:
            passed = len(retrieved_ids) == 0

            result["empty_result_check"] = {
                "passed": passed,
                "retrieved_count": len(retrieved_ids),
            }

            empty_result_checks.append(passed)

        else:
            metrics = retrieval_metrics(
                retrieved_ids,
                relevant_ids,
                k=k,
            )

            result["metrics"] = metrics
            ranking_metrics.append(metrics)

        query_results.append(result)

    aggregate = {}

    if ranking_metrics:
        aggregate = {
            "precision_at_k": mean(
                item["precision_at_k"]
                for item in ranking_metrics
            ),
            "recall_at_k": mean(
                item["recall_at_k"]
                for item in ranking_metrics
            ),
            "mean_reciprocal_rank": mean(
                item["mean_reciprocal_rank"]
                for item in ranking_metrics
            ),
        }

    return {
        "total_queries": len(cases),
        "ranking_query_count": len(ranking_metrics),
        "empty_result_query_count": len(empty_result_checks),
        "aggregate_metrics": aggregate,
        "empty_result_checks": {
            "passed": sum(empty_result_checks),
            "failed": len(empty_result_checks) - sum(empty_result_checks),
            "accuracy": (
                mean(empty_result_checks)
                if empty_result_checks
                else None
            ),
        },
        "query_results": query_results,
    }
