"""
Smart Document RAG Pipeline — Query API
-----------------------------------------
FastAPI endpoint for querying the vector store.
Supports:
- Single document query
- Multi-document query (all indexed docs)
- Streaming responses
- Source attribution
"""

import os
import json
import pickle
from pathlib import Path
from typing import Optional

import faiss
import numpy as np
from openai import OpenAI
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
INDEX_DIR = Path("vector_store")

app = FastAPI(
    title="Smart Document RAG API",
    description="Query your indexed documents with AI",
    version="1.0.0"
)


# ─── Models ───────────────────────────────────────────────────────────────────

class QueryRequest(BaseModel):
    question: str
    doc_id: Optional[str] = None  # None = search all docs
    top_k: int = 5
    stream: bool = False


class QueryResponse(BaseModel):
    answer: str
    sources: list[dict]
    doc_ids_searched: list[str]
    confidence: str


# ─── Retrieval ────────────────────────────────────────────────────────────────

def embed_query(question: str) -> np.ndarray:
    """Embed the query question."""
    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=[question]
    )
    vec = np.array([response.data[0].embedding], dtype=np.float32)
    faiss.normalize_L2(vec)
    return vec


def get_available_docs() -> dict:
    """Load document registry."""
    registry_path = INDEX_DIR / "registry.json"
    if not registry_path.exists():
        return {}
    with open(registry_path) as f:
        return json.load(f)


def retrieve_chunks(question: str, doc_id: Optional[str], top_k: int) -> list[dict]:
    """Search FAISS index(es) and return top-k chunks with metadata."""
    query_vec = embed_query(question)
    registry = get_available_docs()

    if not registry:
        raise HTTPException(status_code=404, detail="No documents indexed yet. Run ingest.py first.")

    doc_ids_to_search = [doc_id] if doc_id else list(registry.keys())
    all_results = []

    for did in doc_ids_to_search:
        index_path = INDEX_DIR / f"{did}.index"
        meta_path = INDEX_DIR / f"{did}.meta"

        if not index_path.exists():
            continue

        index = faiss.read_index(str(index_path))
        with open(meta_path, "rb") as f:
            meta = pickle.load(f)

        scores, indices = index.search(query_vec, min(top_k, index.ntotal))

        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:
                continue
            chunk = meta["chunks"][idx].copy()
            chunk["score"] = float(score)
            chunk["doc_name"] = meta["doc_metadata"]["doc_name"]
            chunk["doc_id"] = did
            all_results.append(chunk)

    # Sort all results across docs by score
    all_results.sort(key=lambda x: x["score"], reverse=True)
    return all_results[:top_k]


# ─── Generation ───────────────────────────────────────────────────────────────

RAG_SYSTEM_PROMPT = """You are a precise document assistant. Answer questions using ONLY the provided context chunks.

Rules:
- Cite sources by [Doc: {doc_name}, Chunk #{chunk_index}] inline
- If the context doesn't contain enough information, say so clearly
- Be concise but complete
- Never hallucinate facts not in the context"""

def build_context(chunks: list[dict]) -> str:
    ctx = ""
    for c in chunks:
        ctx += f"\n[Doc: {c['doc_name']}, Chunk #{c['chunk_index']}]\n{c['text']}\n"
    return ctx


def generate_answer(question: str, chunks: list[dict]) -> str:
    """Generate answer using retrieved context."""
    context = build_context(chunks)

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": RAG_SYSTEM_PROMPT},
            {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"}
        ],
        temperature=0.1,
        max_tokens=1000
    )

    return response.choices[0].message.content


def generate_answer_stream(question: str, chunks: list[dict]):
    """Stream answer generation."""
    context = build_context(chunks)

    stream = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": RAG_SYSTEM_PROMPT},
            {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"}
        ],
        temperature=0.1,
        max_tokens=1000,
        stream=True
    )

    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta


# ─── API Endpoints ────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {"service": "Smart Document RAG API", "status": "running", "version": "1.0.0"}


@app.get("/documents")
def list_documents():
    """List all indexed documents."""
    registry = get_available_docs()
    return {"documents": list(registry.values()), "count": len(registry)}


@app.post("/query", response_model=QueryResponse)
def query(req: QueryRequest):
    """Query the document store."""
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    # Retrieve
    chunks = retrieve_chunks(req.question, req.doc_id, req.top_k)
    if not chunks:
        raise HTTPException(status_code=404, detail="No relevant chunks found")

    if req.stream:
        # Return streaming response
        def stream_gen():
            yield from generate_answer_stream(req.question, chunks)

        return StreamingResponse(stream_gen(), media_type="text/plain")

    # Non-streaming
    answer = generate_answer(req.question, chunks)
    avg_score = sum(c["score"] for c in chunks) / len(chunks)
    confidence = "high" if avg_score > 0.8 else "medium" if avg_score > 0.6 else "low"

    sources = [
        {"doc_name": c["doc_name"], "chunk_index": c["chunk_index"],
         "score": round(c["score"], 4), "preview": c["text"][:150] + "..."}
        for c in chunks
    ]
    doc_ids = list(set(c["doc_id"] for c in chunks))

    return QueryResponse(answer=answer, sources=sources, doc_ids_searched=doc_ids, confidence=confidence)


@app.delete("/documents/{doc_id}")
def delete_document(doc_id: str):
    """Remove a document from the index."""
    index_path = INDEX_DIR / f"{doc_id}.index"
    meta_path = INDEX_DIR / f"{doc_id}.meta"

    if not index_path.exists():
        raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")

    index_path.unlink()
    meta_path.unlink(missing_ok=True)

    registry = get_available_docs()
    registry.pop(doc_id, None)
    with open(INDEX_DIR / "registry.json", "w") as f:
        json.dump(registry, f, indent=2)

    return {"deleted": doc_id, "status": "success"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
