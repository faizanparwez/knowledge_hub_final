from functools import lru_cache
from knowledgehub.retrieval.hybrid import hybrid_retrieve, chunk_id

@lru_cache(maxsize=1)
def model():
    from sentence_transformers import CrossEncoder
    return CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")

def rerank(question, candidates, top_k=5):
    if not candidates: return []
    print("Before reranking:", [chunk_id(d) for d in candidates])
    scores = model().predict([(question, d.page_content) for d in candidates])
    order = sorted(range(len(candidates)), key=lambda i: (-float(scores[i]), i))
    result = [candidates[i] for i in order[:top_k]]
    print("After reranking:", [(chunk_id(candidates[i]), round(float(scores[i]), 4)) for i in order])
    return result

def hybrid_rerank_retrieve(question, source_types=None, top_k=5):
    return rerank(question, hybrid_retrieve(question, source_types, 8), top_k)
