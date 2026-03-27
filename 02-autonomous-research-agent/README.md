# 🔬 Autonomous Research Agent

> Multi-step agentic pipeline: topic decomposition → web search → synthesis → structured report → automated delivery via N8N.

## Architecture

```
Research Topic (CLI / API)
          │
          ▼
  [Query Decomposer]       ← GPT-4o-mini breaks topic into 3-4 sub-queries
          │
          ▼
  [Tavily Web Search]      ← Parallel searches, deduplication, relevance ranking
          │
          ▼
  [GPT-4o Synthesizer]     ← Full structured report with citations
          │
          ▼
  [Local Save]             ← .md + .json output
          │
          ▼
  [N8N Delivery Workflow]
  ┌───────┴────────┐
  ▼                ▼
Email           Slack
Report          Summary
          │
          ▼
     Notion Archive
```

## Features

- 🤖 **Agentic Query Decomposition** — LLM breaks complex topics into targeted searches
- 🌐 **Multi-Source Web Search** — Tavily API with advanced depth
- 📊 **Structured Reports** — Executive summary, key findings, thematic analysis, trends
- 🔗 **Source Citations** — All claims backed by numbered references
- 📧 **Automated Delivery** — N8N routes to email or Slack based on config
- 🗃️ **Notion Archiving** — Every report catalogued automatically

## Quick Start

```bash
cd 02-autonomous-research-agent
pip install -r requirements.txt
cp .env.example .env
# Add your API keys to .env

# Run a research job
python src/research_agent.py "Impact of LLM agents on enterprise automation 2024"

# Deep research (more sub-queries)
python src/research_agent.py "Agentic AI in healthcare diagnostics" --deep
```

## Output Example

```
outputs/
  impact_of_llm_agents_20240915_143022.md     ← Full markdown report
  impact_of_llm_agents_20240915_143022.json   ← Metadata + source list
```

## Report Structure

```markdown
## Executive Summary
## Key Findings  
## Detailed Analysis
  ### Theme 1
  ### Theme 2
  ### Theme 3
## Trends & Implications
## Gaps & Uncertainties
## Sources
```

## N8N Setup

1. Import `n8n/workflow.json`
2. Configure: Gmail/SMTP, Slack OAuth, Notion API
3. Set env vars: `REPORT_RECIPIENT_EMAIL`, `NOTION_RESEARCH_DB_ID`
4. Copy webhook URL → `.env` as `N8N_RESEARCH_WEBHOOK_URL`

## Tech Stack

- Python 3.10+
- OpenAI GPT-4o + GPT-4o-mini
- Tavily Search API
- N8N (delivery workflow)
- Notion API
- Slack API
