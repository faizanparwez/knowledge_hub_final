"""Offline RAG retrieval & generation evaluation runner (Day 33)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from uuid import uuid4

from knowledgehub.evaluation.faithfulness import evaluate_faithfulness
from knowledgehub.generation.service import RETRIEVERS, answer_question
from knowledgehub.security.filters import build_filters

STRATEGIES = ("dense", "bm25", "hybrid")


def reciprocal_rank(docs, relevant):
    return next(
        (1 / i for i, d in enumerate(docs[:5], 1) if d.metadata.get("document_id") in relevant),
        0.0,
    )


def recall_at_5(docs, relevant):
    if not relevant:
        return None
    found = {d.metadata.get("document_id") for d in docs[:5]}
    return len(found & set(relevant)) / len(set(relevant))


def _average(rows, key):
    values = [r[key] for r in rows if r.get(key) is not None]
    return sum(values) / len(values) if values else None


def evaluate(
    golden_path: str = "data/evaluation/rag_golden_questions.json",
    output_path: str = "data/evaluation/day33_report.json",
    generate: bool = False,
    role: str = "claims_reviewer",
) -> dict:
    cases = json.loads(Path(golden_path).read_text(encoding="utf-8"))
    if len(cases) != 20:
        raise ValueError("Golden set must have exactly 20 questions")

    missing = [
        c["id"]
        for c in cases
        if not c.get("unanswerable") and (not c.get("expected_sources") or not c.get("answer_facts"))
    ]
    if missing:
        raise ValueError(f"Annotate source IDs and key facts from actual corpus first: {missing}")

    filters = build_filters(role=role)
    report = {}

    for strategy in STRATEGIES:
        rows = []
        for case in cases:
            docs = RETRIEVERS[strategy](case["question"], top_k=5, filters=filters)
            relevant = case.get("expected_sources", [])
            row = {
                "id": case["id"],
                "recall_at_5": recall_at_5(docs, relevant),
                "mrr": reciprocal_rank(docs, relevant) if relevant else None,
                "ranked_chunk_ids": [d.metadata.get("chunk_id") for d in docs],
            }
            if generate:
                response = answer_question(
                    case["question"],
                    strategy=strategy,
                    top_k=5,
                    role=role,
                    user_id=f"eval_{role}",
                    session_id=str(uuid4()),
                )
                retrieved_ids = {d["chunk_id"] for d in response["retrieved_chunks"]}
                row["citation_validity"] = all(
                    x["chunk_id"] in retrieved_ids for x in response["citations"]
                ) and (response["abstained"] or bool(response["citations"]))
                row["abstention_correct"] = response["abstained"] == case.get("unanswerable", False)
                row["answer"] = response["answer"]
                if response["abstained"]:
                    row["faithfulness"] = None
                else:
                    context = "\n\n".join(chunk["text"] for chunk in response["retrieved_chunks"])
                    row["faithfulness"] = evaluate_faithfulness(answer=response["answer"], context=context)
            rows.append(row)

        report[strategy] = {
            "metrics": {
                k: _average(rows, k)
                for k in ("recall_at_5", "mrr", "citation_validity", "abstention_correct", "faithfulness")
            },
            "questions": rows,
        }

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--role", default="claims_reviewer", choices=("claims_officer", "claims_reviewer"))
    args = parser.parse_args()
    print(json.dumps({k: v["metrics"] for k, v in evaluate(generate=args.generate, role=args.role).items()}, indent=2))
