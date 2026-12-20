import os
from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI


@lru_cache(maxsize=1)
def llm():
    return ChatGoogleGenerativeAI(
        model=os.getenv(
            "KNOWLEDGEHUB_CHAT_MODEL",
            "gemini-3.5-flash-lite",
        ),
        temperature=0,
    )