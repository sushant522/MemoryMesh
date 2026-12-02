
def retrieval_metrics(retrieved, relevant, k=5):
    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        raise ValueError("k must be a positive integer.")

    retrieved_at_k = retrieved[:k]

    unique_relevant_retrieved = {
        memory_id
        for memory_id in retrieved_at_k
        if memory_id in relevant
    }

    precision = len(unique_relevant_retrieved) / k

    recall = (
        len(unique_relevant_retrieved) / len(relevant)
        if relevant
        else 0.0
    )

    reciprocal_rank = 0.0
    for rank, memory_id in enumerate(retrieved, start=1):
        if memory_id in relevant:
            reciprocal_rank = 1 / rank
            break

    return {
        "precision_at_k": precision,
        "recall_at_k": recall,
        "mean_reciprocal_rank": reciprocal_rank,
    }
