"""AI microservice. Uses an LLM if LLM_URL, LLM_API_KEY and LLM_MODEL are set
(any OpenAI-compatible chat endpoint); otherwise returns the retrieved notes."""
import json
import os
import urllib.request

from fastapi import FastAPI
from pydantic import BaseModel, Field

from rag import build_prompt, load, retrieve

app = FastAPI(title="AI assistant service")


class Query(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    portfolio: str = ""


@app.post("/ask")
def ask(q: Query):
    passages = retrieve(q.question, load())
    if not passages:
        return {"answer": "My notes do not cover that.", "sources": []}
    url, key, model = (os.getenv(n) for n in ("LLM_URL", "LLM_API_KEY", "LLM_MODEL"))
    answer = " ".join(passages)
    if url and key and model:
        body = {"model": model, "messages": [
            {"role": "user", "content": build_prompt(q.question, passages, q.portfolio)}]}
        request = urllib.request.Request(url, json.dumps(body).encode(), {
            "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                answer = json.load(response)["choices"][0]["message"]["content"]
        except (OSError, KeyError, ValueError):
            answer = "LLM unavailable. From the notes: " + answer
    return {"answer": answer, "sources": passages}
