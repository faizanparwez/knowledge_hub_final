"""
KnowledgeHub Day 32: Document Ingestion Service.

Run from the project root:

    python -m scripts.ingest_all
"""

from dotenv import load_dotenv

from src.knowledgehub.ingestion.loaders import load_documents
from src.knowledgehub.ingestion.normalizer import normalise_documents
from src.knowledgehub.ingestion.chunking import chunk_documents
from src.knowledgehub.ingestion.indexer import (
    index_documents,
    get_ingestion_report,
)


def run_ingestion() -> dict:
    """
    Execute the complete KnowledgeHub ingestion pipeline.

    Returns:
        A dictionary containing the ingestion report.
    """

    # Load the Gemini API key from the local .env file.
    load_dotenv()

    # Step 1: Load the official corpus using document_metadata.json.
    # Failed documents are recorded separately.
    documents, failures = load_documents()

    # Step 2: Normalize text without losing provenance metadata.
    normalised_docs = normalise_documents(documents)

    # Step 3: Split documents into final retrieval chunks.
    # Recursive 500/50 is our selected Day 32 baseline.
    chunks = chunk_documents(
        normalised_docs,
        chunk_size=500,
        chunk_overlap=50,
    )

    # Step 4: Generate Gemini embeddings and index chunks in Chroma.
    # Deterministic chunk IDs prevent duplicate-count inflation.
    if chunks:
        index_documents(chunks)

    # Step 5: Read the actual persisted collection statistics.
    report = get_ingestion_report(failures)

    # Step 6: Print the ingestion summary.
    print("\n========== KnowledgeHub Ingestion Report ==========")

    print(f"Documents indexed: {report['documents_indexed']}")
    print(f"Chunks indexed:    {report['chunks_indexed']}")

    print("\nDocuments by source type:")
    for source_type, count in report["documents_by_type"].items():
        print(f"  {source_type}: {count}")

    print("\nChunks by source type:")
    for source_type, count in report["chunks_by_type"].items():
        print(f"  {source_type}: {count}")

    print(f"\nSkipped files:     {report['skipped_files']}")
    print(f"Embedding model:   {report['embedding_model']}")
    print(f"Collection:        {report['collection']}")
    print(f"Persistence path:  {report['persist_directory']}")

    if report["errors"]:
        print("\nErrors:")
        for error in report["errors"]:
            print(f"  {error['file']}: {error['error']}")

    print("===================================================")

    return report


if __name__ == "__main__":
    run_ingestion()