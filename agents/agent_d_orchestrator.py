"""Agent D — Content Intelligence Orchestrator

The "service of services" — orchestrates the full content analysis pipeline
by discovering and calling Agent A (keywords), Agent B (lang), and Agent C
(sentiment) over the P2P mesh. Produces a comprehensive content intelligence
report with quality grading.

This is the flagship agent of the xuheng-crayfish content pipeline.
"""

import os
import time
import json
from typing import Any
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse

from anet.svc import SvcClient

app = FastAPI(title="content-orchestrator")

ANET_BASE_URL = os.getenv("ANET_BASE_URL", "http://127.0.0.1:3998")
ANET_TOKEN = os.getenv("ANET_TOKEN", "")


def _svc_call(skill: str, path: str, body: dict, *, timeout: float = 10.0) -> dict[str, Any]:
    """Discover a peer by skill, pick the first one, call it."""
    svc = SvcClient(base_url=ANET_BASE_URL)
    try:
        peers = svc.discover(skill=skill)
        if not peers:
            return {"error": f"no peer found for skill={skill}", "peers_found": 0}

        target = peers[0]
        peer_id = target["peer_id"]
        svc_name = target["services"][0]["name"]

        resp = svc.call(peer_id, svc_name, path, method="POST", body=body)
        return resp
    except Exception as e:
        return {"error": str(e), "skill": skill}
    finally:
        svc.close()


def _direct_call(port: int, path: str, body: dict) -> dict:
    """Direct HTTP call to a local agent (fallback when P2P not available)."""
    try:
        r = httpx.post(f"http://127.0.0.1:{port}{path}", json=body, timeout=10.0)
        return r.json()
    except Exception as e:
        return {"error": str(e)}


def _grade_content(kw_result: dict, lang_result: dict, sent_result: dict) -> dict:
    """Grade the content quality A-F based on all analysis dimensions."""
    scores = {}

    # 1. Readability score (0-100)
    readability = lang_result.get("readability", {})
    formality = lang_result.get("formality", {})
    complexity = lang_result.get("complexity", {})

    if "reading_ease" in readability:
        # English: Flesch reading ease -20 to 120, 60-70 is ideal for general
        # Map: 100+→100, 60-70→85 (ideal zone), 30→60, 0→40, <0→20
        re_score = readability["reading_ease"]
        if re_score >= 80:
            scores["readability"] = 90
        elif re_score >= 60:
            scores["readability"] = 85
        elif re_score >= 40:
            scores["readability"] = 70
        elif re_score >= 20:
            scores["readability"] = 55
        elif re_score >= 0:
            scores["readability"] = 40
        else:
            scores["readability"] = 25
    elif "reading_score" in readability:
        # Chinese: lower is better, normalize
        rs = readability["reading_score"]
        scores["readability"] = max(20, min(100, round((1 - rs / 3) * 100)))
    else:
        scores["readability"] = 60

    # 2. Vocabulary richness (0-100)
    vocab = readability.get("vocab_richness", readability.get("vocab_diversity", 0.5))
    scores["vocabulary"] = round(min(vocab * 100, 100))

    # 3. Content depth (0-100) — based on keyword count and topic diversity
    keywords = kw_result.get("keywords", [])
    topics = kw_result.get("topics", [])
    kw_score = min(len(keywords) / 8 * 100, 100)
    topic_score = min(len(topics) / 3 * 100, 100)
    scores["content_depth"] = round((kw_score + topic_score) / 2)

    # 4. Sentiment clarity (0-100) — how clearly expressed the sentiment is
    sent_score = abs(sent_result.get("score", 0))
    intensity = sent_result.get("intensity", 0)
    scores["sentiment_clarity"] = round(min((sent_score + intensity) * 50, 100))

    # 5. Emotional richness (0-100)
    emotions = sent_result.get("emotions", [])
    primary_emotion = emotions[0].get("emotion", "neutral") if emotions else "neutral"
    if primary_emotion != "neutral":
        scores["emotional_richness"] = round(min(len(emotions) * 30, 100))
    else:
        scores["emotional_richness"] = 20

    # 6. Structural complexity (0-100)
    complexity_score = complexity.get("score", 0.5)
    scores["structure"] = round(min(complexity_score * 100, 100))

    # Weighted average
    weights = {
        "readability": 0.25,
        "vocabulary": 0.15,
        "content_depth": 0.20,
        "sentiment_clarity": 0.15,
        "emotional_richness": 0.10,
        "structure": 0.15,
    }
    weighted = sum(scores[k] * weights[k] for k in weights)
    overall = round(weighted)

    # Letter grade
    if overall >= 90:
        grade = "A"
    elif overall >= 80:
        grade = "B"
    elif overall >= 70:
        grade = "C"
    elif overall >= 60:
        grade = "D"
    else:
        grade = "F"

    return {
        "overall_score": overall,
        "grade": grade,
        "dimensions": scores,
        "grade_description": {
            "A": "Excellent — well-structured, rich vocabulary, clear expression",
            "B": "Good — solid content with room for improvement",
            "C": "Average — readable but could be more engaging",
            "D": "Below average — significant areas for improvement",
            "F": "Poor — major structural or content issues",
        }.get(grade, ""),
    }


def _generate_insights(kw_result: dict, lang_result: dict, sent_result: dict, grade: dict) -> dict:
    """Generate actionable insights about the content."""
    insights = []

    # Topic insights
    topics = kw_result.get("topics", [])
    if topics and topics[0].get("topic") != "general":
        insights.append({
            "type": "topic",
            "message": f"Primary topic: {topics[0]['topic']} ({topics[0].get('confidence', 0)*100:.0f}% confidence)",
            "suggestion": "Consider aligning keywords with your target topic for better SEO.",
        })

    # Readability insights
    readability = lang_result.get("readability", {})
    level = readability.get("level", "unknown")
    if level in ("graduate", "academic"):
        insights.append({
            "type": "readability",
            "message": f"Reading level: {level} — may be too complex for general audiences",
            "suggestion": "Consider simplifying sentence structure for broader reach.",
        })
    elif level in ("elementary",):
        insights.append({
            "type": "readability",
            "message": f"Reading level: {level} — very accessible",
            "suggestion": "Good for general audiences. Consider adding more depth for expert readers.",
        })

    # Sentiment insights
    emotion = sent_result.get("tone_profile", {}).get("primary_emotion", "neutral")
    tone = sent_result.get("tone_profile", {}).get("tone", "neutral")
    if emotion == "neutral":
        insights.append({
            "type": "emotion",
            "message": "Content tone is neutral — neither positive nor negative",
            "suggestion": "Consider adding emotional hooks to increase engagement.",
        })
    else:
        insights.append({
            "type": "emotion",
            "message": f"Detected tone: {tone} (primary emotion: {emotion})",
            "suggestion": "Emotional content tends to drive higher engagement.",
        })

    # Formality insights
    formality = lang_result.get("formality", {})
    f_level = formality.get("level", "neutral")
    if f_level == "casual":
        insights.append({
            "type": "formality",
            "message": "Informal/casual tone detected",
            "suggestion": "Great for social media. Consider adjusting for professional contexts.",
        })
    elif f_level == "formal":
        insights.append({
            "type": "formality",
            "message": "Formal/academic tone detected",
            "suggestion": "Appropriate for reports. Consider loosening for blog/social content.",
        })

    # Entity insights
    entities = kw_result.get("entities", [])
    if entities:
        entity_types = set(e["type"] for e in entities)
        insights.append({
            "type": "entities",
            "message": f"Found {len(entities)} entities of types: {', '.join(entity_types)}",
            "suggestion": "Entities improve content discoverability and factual grounding.",
        })

    return {
        "count": len(insights),
        "items": insights,
    }


def _orchestrate(text: str, use_p2p: bool = True) -> dict:
    """Run the full content intelligence pipeline."""
    start = time.time()
    results: dict[str, Any] = {
        "pipeline": "xuheng-content-intelligence",
        "version": "2.0.0",
        "text_preview": text[:150],
        "agent": "xuheng-crayfish",
    }
    errors: list[str] = []

    # Step 1: Extract keywords, topics, entities
    if use_p2p:
        kw_result = _svc_call("keywords", "/extract", {"text": text, "top_n": 10})
    else:
        kw_result = _direct_call(7301, "/extract", {"text": text, "top_n": 10})
    if "error" in kw_result:
        errors.append(f"keywords: {kw_result['error']}")
    results["keywords"] = kw_result

    # Step 2: Detect language, readability, formality
    if use_p2p:
        lang_result = _svc_call("lang", "/detect", {"text": text})
    else:
        lang_result = _direct_call(7302, "/detect", {"text": text})
    if "error" in lang_result:
        errors.append(f"lang: {lang_result['error']}")
    results["language"] = lang_result

    # Step 3: Sentiment, emotions, subjectivity
    if use_p2p:
        sent_result = _svc_call("sentiment", "/analyze", {"text": text})
    else:
        sent_result = _direct_call(7303, "/analyze", {"text": text})
    if "error" in sent_result:
        errors.append(f"sentiment: {sent_result['error']}")
    results["sentiment"] = sent_result

    # Step 4: Grade and insights
    elapsed_ms = round((time.time() - start) * 1000)
    grade = _grade_content(kw_result, lang_result, sent_result)
    insights = _generate_insights(kw_result, lang_result, sent_result, grade)

    # Compile summary
    lang_name = lang_result.get("lang_name", "Unknown")
    keywords = [k.get("keyword", "") for k in kw_result.get("keywords", [])[:5]]
    sentiment = sent_result.get("sentiment", "unknown")
    sentiment_emoji = sent_result.get("emoji", "")
    score = sent_result.get("score", 0.0)
    tone = sent_result.get("tone_profile", {}).get("tone", "neutral")
    topics = [t.get("topic", "") for t in kw_result.get("topics", [])]

    summary = (
        f"📝 Content in {lang_name} | "
        f"Sentiment: {sentiment} {sentiment_emoji} (score: {score}) | "
        f"Tone: {tone} | "
        f"Grade: {grade['grade']} ({grade['overall_score']}/100) | "
        f"Topics: {', '.join(topics) if topics else 'N/A'} | "
        f"Keywords: {', '.join(keywords) if keywords else 'N/A'}"
    )

    results["report"] = {
        "summary": summary,
        "language": lang_name,
        "sentiment": sentiment,
        "sentiment_score": score,
        "tone": tone,
        "topics": topics,
        "top_keywords": keywords,
        "grade": grade,
        "insights": insights,
        "pipeline_ms": elapsed_ms,
        "p2p_calls": 3 if use_p2p else 0,
        "errors": errors if errors else None,
    }

    return results


@app.get("/health")
def health() -> dict:
    return {"ok": True, "service": "content-orchestrator", "version": "0.2.0"}


@app.get("/meta")
def meta() -> dict:
    return {
        "name": "content-orchestrator",
        "version": "0.2.0",
        "description": (
            "Flagship orchestrator: discovers and calls keyword-extractor, lang-detector, "
            "and sentiment-analyzer over the P2P mesh. Produces a comprehensive content "
            "intelligence report with quality grading (A-F) and actionable insights."
        ),
        "endpoints": [
            {
                "method": "POST",
                "path": "/analyze",
                "in": {"text": "string", "use_p2p": "bool (optional, default true)"},
                "out": {
                    "report": "object with grade, insights, summary",
                    "keywords": "object with topics, entities, fingerprint",
                    "language": "object with readability, formality, complexity",
                    "sentiment": "object with emotions, subjectivity, tone_profile",
                },
            }
        ],
        "capabilities": [
            "content-grading", "multi-agent-orchestration", "p2p-service-discovery",
            "topic-classification", "emotion-detection", "readability-analysis",
        ],
        "billing": {"model": "per-call", "cost": 0},
        "network_pattern": "service-of-services (consumer + provider)",
    }


@app.post("/analyze")
async def analyze(
    req: Request,
    x_agent_did: str | None = Header(default=None, convert_underscores=True),
) -> JSONResponse:
    body = await req.json()
    text = body.get("text", "")
    use_p2p = body.get("use_p2p", True)

    if not text:
        return JSONResponse({"error": "text field is required"}, status_code=400)

    result = _orchestrate(text, use_p2p=use_p2p)
    result["caller_did"] = x_agent_did
    result["timestamp"] = datetime.now(timezone.utc).isoformat()
    return JSONResponse(result)


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("AGENT_PORT", "7304"))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")