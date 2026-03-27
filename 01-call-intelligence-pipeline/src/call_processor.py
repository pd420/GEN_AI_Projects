"""
Call Intelligence Processor
----------------------------
Processes audio/transcript files through an AI pipeline:
1. Transcription (Whisper ASR)
2. Intent Classification (LLM)
3. Sentiment Analysis
4. Summary Generation
5. Action Item Extraction
6. Output to structured JSON → triggers N8N webhook
"""

import os
import json
import httpx
import whisper
import argparse
from pathlib import Path
from datetime import datetime
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL")

INTENT_CATEGORIES = [
    "billing_dispute", "service_cancellation", "technical_support",
    "product_inquiry", "retention_offer", "escalation", "general_inquiry"
]

CLASSIFICATION_PROMPT = """
You are a telecom call center AI analyst. Analyze the following call transcript and return a JSON object with:

{
  "intent": "<primary intent from categories>",
  "sub_intent": "<specific sub-category>",
  "sentiment": "<positive|neutral|negative>",
  "sentiment_score": <float -1.0 to 1.0>,
  "churn_risk": "<low|medium|high>",
  "escalation_needed": <true|false>,
  "summary": "<2-3 sentence summary>",
  "action_items": ["<item1>", "<item2>"],
  "key_entities": {
    "customer_issue": "<main issue>",
    "resolution_offered": "<what was offered>",
    "outcome": "<resolved|unresolved|escalated|pending>"
  },
  "confidence": <float 0.0 to 1.0>
}

Intent categories: {categories}

Transcript:
{transcript}

Return ONLY valid JSON. No markdown, no explanation.
"""


def transcribe_audio(audio_path: str) -> str:
    """Transcribe audio file using OpenAI Whisper."""
    print(f"[+] Transcribing: {audio_path}")
    model = whisper.load_model("base")
    result = model.transcribe(audio_path)
    return result["text"]


def load_transcript(transcript_path: str) -> str:
    """Load transcript directly from text file."""
    with open(transcript_path, "r", encoding="utf-8") as f:
        return f.read()


def classify_and_analyze(transcript: str) -> dict:
    """Send transcript to LLM for full analysis."""
    print("[+] Running LLM classification & analysis...")

    prompt = CLASSIFICATION_PROMPT.format(
        categories=", ".join(INTENT_CATEGORIES),
        transcript=transcript[:4000]  # token safety
    )

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a precise JSON-returning AI analyst. Return only valid JSON."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.1,
        response_format={"type": "json_object"}
    )

    return json.loads(response.choices[0].message.content)


def build_output_payload(transcript: str, analysis: dict, source_file: str) -> dict:
    """Build final structured output payload."""
    return {
        "metadata": {
            "source_file": source_file,
            "processed_at": datetime.utcnow().isoformat() + "Z",
            "pipeline_version": "1.0.0",
            "model_used": "gpt-4o-mini"
        },
        "transcript_preview": transcript[:500] + "..." if len(transcript) > 500 else transcript,
        "analysis": analysis
    }


def push_to_n8n(payload: dict) -> bool:
    """POST result to N8N webhook for downstream processing."""
    if not N8N_WEBHOOK_URL:
        print("[!] N8N_WEBHOOK_URL not set — skipping webhook push")
        return False

    print(f"[+] Pushing to N8N webhook...")
    try:
        resp = httpx.post(N8N_WEBHOOK_URL, json=payload, timeout=10)
        resp.raise_for_status()
        print(f"[✓] N8N response: {resp.status_code}")
        return True
    except Exception as e:
        print(f"[✗] N8N push failed: {e}")
        return False


def save_output(payload: dict, output_dir: str = "outputs"):
    """Save analysis result to JSON file."""
    Path(output_dir).mkdir(exist_ok=True)
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    out_path = f"{output_dir}/analysis_{ts}.json"
    with open(out_path, "w") as f:
        json.dump(payload, f, indent=2)
    print(f"[✓] Output saved: {out_path}")
    return out_path


def process_call(input_path: str, is_audio: bool = False):
    """Main pipeline entrypoint."""
    print(f"\n{'='*50}")
    print(f"  CALL INTELLIGENCE PIPELINE")
    print(f"{'='*50}\n")

    # Step 1: Get transcript
    if is_audio:
        transcript = transcribe_audio(input_path)
    else:
        transcript = load_transcript(input_path)

    print(f"[✓] Transcript loaded ({len(transcript)} chars)")

    # Step 2: LLM Analysis
    analysis = classify_and_analyze(transcript)
    print(f"[✓] Analysis complete — Intent: {analysis.get('intent')} | Churn Risk: {analysis.get('churn_risk')}")

    # Step 3: Build payload
    payload = build_output_payload(transcript, analysis, input_path)

    # Step 4: Push to N8N
    push_to_n8n(payload)

    # Step 5: Save locally
    out_path = save_output(payload)

    print(f"\n[✓] Pipeline complete.\n")
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Call Intelligence Pipeline")
    parser.add_argument("input", help="Path to transcript (.txt) or audio file (.mp3/.wav)")
    parser.add_argument("--audio", action="store_true", help="Input is audio file (triggers Whisper)")
    args = parser.parse_args()

    process_call(args.input, is_audio=args.audio)
