import json
from pathlib import Path


def load_metadata(
    metadata_path: str = "data/metadata/document_metadata.json"
) -> list[dict]:
    """
    Load the document metadata records supplied with the data pack.

    Each record describes one logical document and provides
    its document ID, source type, title, access level, and file paths.
    """

    path = Path(metadata_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Metadata file not found: {metadata_path}"
        )

    with open(path, "r", encoding="utf-8") as file:
        records = json.load(file)

    if not isinstance(records, list):
        raise ValueError(
            "Document metadata must be a list of records"
        )

    return records

REQUIRED_FIELDS = [
    "document_id",
    "source_type",
    "title",
    "version",
    "department",
    "access_level",
]


def validate_metadata(record: dict) -> dict:
    """
    Validate mandatory metadata.

    effective_date is optional because some official documents
    do not provide an effective date.
    """

    for field in REQUIRED_FIELDS:

        if field not in record:
            raise ValueError(
                f"{record.get('document_id', 'Unknown')}: "
                f"Missing required metadata field: {field}"
            )

        value = record[field]

        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"{record.get('document_id', 'Unknown')}: "
                f"Invalid metadata value for: {field}"
            )

    # If an effective date is provided, it must be a valid string.
    # An absent or null effective date is allowed.
    effective_date = record.get("effective_date")

    if effective_date is not None:
        if not isinstance(effective_date, str) or not effective_date.strip():
            raise ValueError(
                f"{record.get('document_id', 'Unknown')}: "
                "Invalid effective_date"
            )

    return record