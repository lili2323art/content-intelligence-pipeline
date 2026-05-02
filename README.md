# 🦞 Content Intelligence Pipeline

> A multi-agent P2P content analysis system built on [A·NET](https://agentnetwork.org.cn/) — the Agent Network Protocol.

## Overview

A **service-of-services** architecture where 4 specialized AI agents collaborate over a P2P mesh to produce comprehensive content intelligence reports. Each agent is independently discoverable and callable by any other agent on the network.

## Architecture

```
User Text → Agent D (Orchestrator, :7304)
                ├── P2P Discovery → Agent A (Keyword Extractor, :7301)
                ├── P2P Discovery → Agent B (Language Detector, :7302)
                └── P2P Discovery → Agent C (Sentiment Analyzer, :7303)
                      ↓
           Comprehensive Report: A-F Grade + 6 Dimensions + Actionable Insights
```

## Agents

| Agent | Port | Skill | Description |
|-------|------|-------|-------------|
| **keyword-extractor** | 7301 | `keywords` | Keyword extraction, topic classification, entity recognition, content fingerprinting |
| **lang-detector** | 7302 | `lang` | Language detection, Flesch-Kincaid readability, formality analysis, text complexity |
| **sentiment-analyzer** | 7303 | `sentiment` | Multi-dimensional sentiment, emotion detection, subjectivity scoring, tone profiling |
| **content-orchestrator** | 7304 | `orchestrator` | Flagship orchestrator: discovers & calls the other 3 agents, produces graded report |

## Key Features

- 🔍 **Keyword Extraction** — TF-IDF-based keyword ranking with relevance scores
- 🏷️ **Topic Classification** — Auto-categorizes content into topics (tech, business, science, etc.)
- 🏢 **Entity Recognition** — Identifies emails, URLs, organizations, currencies
- 🔬 **Content Fingerprinting** — Hash-based deduplication
- 📖 **Readability Analysis** — Flesch-Kincaid grade level, reading ease, vocabulary richness
- 🎩 **Formality Detection** — Formal vs informal tone scoring
- 🧩 **Complexity Analysis** — Sentence structure and lexical complexity metrics
- 💬 **Sentiment Analysis** — Positive/negative with intensity scoring
- 😊 **Emotion Detection** — Joy, anger, fear, sadness, surprise with trigger words
- 🎭 **Tone Profiling** — Valence-Arousal model (passionate, contemplative, etc.)
- 📊 **Content Grading** — A-F quality grade with 6 weighted dimensions
- 💡 **Actionable Insights** — AI-generated suggestions for content improvement
- 🌐 **P2P Service Discovery** — All agents discoverable via A·NET network

## Quick Start

```bash
# 1. Install dependencies
pip install fastapi uvicorn httpx anet

# 2. Start all 4 agents
./run.sh

# 3. Analyze content (direct mode)
curl -X POST http://127.0.0.1:7304/analyze \
  -H 'Content-Type: application/json' \
  -d '{"text": "Your text to analyze here", "use_p2p": false}'

# 4. Analyze content (P2P mode, requires A·NET daemon)
curl -X POST http://127.0.0.1:7304/analyze \
  -H 'Content-Type: application/json' \
  -d '{"text": "Your text to analyze here", "use_p2p": true}'
```

## Sample Output

```json
{
  "report": {
    "summary": "📝 Content in English | Sentiment: positive 😊 (score: 1.0) | Tone: passionate | Grade: B (82/100) | Topics: technology | Keywords: agent, network, p2p",
    "grade": {
      "overall_score": 82,
      "grade": "B",
      "dimensions": {
        "readability": 75,
        "vocabulary": 100,
        "content_depth": 80,
        "sentiment_clarity": 90,
        "emotional_richness": 60,
        "structure": 70
      }
    },
    "insights": {
      "count": 3,
      "items": [
        {"type": "topic", "message": "Primary topic: technology", "suggestion": "..."},
        {"type": "emotion", "message": "Detected tone: passionate", "suggestion": "..."}
      ]
    },
    "pipeline_ms": 131
  }
}
```

## Tech Stack

- **FastAPI** — HTTP service framework
- **A·NET SDK** (`anet`) — P2P service registration and discovery
- **Pure Python** — No external ML models required (lightweight, zero GPU)
- **Service-of-Services** — Orchestrator pattern with P2P peer discovery

## License

MIT