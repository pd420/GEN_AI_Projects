# 🤖 GenAI Pipelines — Personal Projects

> A collection of production-grade Generative AI pipelines combining LLMs, agentic workflows, RAG, and N8N automation.

## Projects

| # | Project | Tech | Description |
|---|---------|------|-------------|
| 01 | [Call Intelligence Pipeline](./01-call-intelligence-pipeline) | Whisper, GPT-4o, N8N, Slack, Notion | End-to-end call transcript analysis with intent classification, churn risk, and automated routing |
| 02 | [Autonomous Research Agent](./02-autonomous-research-agent) | GPT-4o, Tavily, N8N, Email | Agentic multi-step research: topic decomposition → web search → synthesis → report delivery |
| 03 | [Smart Document RAG Pipeline](./03-smart-document-rag-pipeline) | FAISS, OpenAI Embeddings, FastAPI, N8N | Document ingestion, vector indexing, and RAG query API with confidence-based alerting |

## Architecture Philosophy

Each project follows a consistent pattern:
- **Python core** — clean, documented, CLI-runnable
- **N8N workflow** — importable JSON, handles all downstream automation
- **Webhook integration** — Python pushes events, N8N orchestrates delivery
- **`.env` config** — all secrets externalized, never hardcoded

## Common Setup

```bash
# Each project has its own requirements.txt
cd <project-folder>
pip install -r requirements.txt
cp .env.example .env
# Fill in your API keys
```

## N8N Import Guide

1. Open N8N → Workflows → **Import from File**
2. Upload `n8n/workflow.json` from any project
3. Configure credentials (Slack, Notion, Gmail as needed)
4. Copy webhook URLs to corresponding `.env` files
5. Activate workflow

## Tech Stack Overview

| Layer | Tools |
|---|---|
| LLMs | GPT-4o, GPT-4o-mini, Whisper |
| Vector Search | FAISS, OpenAI Embeddings |
| Web Search | Tavily API |
| Workflow Automation | N8N |
| API Framework | FastAPI |
| Notifications | Slack, Email, Notion |
| Config | python-dotenv |

---
_Built by Prashant Dhyani — Senior Data Scientist / AI Engineer_
