from knowledgehub.ingestion.indexer import get_vector_store
from knowledgehub.security.filters import metadata_matches


def dense_retrieve(
    question: str,
    top_k: int = 8,
    source_types=None,
    filters=None,
):
    if filters is None or not filters.get("access_levels"):
        return []

    store = get_vector_store()

    conditions = [
        {"access_level": {"$in": filters["access_levels"]}}
    ]

    if filters.get("source_types") is not None:
        conditions.append({
            "source_type": {"$in": filters["source_types"]}
        })

    if filters.get("department") is not None:
        conditions.append({
            "department": filters["department"]
        })

    if filters.get("version") is not None:
        conditions.append({
            "version": filters["version"]
        })

    where = (
        conditions[0]
        if len(conditions) == 1
        else {"$and": conditions}
    )

    docs = store.similarity_search(
        question,
        k=top_k,
        filter=where,
    )

    return [
        doc for doc in docs
        if metadata_matches(doc.metadata, filters)
    ]