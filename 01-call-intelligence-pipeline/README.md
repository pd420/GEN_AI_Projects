# 📞 Call Intelligence Pipeline

> AI-powered call transcript analysis with automated routing, Slack alerts, and Notion logging via N8N.

## Architecture

```
Audio/Transcript File
        │
        ▼
  [Whisper ASR]          ← optional, for audio files
        │
        ▼
  [GPT-4o-mini LLM]
  • Intent Classification
  • Sentiment Analysis
  • Churn Risk Scoring
  • Action Item Extraction
        │
        ▼
  [N8N Webhook]
  ┌─────┴──────┐
  ▼            ▼
Slack        Notion DB
Alert        Logging
```

## Features

- 🎙️ **Whisper ASR** — Optional audio-to-text transcription
- 🧠 **LLM Analysis** — Intent, sentiment, churn risk, escalation detection
- 🔀 **Smart Routing** — N8N workflow routes based on priority/intent
- 📢 **Slack Alerts** — Instant notifications for high-risk or escalation calls
- 🗃️ **Notion Logging** — Structured DB entry per call for reporting
- 📄 **JSON Output** — Machine-readable result saved locally

## Quick Start

```bash
# 1. Clone and setup
git clone <repo-url>
cd 01-call-intelligence-pipeline
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# Edit .env with your API keys

# 3. Run on a transcript
python src/call_processor.py data/sample/sample_transcript.txt

# 4. Run on audio file
python src/call_processor.py path/to/call.mp3 --audio
```

## N8N Setup

1. Open your N8N instance
2. Go to **Workflows → Import**
3. Upload `n8n/workflow.json`
4. Configure credentials: Slack OAuth, Notion API
5. Set `NOTION_DATABASE_ID` in your `.env`
6. Activate workflow — copy the webhook URL to `.env`

## Output Schema

```json
{
  "metadata": { "processed_at": "...", "source_file": "..." },
  "analysis": {
    "intent": "service_cancellation",
    "sentiment": "negative",
    "sentiment_score": -0.72,
    "churn_risk": "high",
    "escalation_needed": true,
    "summary": "Customer threatening churn after repeated outage...",
    "action_items": ["Schedule technician", "Apply credit"],
    "key_entities": {
      "resolution_offered": "$60 credit + technician visit",
      "outcome": "pending"
    }
  }
}
```

## Intent Categories

| Category | Description |
|---|---|
| `billing_dispute` | Billing errors, overcharges |
| `service_cancellation` | Customer wants to cancel |
| `technical_support` | Outages, connectivity issues |
| `retention_offer` | Discount/upgrade negotiation |
| `escalation` | Supervisor request |
| `product_inquiry` | Plan/upgrade questions |

## Tech Stack

- Python 3.10+
- OpenAI GPT-4o-mini
- OpenAI Whisper (ASR)
- N8N (workflow automation)
- Notion API
- Slack API
