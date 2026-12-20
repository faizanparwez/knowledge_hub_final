import re

from knowledgehub.reliability import retry_transient, TIMEOUT_SECONDS

from knowledgehub.generation.model import llm

from knowledgehub.generation.prompts import (
    GROUNDED_PROMPT,
    format_context,
    page_label,
)

from knowledgehub.retrieval.dense import dense_retrieve
from knowledgehub.retrieval.bm25 import bm25_retrieve
from knowledgehub.retrieval.hybrid import hybrid_retrieve

from knowledgehub.security.filters import (
    build_filters,
    metadata_matches,
)

from knowledgehub.conversation.memory import (
    get_history,
    add_message,
)

from knowledgehub.conversation.contextualizer import (
    contextualize_query,
)


RETRIEVERS = {
    "dense": dense_retrieve,
    "bm25": bm25_retrieve,
    "hybrid": hybrid_retrieve,
}

CITATION_RE = re.compile(
    r"(?<![\w-])([A-Za-z0-9_-]+-chunk-\d+)(?![\w-])"
)

INSUFFICIENT_ANSWER = "Insufficient evidence in retrieved documents."


def save_turn(user_id, session_id, question, answer):
    """
    Save the completed question-answer turn.
    """

    add_message(
        user_id=user_id,
        session_id=session_id,
        role="user",
        content=question,
    )

    add_message(
        user_id=user_id,
        session_id=session_id,
        role="assistant",
        content=answer,
    )


def answer_question(
    question,
    strategy="dense",
    source_types=None,
    top_k=None,
    session_id=None,
    role=None,
    department=None,
    version=None,
    effective_date=None,
    user_id=None,
):

    # ---------------------------------
    # 1. Input validation
    # ---------------------------------

    if not isinstance(question, str) or not question.strip():
        raise ValueError("question must not be empty")

    if strategy not in RETRIEVERS:
        raise ValueError(
            "Unknown or unavailable retrieval strategy"
        )

    if source_types is not None:
        allowed = {
            "policy",
            "sop",
            "historical_claim",
        }

        if (
            not isinstance(source_types, (list, tuple))
            or any(
                not isinstance(s, str) or s not in allowed
                for s in source_types
            )
        ):
            raise ValueError("Invalid source_types")

    limit = top_k if top_k is not None else 8

    if (
        not isinstance(limit, int)
        or isinstance(limit, bool)
        or not 1 <= limit <= 20
    ):
        raise ValueError("top_k must be between 1 and 20")

    # ---------------------------------
    # 2. Build authorization filters
    # ---------------------------------

    filters = build_filters(
        role=role,
        source_types=source_types,
        department=department,
        version=version,
        effective_date=effective_date,
    )

    # ---------------------------------
    # 3. Validate conversation identity
    # ---------------------------------

    if (
        not isinstance(user_id, str)
        or not user_id.strip()
        or not isinstance(session_id, str)
        or not session_id.strip()
    ):
        raise ValueError(
            "Authenticated user and session are required"
        )

    # ---------------------------------
    # 4. Retrieve conversation history
    # ---------------------------------

    history = get_history(
        user_id=user_id,
        session_id=session_id,
    )

    # ---------------------------------
    # 5. Contextualize the question
    # ---------------------------------

    rewritten_query = contextualize_query(
        question=question,
        history=history,
    )

    # ---------------------------------
    # 6. Secure document retrieval
    # ---------------------------------

    docs = RETRIEVERS[strategy](
        rewritten_query,
        top_k=limit,
        filters=filters,
    )

    # Defense-in-depth:
    # Only authorized documents can reach Gemini.

    docs = [
        doc for doc in docs
        if metadata_matches(doc.metadata, filters)
    ]

    indexed = {
        doc.metadata["chunk_id"]: doc
        for doc in docs
    }

    chunks = [
        {
            "chunk_id": doc.metadata["chunk_id"],
            "document_id": doc.metadata.get("document_id"),
            "source_type": doc.metadata.get("source_type"),
            "page": page_label(doc.metadata),
            "text": doc.page_content,
            "metadata": doc.metadata,
        }
        for doc in docs
    ]

    # ---------------------------------
    # 7. Handle missing evidence
    # ---------------------------------

    if not docs:

        save_turn(
            user_id,
            session_id,
            question,
            INSUFFICIENT_ANSWER,
        )

        return {
            "answer": INSUFFICIENT_ANSWER,
            "citations": [],
            "retrieved_chunks": [],
            "abstained": True,
            "applied_filters": filters,
            "rewritten_query": rewritten_query,
        }

    # ---------------------------------
    # 8. Generate grounded answer
    # ---------------------------------

    try:
        # A new model invocation is retried only for temporary provider errors.
        message = retry_transient(lambda: llm().invoke(
            GROUNDED_PROMPT.invoke({
                "context": format_context(docs),
                "question": question,
            }),
            timeout=TIMEOUT_SECONDS,
        ))
    except Exception:
        # Retrieval succeeded, generation did not. Do not misreport success.
        unavailable = "Answer generation is currently unavailable. Retrieved sources are provided for manual review."
        citations = [
            {
                "chunk_id": cid,
                "document_id": doc.metadata.get("document_id"),
                "page": page_label(doc.metadata),
                "source_type": doc.metadata.get("source_type"),
            }
            for cid, doc in indexed.items()
        ]
        save_turn(user_id, session_id, question, unavailable)
        return {
            "answer": unavailable,
            "citations": citations,
            "retrieved_chunks": chunks,
            "abstained": True,
            "generation_unavailable": True,
            "applied_filters": filters,
            "rewritten_query": rewritten_query,
        }
    if isinstance(message.content, str):
        text = message.content.strip()

    else:
        text = "\n".join(
            block["text"]
            for block in message.content
            if (
                isinstance(block, dict)
                and block.get("type") == "text"
            )
        ).strip()

    # ---------------------------------
    # 9. Extract citations
    # ---------------------------------

    ids = list(
        dict.fromkeys(
            CITATION_RE.findall(text)
        )
    )

    valid = [
        cid for cid in ids
        if cid in indexed
    ]

    # ---------------------------------
    # 10. Validate citations
    # ---------------------------------

    if (
        "INSUFFICIENT_EVIDENCE" in text
        or not valid
        or len(valid) != len(ids)
    ):

        save_turn(
            user_id,
            session_id,
            question,
            INSUFFICIENT_ANSWER,
        )

        return {
            "answer": INSUFFICIENT_ANSWER,
            "citations": [],
            "retrieved_chunks": chunks,
            "abstained": True,
            "applied_filters": filters,
            "rewritten_query": rewritten_query,
        }

    # ---------------------------------
    # 11. Build citation details
    # ---------------------------------

    citations = [
        {
            "chunk_id": cid,
            "document_id": indexed[cid].metadata.get(
                "document_id"
            ),
            "page": page_label(
                indexed[cid].metadata
            ),
            "source_type": indexed[cid].metadata.get(
                "source_type"
            ),
        }
        for cid in valid
    ]

    # ---------------------------------
    # 12. Save conversation
    # ---------------------------------

    save_turn(
        user_id,
        session_id,
        question,
        text,
    )

    # ---------------------------------
    # 13. Return response
    # ---------------------------------

    return {
        "answer":text,
        "citations": citations,
        "retrieved_chunks": chunks,
        "abstained": False,
        "applied_filters": filters,
        "rewritten_query": rewritten_query,
    }