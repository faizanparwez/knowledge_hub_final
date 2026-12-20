import pytest

from src.knowledgehub.ingestion.metadata import (
    load_metadata,
    validate_metadata,
)


def test_metadata_records_load():
    """The official data pack should contain 19 metadata records."""

    records = load_metadata()

    assert len(records) == 19


def test_valid_metadata():
    """A valid metadata record should pass validation."""

    records = load_metadata()

    result = validate_metadata(records[0])

    assert result["document_id"] == "POL-001"


def test_missing_required_field():
    """Missing mandatory metadata must be rejected."""

    record = load_metadata()[0].copy()

    del record["access_level"]

    with pytest.raises(ValueError, match="Missing required metadata field"):
        validate_metadata(record)


def test_invalid_metadata_value():
    """Empty mandatory metadata values must be rejected."""

    record = load_metadata()[0].copy()

    record["document_id"] = ""

    with pytest.raises(ValueError, match="Invalid metadata value"):
        validate_metadata(record)


def test_unknown_effective_date():
    """An unknown effective date should not be invented."""

    record = load_metadata()[0].copy()

    record["effective_date"] = None

    result = validate_metadata(record)

    assert result["effective_date"] is None