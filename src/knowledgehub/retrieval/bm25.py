import re
from functools import lru_cache
from rank_bm25 import BM25Okapi
from knowledgehub.ingestion.indexer import get_vector_store
from langchain_core.documents import Document

def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())

@lru_cache(maxsize=1)
def corpus():
    data = get_vector_store().get(include=["documents", "metadatas"])
    docs = [Document(page_content=text, metadata={**(meta or {}), "chunk_id": (meta or {}).get("chunk_id", uid)}) for uid,text,meta in zip(data["ids"],data["documents"],data["metadatas"])]
    return docs

from knowledgehub.security.filters import metadata_matches


def bm25_retrieve(
    question: str,
    top_k: int = 8,
    source_types=None,
    filters=None,
):
    if filters is None or not filters.get("access_levels"):
        return []

    docs = [
        doc for doc in corpus()
        if metadata_matches(doc.metadata, filters)
    ]

    if not docs:
        return []

    model = BM25Okapi([
        tokens(doc.page_content) or ["__empty__"]
        for doc in docs
    ])

    scores = model.get_scores(tokens(question))

    order = sorted(
        range(len(docs)),
        key=lambda i: (-scores[i], i)
    )

    return [docs[i] for i in order[:top_k]]
