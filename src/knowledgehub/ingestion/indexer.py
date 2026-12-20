from collections import defaultdict
from .loaders import load_documents
from .normalizer import normalise_documents
from .chunking import chunk_documents
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma
from collections import defaultdict
from pathlib import Path
from dotenv import load_dotenv

EMBEDDING_MODEL = "models/gemini-embedding-001"
COLLECTION_NAME = "knowledgehub_claims"
PROJECT_ROOT = Path(__file__).resolve().parents[3]

load_dotenv(PROJECT_ROOT / ".env")

PERSIST_DIRECTORY = str(
    PROJECT_ROOT / "storage" / "chroma_db"
)


def get_collection_status() -> dict:
    """Inspect local Chroma persistence directory without generating embeddings."""
    persist_path = Path(PERSIST_DIRECTORY)
    exists = persist_path.is_dir() and any(persist_path.iterdir())
    status = {
        "persist_directory": PERSIST_DIRECTORY,
        "collection": COLLECTION_NAME,
        "exists": exists,
        "chunks_indexed": None,
        "status": "ready" if exists else "not_indexed",
    }
    if not exists:
        return status
    try:
        import chromadb
        client = chromadb.PersistentClient(path=PERSIST_DIRECTORY)
        collection = client.get_collection(COLLECTION_NAME)
        count = collection.count()
        status["chunks_indexed"] = count
        status["status"] = "ready" if count > 0 else "empty"
    except Exception as exc:
        status["status"] = "unavailable"
        status["error"] = type(exc).__name__
    return status


def get_vector_store() -> Chroma:
    """
    Open or create the persistent Chroma collection.
    """

    embeddings = GoogleGenerativeAIEmbeddings(
        model=EMBEDDING_MODEL
    )

    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=PERSIST_DIRECTORY,
    )


def index_documents(chunks: list[Document]) -> dict:
    """
    Index chunks using deterministic IDs.

    Re-ingesting the same chunks updates existing records
    rather than creating duplicate IDs.
    """

    vector_store = get_vector_store()

    # Track chunk numbering separately for each source document.
    chunk_counters = defaultdict(int)

    chunk_ids = []

    for chunk in chunks:
        document_id = chunk.metadata["document_id"]

        index = chunk_counters[document_id]

        chunk_id = f"{document_id}-chunk-{index}"

        chunk.metadata["chunk_id"] = chunk_id

        chunk_ids.append(chunk_id)

        chunk_counters[document_id] += 1

    # Add or update records using their deterministic IDs.
    vector_store.add_documents(
        documents=chunks,
        ids=chunk_ids,
    )

    return {
        "chunks_indexed": len(chunks),
        "documents_indexed": len(chunk_counters),
        "collection": COLLECTION_NAME,
        "persist_directory": PERSIST_DIRECTORY,
    }

def reindex_document(document_id: str) -> dict:
    """
    Reindex one document using its latest source content.

    Existing chunks are removed only after the replacement
    has been loaded and prepared successfully.
    """

    # Load the official corpus and identify the requested document.
    documents, failures = load_documents()

    if failures:
        raise ValueError(
            f"Cannot reindex safely. Loading failures: {failures}"
        )

    # Select only pages belonging to the requested document.
    selected_docs = [
        doc for doc in documents
        if doc.metadata["document_id"] == document_id
    ]

    if not selected_docs:
        raise ValueError(
            f"Document not found: {document_id}"
        )

    # Normalize and chunk the replacement content first.
    normalised_docs = normalise_documents(selected_docs)

    chunks = chunk_documents(
        normalised_docs,
        chunk_size=500,
        chunk_overlap=50
    )

    if not chunks:
        raise ValueError(
            f"No chunks generated for: {document_id}"
        )

        # Open the existing persistent collection.
    vector_store = get_vector_store()

    # Generate deterministic IDs for the replacement chunks.
    new_ids = [
        f"{document_id}-chunk-{i}"
        for i in range(len(chunks))
    ]

    # Attach chunk IDs to metadata.
    for chunk, chunk_id in zip(chunks, new_ids):
        chunk.metadata["chunk_id"] = chunk_id

    # Generate embeddings BEFORE modifying existing Chroma records.
    embeddings = vector_store._embedding_function.embed_documents(
        [chunk.page_content for chunk in chunks]
    )

    # Identify the existing chunks belonging to this document.
    existing = vector_store.get(
        where={"document_id": document_id}
    )

    old_ids = existing["ids"]

    # Update or insert the replacement chunks.
    vector_store._collection.upsert(
        ids=new_ids,
        embeddings=embeddings,
        documents=[chunk.page_content for chunk in chunks],
        metadatas=[chunk.metadata for chunk in chunks],
    )

    # Remove obsolete chunks if the updated document became shorter.
    obsolete_ids = set(old_ids) - set(new_ids)

    if obsolete_ids:
        vector_store.delete(ids=list(obsolete_ids))

    return {
        "document_id": document_id,
        "old_chunks_found": len(old_ids),
        "new_chunks_indexed": len(new_ids),
        "obsolete_chunks_removed": len(obsolete_ids),
    }

from collections import Counter


def get_ingestion_report(failures: list[dict] | None = None) -> dict:
    """
    Generate an ingestion report from the persisted Chroma collection.

    No new embeddings are generated.
    """

    if failures is None:
        failures = []

    vector_store = get_vector_store()

    # Retrieve stored IDs and metadata without retrieving embeddings.
    stored = vector_store.get(include=["metadatas"])

    metadata_records = stored["metadatas"]

    # Count chunks by source type.
    chunks_by_type = Counter(
        metadata["source_type"]
        for metadata in metadata_records
    )

    # Count unique logical documents by their document_id.
    document_ids = {
        metadata["document_id"]
        for metadata in metadata_records
    }

    # Count unique documents within each source type.
    documents_by_type = {}

    for source_type in chunks_by_type:
        documents_by_type[source_type] = len({
            metadata["document_id"]
            for metadata in metadata_records
            if metadata["source_type"] == source_type
        })

    return {
        "documents_indexed": len(document_ids),
        "chunks_indexed": len(stored["ids"]),
        "documents_by_type": documents_by_type,
        "chunks_by_type": dict(chunks_by_type),
        "skipped_files": len(failures),
        "errors": failures,
        "embedding_model": EMBEDDING_MODEL,
        "collection": COLLECTION_NAME,
        "persist_directory": PERSIST_DIRECTORY,
    }