from src.knowledgehub.ingestion.loaders import load_documents
from src.knowledgehub.ingestion.normalizer import normalise_documents
from src.knowledgehub.ingestion.chunking import chunk_documents


def test_normalization_preserves_documents():
    """Normalization should preserve document count and metadata."""

    documents, _ = load_documents()

    normalized = normalise_documents(documents)

    assert len(normalized) == len(documents)

    for original, updated in zip(documents, normalized):
        assert original.metadata == updated.metadata
        assert original is not updated


def test_chunking_creates_chunks():
    """Recursive splitting should produce non-empty chunks."""

    documents, _ = load_documents()

    normalized = normalise_documents(documents)

    chunks = chunk_documents(
        normalized,
        chunk_size=500,
        chunk_overlap=50,
    )

    assert len(chunks) > 0
    assert all(chunk.page_content.strip() for chunk in chunks)


def test_chunking_preserves_metadata():
    """Every chunk should retain the required business metadata."""

    documents, _ = load_documents()

    normalized = normalise_documents(documents)

    chunks = chunk_documents(normalized)

    required_fields = [
        "document_id",
        "source_type",
        "title",
        "version",
        "department",
        "access_level",
        "source",
        "page",
    ]

    for chunk in chunks:
        for field in required_fields:
            assert field in chunk.metadata


def test_chunking_configuration():
    """Different chunk sizes should produce different chunk counts."""

    documents, _ = load_documents()

    normalized = normalise_documents(documents)

    small_chunks = chunk_documents(
        normalized,
        chunk_size=500,
        chunk_overlap=50,
    )

    large_chunks = chunk_documents(
        normalized,
        chunk_size=900,
        chunk_overlap=50,
    )

    assert len(small_chunks) >= len(large_chunks)