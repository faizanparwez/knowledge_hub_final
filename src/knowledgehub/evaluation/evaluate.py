import json, csv
from pathlib import Path
from knowledgehub.generation.service import RETRIEVERS, answer_question
from knowledgehub.evaluation.faithfulness import evaluate_faithfulness

STRATEGIES = ("dense", "bm25", "hybrid")

def reciprocal_rank(docs, relevant):
    return next((1/i for i,d in enumerate(docs[:5],1) if d.metadata.get("document_id") in relevant), 0.0)

def recall_at_5(docs, relevant):
    if not relevant: return None
    return len({d.metadata.get("document_id") for d in docs[:5]} & set(relevant)) / len(set(relevant))

def evaluate(golden_path="data/evaluation/rag_golden_questions.json", output_path="data/evaluation/day33_report.json", generate=False):
    cases=json.loads(Path(golden_path).read_text(encoding="utf-8"))
    if len(cases)!=20: raise ValueError("Golden set must have exactly 20 questions")
    missing=[c["id"] for c in cases if not c.get("unanswerable") and (not c.get("expected_sources") or not c.get("answer_facts"))]
    if missing: raise ValueError(f"Annotate source IDs and key facts from actual corpus first: {missing}")
    report={}
    for strategy in STRATEGIES:
        rows=[]
        for c in cases:
            docs=RETRIEVERS[strategy](c["question"], top_k=5)
            relevant=c.get("expected_sources",[])
            row={"id":c["id"], "recall_at_5":recall_at_5(docs,relevant), "mrr":reciprocal_rank(docs,relevant) if relevant else None, "ranked_chunk_ids":[d.metadata.get("chunk_id") for d in docs]}
            if generate:
                response=answer_question(c["question"],strategy=strategy,top_k=5)
                retrieved_ids={d["chunk_id"] for d in response["retrieved_chunks"]}
                row["citation_validity"]=all(x["chunk_id"] in retrieved_ids for x in response["citations"]) and (response["abstained"] or bool(response["citations"]))
                row["abstention_correct"]=response["abstained"]==c.get("unanswerable",False)
                row["answer"]=response["answer"]
                if response["abstained"]:
                    row["faithfulness"] = None
                else:
                    context = "\n\n".join(
                    chunk["text"]
                    for chunk in response["retrieved_chunks"]
    )

                row["faithfulness"] = evaluate_faithfulness(
                answer=response["answer"],
                context=context
    )
            rows.append(row)
        def avg(key):
            vals=[r[key] for r in rows if r.get(key) is not None]
            return sum(vals)/len(vals) if vals else None
        report[strategy]={"metrics": {k:avg(k) for k in ("recall_at_5","mrr","citation_validity","abstention_correct","faithfulness")},"questions":rows}
    Path(output_path).parent.mkdir(parents=True,exist_ok=True)
    Path(output_path).write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--generate",action="store_true");a=p.parse_args()
    print(json.dumps({k:v["metrics"] for k,v in evaluate(generate=a.generate).items()},indent=2))
