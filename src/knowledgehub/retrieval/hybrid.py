from knowledgehub.retrieval.dense import dense_retrieve
from knowledgehub.retrieval.bm25 import bm25_retrieve

def chunk_id(doc):
    cid = doc.metadata.get("chunk_id")
    if not cid: raise ValueError("Missing chunk_id; cannot safely deduplicate or cite")
    return str(cid)

def rrf(rankings, k=60, top_k=8):
    scores, docs = {}, {}
    for ranking in rankings:
        for rank, doc in enumerate(ranking, 1):
            cid = chunk_id(doc)
            scores[cid] = scores.get(cid, 0) + 1 / (k + rank)
            docs[cid] = doc
    ids = sorted(scores, key=lambda cid: (-scores[cid], cid))[:top_k]
    return [docs[cid] for cid in ids]

def hybrid_retrieve(
    question,
    source_types=None,
    top_k=8,
    filters=None,
):
    if filters is None or not filters.get("access_levels"):
        return []

    dense_docs = dense_retrieve(
        question,
        top_k=8,
        filters=filters,
    )

    bm25_docs = bm25_retrieve(
        question,
        top_k=8,
        filters=filters,
    )

    return rrf(
        [dense_docs, bm25_docs],
        top_k=top_k,
    )