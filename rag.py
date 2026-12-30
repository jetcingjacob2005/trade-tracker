"""Small retrieval step for RAG: TF-IDF ranking over paragraphs, no external libraries."""
import math
import os
import re
from collections import Counter

STOP = set("a an the is are of on in to and or what how why does do it for this that my".split())


def words(text):
    return [w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP]


def load():
    path = os.path.join(os.path.dirname(__file__), "knowledge.md")
    with open(path, encoding="utf-8") as f:
        return [p.strip() for p in f.read().split("\n\n") if p.strip()]


def retrieve(question, docs, k=2):
    counts = [Counter(words(d)) for d in docs]
    idf = {w: math.log(len(docs) / sum(w in c for c in counts)) + 1
           for c in counts for w in c}
    query = set(words(question))
    scored = []
    for doc, c in zip(docs, counts):
        norm = math.sqrt(sum((n * idf[w]) ** 2 for w, n in c.items()))
        score = sum(c[w] * idf[w] ** 2 for w in query if w in c) / norm
        if score > 0:
            scored.append((score, doc))
    return [d for _, d in sorted(scored, reverse=True)[:k]]


def build_prompt(question, passages, portfolio):
    return ("Answer using only the notes and portfolio data. If they do not cover the question, say so.\n"
            f"Notes:\n{chr(10).join(passages)}\nPortfolio data:\n{portfolio}\nQuestion: {question}")
