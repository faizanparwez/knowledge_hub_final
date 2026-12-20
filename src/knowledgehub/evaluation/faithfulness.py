from langchain_core.prompts import ChatPromptTemplate
from knowledgehub.generation.service import llm

FAITHFULNESS_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        """
You are evaluating a RAG-generated answer.

Determine whether every factual claim in the answer
is supported by the supplied context.

Rules:
1. Evaluate only against the supplied context.
2. Do not use external knowledge.
3. Unsupported factual claims are unfaithful.
4. Citations alone do not prove faithfulness.
5. Return only PASS or FAIL.
"""
    ),
    (
        "human",
        """
Context:
{context}

Answer:
{answer}

Is the answer faithful to the context?
"""
    )
])

def evaluate_faithfulness(answer, context):

    if not answer or not context:
        return None

    prompt = FAITHFULNESS_PROMPT.invoke({
        "answer": answer,
        "context": context
    })

    response = llm().invoke(prompt)

    content = response.content

    if isinstance(content, str):
        result = content.strip()
    else:
        result = " ".join(
            block.get("text", "")
            for block in content
            if isinstance(block, dict)
            and block.get("type") == "text"
        ).strip()

    if result == "PASS":
        return 1.0

    if result == "FAIL":
        return 0.0

    return None