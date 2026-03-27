"""
Smart Document RAG Pipeline — Ingestion Module
------------------------------------------------
Processes uploaded documents:
1. Extracts text (PDF, DOCX, TXT)
2. Chunks intelligently (semantic-aware)
3. Generates embeddings (OpenAI)
4. Stores in FAISS vector index
5. Notifies N8N webhook on completion
"""

import os
import json
import pickle
import hashlib
import httpx
from pathlib import Path
from datetime import datetime
from typing import Optional

import faiss
import numpy as np
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
N8N_WEBHOOK_URL = os.getenv("N8N_RAG_INGEST_WEBHOOK")
INDEX_DIR = Path("vector_store")
INDEX_DIR.mkdir(exist_ok=True)


# ─── Text Extraction ──────────────────────────────────────────────────────────

def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from PDF using pypdf."""
    try:
        import pypdf
        reader = pypdf.PdfReader(file_path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text.strip()
    except ImportError:
        raise ImportError("pypdf not installed. Run: pip install pypdf")


def extract_text_from_docx(file_path: str) -> str:
    """Extract text from DOCX."""
    try:
        from docx import Document
        doc = Document(file_path)
        return "\n".join([para.text for para in doc.paragraphs if para.text.strip()])
    except ImportError:
        raise ImportError("python-docx not installed. Run: pip install python-docx")


def extract_text(file_path: str) -> str:
    """Auto-detect file type and extract text."""
    path = Path(file_path)
    ext = path.suffix.lower()

    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext in [".docx", ".doc"]:
        return extract_text_from_docx(file_path)
    elif ext in [".txt", ".md"]:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    else:
        raise ValueError(f"Unsupported file type: {ext}")


# ─── Chunking ─────────────────────────────────────────────────────────────────

def chunk_text(text: str, chunk_size: int = 500, overlap: int = 80) -> list[dict]:
    """
    Chunk text with overlap. Attempts to break at sentence boundaries.
    Returns list of dicts with text + metadata.
    """
    # Split into sentences first
    import re
    sentences = re.split(r'(?<=[.!?])\s+', text)

    chunks = []
    current_chunk = ""
    current_start = 0

    for sentence in sentences:
        if len(current_chunk) + len(sentence) <= chunk_size:
            current_chunk += " " + sentence if current_chunk else sentence
        else:
            if current_chunk:
                chunks.append({
                    "text": current_chunk.strip(),
                    "char_start": current_start,
                    "char_end": current_start + len(current_chunk),
                    "chunk_index": len(chunks)
                })
                # Overlap: keep last `overlap` chars
                current_chunk = current_chunk[-overlap:] + " " + sentence
                current_start += len(current_chunk) - overlap
            else:
                current_chunk = sentence

    if current_chunk.strip():
        chunks.append({
            "text": current_chunk.strip(),
            "char_start": current_start,
            "char_end": current_start + len(current_chunk),
            "chunk_index": len(chunks)
        })

    return chunks


# ─── Embeddings ───────────────────────────────────────────────────────────────

def embed_chunks(chunks: list[dict], batch_size: int = 100) -> list[dict]:
    """Generate embeddings for all chunks via OpenAI."""
    print(f"[+] Generating embeddings for {len(chunks)} chunks...")

    texts = [c["text"] for c in chunks]
    all_embeddings = []

    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        response = client.embeddings.create(
            model="text-embedding-3-small",
            input=batch
        )
        batch_embeddings = [e.embedding for e in response.data]
        all_embeddings.extend(batch_embeddings)

    for i, chunk in enumerate(chunks):
        chunk["embedding"] = all_embeddings[i]

    print(f"[✓] Embeddings generated (dim={len(all_embeddings[0])})")
    return chunks


# ─── FAISS Index ──────────────────────────────────────────────────────────────

def get_doc_id(file_path: str) -> str:
    """Generate deterministic document ID from file path + mtime."""
    stat = Path(file_path).stat()
    raw = f"{file_path}:{stat.st_mtime}"
    return hashlib.md5(raw.encode()).hexdigest()[:12]


def save_to_faiss(doc_id: str, chunks: list[dict], doc_metadata: dict):
    """Build FAISS index and save to disk."""
    print(f"[+] Building FAISS index for doc_id={doc_id}...")

    embeddings = np.array([c["embedding"] for c in chunks], dtype=np.float32)
    dim = embeddings.shape[1]

    index = faiss.IndexFlatIP(dim)  # Inner product (cosine after normalization)
    faiss.normalize_L2(embeddings)
    index.add(embeddings)

    # Save index
    index_path = INDEX_DIR / f"{doc_id}.index"
    faiss.write_index(index, str(index_path))

    # Save chunk metadata (without embeddings to save space)
    chunks_meta = [{k: v for k, v in c.items() if k != "embedding"} for c in chunks]
    meta_path = INDEX_DIR / f"{doc_id}.meta"
    with open(meta_path, "wb") as f:
        pickle.dump({"chunks": chunks_meta, "doc_metadata": doc_metadata}, f)

    print(f"[✓] FAISS index saved: {index_path} ({index.ntotal} vectors)")
    return str(index_path)


def update_registry(doc_id: str, doc_metadata: dict):
    """Update central document registry."""
    registry_path = INDEX_DIR / "registry.json"

    registry = {}
    if registry_path.exists():
        with open(registry_path) as f:
            registry = json.load(f)

    registry[doc_id] = {**doc_metadata, "indexed_at": datetime.utcnow().isoformat() + "Z"}

    with open(registry_path, "w") as f:
        json.dump(registry, f, indent=2)


# ─── Main Ingestor ────────────────────────────────────────────────────────────

def ingest_document(file_path: str, doc_name: Optional[str] = None, tags: list[str] = None):
    """Full ingestion pipeline for a single document."""
    print(f"\n{'='*50}")
    print(f"  RAG INGESTION PIPELINE")
    print(f"  File: {file_path}")
    print(f"{'='*50}\n")

    doc_id = get_doc_id(file_path)
    doc_name = doc_name or Path(file_path).stem

    # Step 1: Extract
    print("[+] Extracting text...")
    text = extract_text(file_path)
    print(f"[✓] Extracted {len(text)} characters")

    # Step 2: Chunk
    chunks = chunk_text(text)
    print(f"[✓] Created {len(chunks)} chunks")

    # Step 3: Embed
    chunks = embed_chunks(chunks)

    # Step 4: Index
    doc_metadata = {
        "doc_id": doc_id,
        "doc_name": doc_name,
        "file_path": file_path,
        "file_type": Path(file_path).suffix,
        "chunk_count": len(chunks),
        "char_count": len(text),
        "tags": tags or []
    }
    index_path = save_to_faiss(doc_id, chunks, doc_metadata)
    update_registry(doc_id, doc_metadata)

    # Step 5: Notify N8N
    if N8N_WEBHOOK_URL:
        payload = {**doc_metadata, "index_path": index_path, "status": "ready"}
        try:
            httpx.post(N8N_WEBHOOK_URL, json=payload, timeout=10)
            print("[✓] N8N notified")
        except Exception as e:
            print(f"[!] N8N notification failed: {e}")

    print(f"\n[✓] Document '{doc_name}' ingested successfully.\n")
    return doc_metadata


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="RAG Document Ingestor")
    parser.add_argument("file", help="Path to document (PDF/DOCX/TXT)")
    parser.add_argument("--name", help="Document display name")
    parser.add_argument("--tags", nargs="+", help="Tags for this document")
    args = parser.parse_args()

    ingest_document(args.file, doc_name=args.name, tags=args.tags)
