"""Optional cross-encoder reranking helper (requires sentence-transformers)."""
from functools import lru_cache

from knowledgehub.retrieval.hybrid import chunk_id, hybrid_retrieve


@lru_cache(maxsize=1)
def model():
    from sentence_transformers import CrossEncoder
    return CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")


def rerank(question: str, candidates: list, top_k: int = 5) -> list:
    if not candidates:
        return []
    scores = model().predict([(question, d.page_content) for d in candidates])
    order = sorted(range(len(candidates)), key=lambda i: (-float(scores[i]), i))
    return [candidates[i] for i in order[:top_k]]


def hybrid_rerank_retrieve(question: str, source_types=None, top_k: int = 5, filters=None) -> list:
    if filters is None or not filters.get("access_levels"):
        return []
    candidates = hybrid_retrieve(question, source_types=source_types, top_k=8, filters=filters)
    return rerank(question, candidates, top_k=top_k)
