from langchain_core.documents import Document


def normalise_documents(
    documents: list[Document]
) -> list[Document]:
    """
    Normalize document text while preserving its meaning
    and original provenance metadata.
    """

    normalised = []

    for doc in documents:

        # Normalize Windows and older Mac line endings.
        text = doc.page_content.replace("\r\n", "\n").replace("\r", "\n")

        # Remove trailing whitespace from each line.
        lines = [line.rstrip() for line in text.split("\n")]

        # Reconstruct the text without changing paragraph boundaries.
        text = "\n".join(lines).strip()

        # Reject documents with no readable content.
        if not text:
            raise ValueError(
                f"Empty document: {doc.metadata.get('document_id', 'Unknown')}"
            )

        # Create a new Document instead of modifying the original.
        normalised.append(
            Document(
                page_content=text,
                metadata=doc.metadata.copy()
            )
        )

    return normalised