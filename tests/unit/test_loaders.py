from src.knowledgehub.ingestion.loaders import load_documents


def test_all_documents_load():
    """All 19 official documents should load successfully."""

    documents, failures = load_documents()

    document_ids = {
        doc.metadata["document_id"]
        for doc in documents
    }

    assert len(document_ids) == 19
    assert len(failures) == 0


def test_all_source_types_present():
    """The corpus must contain policies, SOPs and historical claims."""

    documents, _ = load_documents()

    source_types = {
        doc.metadata["source_type"]
        for doc in documents
    }

    assert source_types == {
        "policy",
        "sop",
        "historical_claim",
    }


def test_loader_preserves_provenance():
    """Every loaded page must retain its source and page number."""

    documents, _ = load_documents()

    for doc in documents:
        assert "source" in doc.metadata
        assert "page" in doc.metadata
        assert "document_id" in doc.metadata


def test_missing_pdf_is_reported(tmp_path):
    """Missing source files must be reported rather than silently skipped."""

    import json

    # Create a temporary dataset with one valid metadata record,
    # but deliberately do not create its PDF.
    metadata_dir = tmp_path / "metadata"
    metadata_dir.mkdir()

    record = {
        "document_id": "TEST-001",
        "source_type": "policy",
        "title": "Missing Test Policy",
        "version": "1.0",
        "department": "motor_claims",
        "access_level": "shared",
        "effective_date": None,
        "file_pdf": "rag_documents/policies/missing.pdf",
    }

    metadata_file = metadata_dir / "document_metadata.json"
    metadata_file.write_text(
        json.dumps([record]),
        encoding="utf-8",
    )

    documents, failures = load_documents(data_root=str(tmp_path))

    assert len(documents) == 0
    assert len(failures) == 1
    assert "File not found" in failures[0]["error"]