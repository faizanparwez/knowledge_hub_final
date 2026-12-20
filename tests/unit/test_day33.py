from langchain_core.documents import Document
from knowledgehub.retrieval.hybrid import rrf
from knowledgehub.generation.prompts import format_context, page_label
from knowledgehub.evaluation.evaluate import recall_at_5, reciprocal_rank

def doc(cid, did="SOP-001"):
    return Document(page_content="sample", metadata={"chunk_id":cid,"document_id":did,"page":0,"source_type":"sop"})

def test_rrf_deduplicates():
    result=rrf([[doc("SOP-001-chunk-0"),doc("SOP-001-chunk-1")],[doc("SOP-001-chunk-0")]])
    assert len(result)==2 and result[0].metadata["chunk_id"]=="SOP-001-chunk-0"

def test_page(): assert page_label({"page":0,"page_label":"1"})=="1"
def test_context(): assert "SOP-001-chunk-0" in format_context([doc("SOP-001-chunk-0")])
def test_metrics():
    docs=[doc("A-chunk-0","A"),doc("B-chunk-0","B")]
    assert recall_at_5(docs,["A","C"])==0.5
    assert reciprocal_rank(docs,["B"])==0.5
