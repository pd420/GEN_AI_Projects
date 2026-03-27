# 📚 Smart Document RAG Pipeline

> Production-grade RAG system: ingest any document → FAISS vector store → FastAPI query endpoint → N8N orchestration with Slack alerting.

## Architecture

```
Document Upload (PDF/DOCX/TXT)
          │
          ▼
  [Text Extraction]        ← pypdf / python-docx / plaintext
          │
          ▼
  [Semantic Chunker]       ← Sentence-boundary aware, 500 chars + 80 overlap
          │
          ▼
  [OpenAI Embeddings]      ← text-embedding-3-small (1536-dim)
          │
          ▼
  [FAISS Vector Index]     ← IndexFlatIP + L2 normalization (cosine)
          │
    ┌─────┴──────────────────────┐
    ▼                            ▼
N8N Ingest Webhook         N8N Query Webhook
(Slack notification)       (routes to FastAPI, 
                            low-confidence alerts)
          │
          ▼
  [FastAPI Query API]
  POST /query → retrieve → GPT-4o-mini → answer + sources
```

## Features

- 📄 **Multi-format ingestion** — PDF, DOCX, TXT/MD
- ✂️ **Smart chunking** — Sentence-boundary aware with configurable overlap
- 🔍 **FAISS vector search** — Cosine similarity with L2 normalization
- 🌐 **FastAPI REST API** — `/query`, `/documents`, streaming support
- 📢 **N8N orchestration** — Ingest notifications + query routing + confidence alerts
- 🔗 **Source attribution** — Every answer cites doc name + chunk index + score
- 📊 **Confidence scoring** — Automatic low-confidence Slack alerts

## Quick Start

```bash
cd 03-smart-document-rag-pipeline
pip install -r requirements.txt
cp .env.example .env
# Add OPENAI_API_KEY to .env

# Step 1: Ingest a document
python src/ingest.py path/to/document.pdf --name "Q3 Report" --tags finance quarterly

# Step 2: Start the API
uvicorn api.query_api:app --host 0.0.0.0 --port 8000 --reload

# Step 3: Query
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What were the key findings?", "top_k": 5}'
```

## API Reference

### `POST /query`
```json
{
  "question": "What is the refund policy?",
  "doc_id": "abc123",       // optional: search specific doc
  "top_k": 5,
  "stream": false
}
```
Response:
```json
{
  "answer": "According to [Doc: Policy, Chunk #4], refunds are...",
  "sources": [{"doc_name": "Policy", "chunk_index": 4, "score": 0.91}],
  "confidence": "high"
}
```

### `GET /documents`
Lists all indexed documents.

### `DELETE /documents/{doc_id}`
Removes a document from the index.

## N8N Setup

1. Import `n8n/workflow.json`
2. Set `RAG_API_URL` env var (e.g. `http://localhost:8000`)
3. Configure Slack OAuth
4. Activate both webhooks

## Tech Stack

- Python 3.10+, FastAPI, Uvicorn
- OpenAI GPT-4o-mini + text-embedding-3-small
- FAISS (Facebook AI Similarity Search)
- N8N workflow automation
- pypdf, python-docx
