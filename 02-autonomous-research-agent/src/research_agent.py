"""
Autonomous Research Agent
--------------------------
Agentic pipeline that:
1. Takes a research topic/question
2. Searches the web (SerpAPI / Tavily)
3. Scrapes & extracts content from top sources
4. Deduplicates and ranks sources
5. Synthesizes a structured research report (LLM)
6. Saves markdown + JSON report
7. Triggers N8N webhook for delivery (email/Slack/Notion)
"""

import os
import json
import httpx
import time
from pathlib import Path
from datetime import datetime
from typing import Optional
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")
N8N_WEBHOOK_URL = os.getenv("N8N_RESEARCH_WEBHOOK_URL")


# ─── Web Search via Tavily ────────────────────────────────────────────────────

def search_web(query: str, max_results: int = 8) -> list[dict]:
    """Search the web using Tavily Search API."""
    print(f"[+] Searching: '{query}'")
    url = "https://api.tavily.com/search"
    payload = {
        "api_key": TAVILY_API_KEY,
        "query": query,
        "search_depth": "advanced",
        "include_answer": True,
        "include_raw_content": True,
        "max_results": max_results
    }
    resp = httpx.post(url, json=payload, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    results = []
    for r in data.get("results", []):
        results.append({
            "title": r.get("title", ""),
            "url": r.get("url", ""),
            "snippet": r.get("content", "")[:1500],
            "score": r.get("score", 0)
        })

    print(f"[✓] Found {len(results)} sources")
    return results


# ─── Multi-Query Decomposition ────────────────────────────────────────────────

def decompose_query(topic: str) -> list[str]:
    """Use LLM to decompose research topic into 3-4 targeted sub-queries."""
    print("[+] Decomposing research topic into sub-queries...")
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "You decompose research topics into 3-4 precise search queries. Return JSON array of strings only."
            },
            {
                "role": "user",
                "content": f"Topic: {topic}\n\nReturn 3-4 focused search queries to comprehensively cover this topic. JSON array only."
            }
        ],
        temperature=0.3,
        response_format={"type": "json_object"}
    )
    content = json.loads(response.choices[0].message.content)
    queries = content.get("queries", [topic])
    print(f"[✓] Sub-queries: {queries}")
    return queries


# ─── Report Synthesis ────────────────────────────────────────────────────────

SYNTHESIS_PROMPT = """
You are a senior research analyst. Synthesize the provided web search results into a comprehensive, structured research report.

Topic: {topic}

Sources:
{sources}

Write a research report with this EXACT structure:

## Executive Summary
(3-4 sentences covering key findings)

## Key Findings
(5-7 bullet points of the most important discoveries)

## Detailed Analysis

### [Theme 1 Title]
(Detailed paragraph with citations [1], [2], etc.)

### [Theme 2 Title]
(Detailed paragraph)

### [Theme 3 Title]
(Detailed paragraph)

## Trends & Implications
(What does this mean for the next 12-24 months?)

## Gaps & Uncertainties
(What is still unclear or contested?)

## Sources
(Numbered list of all sources used)

Be factual, analytical, and cite sources by number. Minimum 600 words.
"""

def synthesize_report(topic: str, all_sources: list[dict]) -> str:
    """Use LLM to synthesize all sources into a structured report."""
    print("[+] Synthesizing research report...")

    # Format sources for the prompt
    sources_text = ""
    for i, s in enumerate(all_sources[:12], 1):
        sources_text += f"[{i}] {s['title']}\nURL: {s['url']}\nContent: {s['snippet']}\n\n"

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": "You are a precise research analyst. Write detailed, factual reports."},
            {"role": "user", "content": SYNTHESIS_PROMPT.format(topic=topic, sources=sources_text)}
        ],
        temperature=0.2,
        max_tokens=2500
    )

    return response.choices[0].message.content


# ─── Output & Delivery ────────────────────────────────────────────────────────

def save_report(topic: str, report_md: str, sources: list[dict]) -> dict:
    """Save report as markdown and return metadata."""
    Path("outputs").mkdir(exist_ok=True)
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    slug = topic.lower().replace(" ", "_")[:40]

    md_path = f"outputs/{slug}_{ts}.md"
    json_path = f"outputs/{slug}_{ts}.json"

    with open(md_path, "w") as f:
        f.write(f"# Research Report: {topic}\n")
        f.write(f"_Generated: {datetime.utcnow().isoformat()}Z_\n\n")
        f.write(report_md)

    metadata = {
        "topic": topic,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "source_count": len(sources),
        "sources": [{"title": s["title"], "url": s["url"]} for s in sources],
        "report_path": md_path,
        "word_count": len(report_md.split())
    }

    with open(json_path, "w") as f:
        json.dump(metadata, f, indent=2)

    print(f"[✓] Report saved: {md_path} ({metadata['word_count']} words)")
    return metadata


def push_to_n8n(topic: str, report_md: str, metadata: dict):
    """Trigger N8N workflow for downstream delivery."""
    if not N8N_WEBHOOK_URL:
        print("[!] N8N_RESEARCH_WEBHOOK_URL not set — skipping")
        return

    payload = {
        "topic": topic,
        "report_markdown": report_md,
        "metadata": metadata,
        "delivery_channel": os.getenv("DELIVERY_CHANNEL", "email")
    }

    try:
        resp = httpx.post(N8N_WEBHOOK_URL, json=payload, timeout=15)
        resp.raise_for_status()
        print(f"[✓] N8N triggered: {resp.status_code}")
    except Exception as e:
        print(f"[✗] N8N push failed: {e}")


# ─── Main Agent ──────────────────────────────────────────────────────────────

def run_research_agent(topic: str, deep: bool = False):
    """Main agent entrypoint."""
    print(f"\n{'='*55}")
    print(f"  AUTONOMOUS RESEARCH AGENT")
    print(f"  Topic: {topic}")
    print(f"{'='*55}\n")

    # Step 1: Decompose query
    sub_queries = decompose_query(topic)

    # Step 2: Search all sub-queries
    all_sources = []
    seen_urls = set()
    for q in sub_queries:
        results = search_web(q, max_results=5)
        for r in results:
            if r["url"] not in seen_urls:
                all_sources.append(r)
                seen_urls.add(r["url"])
        time.sleep(0.5)  # rate limit courtesy

    # Sort by relevance score
    all_sources.sort(key=lambda x: x.get("score", 0), reverse=True)
    print(f"[✓] Total unique sources: {len(all_sources)}")

    # Step 3: Synthesize
    report_md = synthesize_report(topic, all_sources)

    # Step 4: Save
    metadata = save_report(topic, report_md, all_sources)

    # Step 5: Deliver via N8N
    push_to_n8n(topic, report_md, metadata)

    print(f"\n[✓] Research complete. {metadata['word_count']} word report generated.\n")
    return report_md, metadata


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Autonomous Research Agent")
    parser.add_argument("topic", help="Research topic or question")
    parser.add_argument("--deep", action="store_true", help="Use deeper search (more queries)")
    args = parser.parse_args()

    run_research_agent(args.topic, deep=args.deep)
