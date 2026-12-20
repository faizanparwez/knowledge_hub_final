from dotenv import load_dotenv

from src.knowledgehub.ingestion.indexer import (
    get_vector_store,
    get_ingestion_report,
    reindex_document,
)


# Load the Gemini API key before initializing embeddings.
load_dotenv()


def test_persisted_collection():
    """The existing Chroma collection should contain 38 chunks."""

    store = get_vector_store()

    assert store._collection.count() == 38


def test_ingestion_report():
    """The report should reflect the actual indexed corpus."""

    report = get_ingestion_report()

    assert report["documents_indexed"] == 19
    assert report["chunks_indexed"] == 38

    assert report["documents_by_type"] == {
        "policy": 6,
        "sop": 5,
        "historical_claim": 8,
    }


def test_retrieval_preserves_metadata():
    """Retrieved chunks must contain provenance information."""

    store = get_vector_store()

    results = store.similarity_search(
        "What does comprehensive motor insurance cover?",
        k=1,
        filter={"source_type": "policy"},
    )

    assert len(results) == 1

    metadata = results[0].metadata

    required_fields = [
        "document_id",
        "source_type",
        "title",
        "version",
        "department",
        "access_level",
        "source",
        "page",
        "chunk_id",
    ]

    for field in required_fields:
        assert field in metadata


def test_reindex_document():
    """Reindexing an unchanged document must not inflate the collection."""

    store = get_vector_store()

    before = store._collection.count()

    report = reindex_document("POL-001")

    after = store._collection.count()

    assert before == after
    assert report["document_id"] == "POL-001"
    assert report["obsolete_chunks_removed"] == 0