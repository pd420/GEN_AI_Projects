#!/bin/bash
# ─────────────────────────────────────────────────────────────────
#  push_to_gitlab.sh
#  Usage: bash push_to_gitlab.sh <your-gitlab-repo-url>
#  Example:
#    bash push_to_gitlab.sh https://gitlab.com/youruser/genai-projects.git
# ─────────────────────────────────────────────────────────────────

set -e

REPO_URL=$1

if [ -z "$REPO_URL" ]; then
  echo "❌  Usage: bash push_to_gitlab.sh <gitlab-repo-url>"
  echo "   Example: bash push_to_gitlab.sh https://gitlab.com/youruser/genai-projects.git"
  exit 1
fi

echo ""
echo "🚀  Initializing git repo and pushing to GitLab..."
echo "    Target: $REPO_URL"
echo ""

# Init git
git init
git config user.email "prashantdhyani216@gmail.com"
git config user.name "Prashant Dhyani"

# Add all files
git add .
git status

# Initial commit
git commit -m "feat: initial commit — GenAI pipelines (call intelligence, research agent, document RAG)

Projects:
- 01-call-intelligence-pipeline: Whisper ASR + GPT-4o intent classification + N8N routing
- 02-autonomous-research-agent: Agentic web research with Tavily + GPT-4o synthesis  
- 03-smart-document-rag-pipeline: FAISS vector store + FastAPI query API + N8N orchestration

Each project includes: Python source, N8N workflow JSON, README, requirements.txt"

# Set remote and push
git remote add origin "$REPO_URL"
git branch -M main
git push -u origin main

echo ""
echo "✅  Done! Repo pushed to: $REPO_URL"
