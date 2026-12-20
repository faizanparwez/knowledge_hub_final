# KnowledgeHub
KnowledgeHub is an incremental AI-powered motor insurance knowledge and claims-assistance project for Northstar Assurance.

The project is developed progressively from Day 32 to Day 40.



# Day 32: Document Ingestion and ChromaDB Knowledge Base
# Objective:
Build a repeatable document ingestion service that loads insurance documents, validates metadata, normalizes text, creates chunks, generates Gemini embeddings, and persists them in ChromaDB.



The indexed knowledge base will support retrieval and RAG capabilities introduced in subsequent increments.

# Dataset
The official synthetic corpus contains 19 logical documents.

 Source Type	Documents	Indexed Chunks
Insurance policies	6	14
Standard operating procedures	5	11
Historical claim summaries	8	13
Total	19	38
Each logical document is provided in PDF and TXT formats.

PDFs are currently the primary ingestion source. TXT files are retained as alternative representations and for future loader testing.

Business metadata is supplied through:

data/metadata/document_metadata.json

Additional synthetic claims, policy records, coverage rules, evaluation datasets and agent scenarios are retained for later days.



# Architecture
The Day 32 ingestion pipeline follows:

document_metadata.json
         |
         v
  Metadata validation
         |
         v
   PDF document loading
         |
         v
   LangChain Documents
         |
         v
   Text normalization
         |
         v
   Recursive chunking
         |
         v
   Deterministic chunk IDs
         |
         v
   Gemini embeddings
         |
         v
   Persistent ChromaDB
         |
         v
   Retrieval and reporting

# Module Responsibilities
File	Responsibility
metadata.py	Reads and validates official document metadata.
loaders.py	Loads source PDFs and attaches business metadata to LangChain Documents.
normalizer.py	Normalizes extracted text while preserving metadata.
chunking.py	Splits Documents into retrieval chunks using configurable parameters.
indexer.py	Generates embeddings, indexes chunks, manages reindexing and produces ingestion reports.
scripts/ingest_all.py	Orchestrates the complete ingestion pipeline.
tests/unit/	Tests metadata, loading, normalization and chunking.
tests/integration/	Tests Chroma persistence, retrieval and reindexing.
notebooks/day32_demo.ipynb	Demonstrates the integrated ingestion workflow with saved outputs.
notebooks/02_chunking_comparison.ipynb	Records recursive and semantic chunking experiments.

# Metadata
Every indexed chunk retains:

document_id
source_type
title
version
department
access_level
source
page, where available
chunk_id
Effective dates are preserved when supplied.

Unknown dates are not invented. Null values are omitted from Chroma metadata because the vector store requires supported metadata value types.

# Project Structure
knowledge_hub/
|
+-- data/
|   +-- rag_documents/
|   |   +-- policies/
|   |   +-- sops/
|   |   +-- historical_claims/
|   +-- metadata/
|   +-- structured_data/
|   +-- evaluation/
|   +-- agent_scenarios/
|
+-- notebooks/
|   +-- 02_chunking_comparison.ipynb
|   +-- day32_demo.ipynb
|
+-- src/
|   +-- knowledgehub/
|       +-- ingestion/
|           +-- loaders.py
|           +-- metadata.py
|           +-- normalizer.py
|           +-- chunking.py
|           +-- indexer.py
|
+-- scripts/
|   +-- ingest_all.py
|
+-- tests/
|   +-- unit/
|   +-- integration/
|
+-- storage/
|   +-- chroma_db/
|
+-- .env.example
+-- .gitignore
+-- requirements.txt
+-- README.md

# Environment Setup
The current local implementation uses Python virtual environments.

Note: The original training instructions specified Conda. The local implementation uses venv.

# Create the environment:

python -m venv .venv
Activate it on Windows PowerShell:

.\.venv\Scripts\Activate.ps1
Install dependencies:

python -m pip install -r requirements.txt
Create .env using .env.example.

Required environment variable:

GOOGLE_API_KEY=your_api_key_here
Never commit the real .env file.

Configuration
Chunking
Strategy: RecursiveCharacterTextSplitter

Chunk size: 500 characters
Chunk overlap: 50 characters
Embeddings
Provider: Google Gemini

Model: models/gemini-embedding-001

Vector Store
Database: ChromaDB
Collection: knowledgehub_claims
Persistence directory: storage/chroma_db
Chunk IDs: {document_id}-chunk-{index}
Run Ingestion
From the project root:

python -m scripts.ingest_all
The script:

Loads official document metadata.
Validates metadata records.
Loads supported source PDFs.
Normalizes document text.
Splits documents into chunks.
Generates embeddings and indexes chunks.
Produces an ingestion report.
Current verified result:

19 logical documents indexed
38 chunks persisted
0 failed files
Run Tests
Run the updated test suite:

python -m pytest tests/unit tests/integration -v
Latest verified result:

17 passed
Tests cover:

Metadata loading and validation
Missing and invalid metadata
Document loading
Missing source files
Text normalization
Metadata preservation
Chunking
Chroma persistence
Retrieval provenance
Individual document reindexing
Integration tests currently use the existing local Chroma collection and require a configured Gemini API key.

Demonstration Notebooks
day32_demo.ipynb
Demonstrates:

Official corpus loading
Metadata validation
Provenance
Text normalization
Chunk creation
Persistent Chroma reopening
Retrieval from policies, SOPs and historical claims
Ingestion reporting
02_chunking_comparison.ipynb
Compares:

Recursive 500/50
Recursive 900/50
Semantic chunking with a 90th-percentile boundary threshold
Saved notebook outputs provide demonstration evidence without requiring a live execution.

Design Decisions
Metadata-driven ingestion
The official metadata file identifies source documents and provides business attributes.

PDF loaders contribute technical provenance such as source path and page number.

These metadata sources are combined before chunking.

# Chunking strategy
Recursive 500/50 was selected as the Day 32 baseline.

It provides predictable chunk sizes and does not require embedding calls during boundary detection.

Semantic chunking preserved some policy conditions more coherently but introduced additional embedding cost and variable chunk sizes.

Deterministic indexing
Chunk IDs follow:

{document_id}-chunk-{index}
Repeated indexing of unchanged documents was verified not to increase the stored chunk count.

Persistence
ChromaDB stores chunk text, embeddings, metadata and collection/index information.

Persistence was verified by reopening the collection in a fresh Python process and retrieving chunks from all three source groups.

# Known Limitations
Current production ingestion uses PDFs only.
Some official records do not contain effective dates.
Reindexing is not fully atomic.
Full-corpus ingestion does not yet remove obsolete chunks when a source document becomes shorter.
Gemini API access is required for embedding operations and similarity queries.
Integration tests currently depend on an existing local Chroma collection.
Retrieval quality has not yet been evaluated against the full golden question set.
The local environment uses venv rather than the trainer-specified Conda environment.
Next Increment
Day 33 will extend the persisted knowledge base with retrieval and grounded RAG capabilities.

The Day 32 ingestion components remain reusable.

# ----------------------------------------