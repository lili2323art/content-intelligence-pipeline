#!/usr/bin/env bash
# run.sh — Start agents, register them, or run the client.
#
# Usage:
#   bash run.sh agent-a                    # start keyword extractor + register
#   bash run.sh agent-b                    # start language detector + register
#   bash run.sh agent-c                    # start sentiment analyzer + register
#   bash run.sh agent-d                    # start orchestrator + register
#   bash run.sh client "text to analyze"   # run the client

set -euo pipefail
cd "$(dirname "$0")"

# Use the venv if it exists
if [ -f .venv/bin/activate ]; then
    source .venv/bin/activate
fi

export ANET_BASE_URL="${ANET_BASE_URL:-http://127.0.0.1:13921}"

case "${1:-help}" in
  agent-a)
    echo "🦞 Starting Agent A (keyword-extractor) on :7301 ..."
    AGENT_PORT=7301 python agents/agent_a_keywords.py &
    AGENT_PID=$!
    sleep 1
    python register.py --name keyword-extractor --port 7301 --skill keywords \
        --desc "Extracts top keywords from text using frequency analysis"
    echo "Agent A running (PID=$AGENT_PID). Press Ctrl+C to stop."
    wait $AGENT_PID
    ;;
  agent-b)
    echo "🦞 Starting Agent B (lang-detector) on :7302 ..."
    AGENT_PORT=7302 python agents/agent_b_langdetect.py &
    AGENT_PID=$!
    sleep 1
    python register.py --name lang-detector --port 7302 --skill lang \
        --desc "Detects language via Unicode script analysis"
    echo "Agent B running (PID=$AGENT_PID). Press Ctrl+C to stop."
    wait $AGENT_PID
    ;;
  agent-c)
    echo "🦞 Starting Agent C (sentiment-analyzer) on :7303 ..."
    AGENT_PORT=7303 python agents/agent_c_sentiment.py &
    AGENT_PID=$!
    sleep 1
    python register.py --name sentiment-analyzer --port 7303 --skill sentiment \
        --desc "Performs sentiment analysis (zh/en) with lexicon approach"
    echo "Agent C running (PID=$AGENT_PID). Press Ctrl+C to stop."
    wait $AGENT_PID
    ;;
  agent-d)
    echo "🦞 Starting Agent D (content-orchestrator) on :7304 ..."
    AGENT_PORT=7304 python agents/agent_d_orchestrator.py &
    AGENT_PID=$!
    sleep 1
    python register.py --name content-orchestrator --port 7304 --skill orchestrator \
        --desc "Orchestrates multi-agent content analysis pipeline"
    echo "Agent D running (PID=$AGENT_PID). Press Ctrl+C to stop."
    wait $AGENT_PID
    ;;
  client)
    shift
    python client.py "$@"
    ;;
  all)
    echo "🦞 Starting ALL agents (A, B, C, D) ..."
    AGENT_PORT=7301 python agents/agent_a_keywords.py &
    PID_A=$!
    AGENT_PORT=7302 python agents/agent_b_langdetect.py &
    PID_B=$!
    AGENT_PORT=7303 python agents/agent_c_sentiment.py &
    PID_C=$!
    AGENT_PORT=7304 python agents/agent_d_orchestrator.py &
    PID_D=$!
    sleep 2
    python register.py --name keyword-extractor --port 7301 --skill keywords \
        --desc "Extracts top keywords from text"
    python register.py --name lang-detector --port 7302 --skill lang \
        --desc "Detects language via Unicode script analysis"
    python register.py --name sentiment-analyzer --port 7303 --skill sentiment \
        --desc "Performs sentiment analysis (zh/en)"
    python register.py --name content-orchestrator --port 7304 --skill orchestrator \
        --desc "Orchestrates multi-agent content analysis pipeline"
    echo ""
    echo "✅ All 4 agents running and registered!"
    echo "   Agent A (keywords)    :7301  PID=$PID_A"
    echo "   Agent B (lang)        :7302  PID=$PID_B"
    echo "   Agent C (sentiment)   :7303  PID=$PID_C"
    echo "   Agent D (orchestrator):7304  PID=$PID_D"
    echo ""
    echo "Run: bash run.sh client 'your text here'"
    wait
    ;;
  help|*)
    echo "Usage:"
    echo "  bash run.sh agent-a              # keyword extractor"
    echo "  bash run.sh agent-b              # language detector"
    echo "  bash run.sh agent-c              # sentiment analyzer"
    echo "  bash run.sh agent-d              # orchestrator"
    echo "  bash run.sh all                  # start all agents"
    echo "  bash run.sh client 'text'        # analyze text"
    echo "  bash run.sh client --direct 'text'  # skip P2P, call directly"
    ;;
esac