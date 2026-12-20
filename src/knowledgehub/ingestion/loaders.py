from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document

from .metadata import load_metadata, validate_metadata


def load_documents(
    data_root: str = "data"
) -> tuple[list[Document], list[dict]]:
    """
    Load official documents using their metadata records.

    Returns:
        documents: Successfully loaded LangChain Documents.
        failures: Files that could not be loaded, with reasons.
    """

    documents = []
    failures = []

    records = load_metadata(
        str(Path(data_root) / "metadata" / "document_metadata.json")
    )

    for record in records:
        try:
            # Validate the record before attempting to load its file.
            validate_metadata(record)

            # Resolve the PDF path relative to the data directory.
            file_path = Path(data_root) / record["file_pdf"]

            if not file_path.is_file():
                raise FileNotFoundError(f"File not found: {file_path}")

            # Extract one LangChain Document per PDF page.
            loaded_docs = PyPDFLoader(str(file_path)).load()

            # Reject empty or unreadable document content.
            if not loaded_docs or not any(
                doc.page_content.strip() for doc in loaded_docs
            ):
                raise ValueError("Document contains no readable text")

            for doc in loaded_docs:
                # Attach official metadata without discarding loader metadata.
                for key, value in record.items():
                    if key not in ("file_pdf", "file_txt_mirror"):
                        doc.metadata[key] = value

                # Chroma does not accept None as a metadata value.
                doc.metadata = {
                    key: value
                    for key, value in doc.metadata.items()
                    if value is not None
                }

                documents.append(doc)

        except Exception as error:
            failures.append({
                "file": record.get("file_pdf", "Unknown"),
                "error": str(error),
            })

    return documents, failures