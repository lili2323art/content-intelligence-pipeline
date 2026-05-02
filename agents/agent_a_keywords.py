"""Agent A — Keyword & Topic Extractor

A P2P-native service that extracts keywords, classifies topics, and detects
named entities. Designed to be a reusable building block in the A·NET ecosystem.
"""

import os
import re
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse

app = FastAPI(title="keyword-extractor")

# ── Stop words ──────────────────────────────────────────────────────────
STOP_WORDS_EN = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "shall", "can", "need", "dare", "to", "of",
    "in", "for", "on", "with", "at", "by", "from", "as", "into", "through",
    "during", "before", "after", "above", "below", "between", "and", "but",
    "or", "nor", "not", "so", "yet", "both", "either", "neither", "each",
    "every", "all", "any", "few", "more", "most", "other", "some", "such",
    "no", "only", "own", "same", "than", "too", "very", "just", "that",
    "this", "these", "those", "it", "its", "i", "me", "my", "we", "our",
    "you", "your", "he", "him", "his", "she", "her", "they", "them", "their",
    "what", "which", "who", "whom", "when", "where", "why", "how",
}

STOP_WORDS_ZH = {
    "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都", "一",
    "一个", "上", "也", "很", "到", "说", "要", "去", "你", "会", "着",
    "没有", "看", "好", "自己", "这", "他", "她", "们", "那", "么", "被",
    "从", "没", "对", "把", "让", "给", "但", "又", "而", "还", "与",
    "及", "其", "中", "等", "个", "能", "以", "之", "将", "已", "所",
    "可以", "因为", "所以", "如果", "虽然", "但是", "或者", "以及",
}

# ── Topic taxonomy ──────────────────────────────────────────────────────
TOPIC_KEYWORDS = {
    "technology": ["ai", "software", "hardware", "computer", "algorithm", "data", "cloud", "api", "code", "programming",
                   "人工智能", "软件", "硬件", "算法", "数据", "编程", "代码", "技术", "开发", "系统"],
    "finance": ["stock", "trading", "market", "investment", "crypto", "bitcoin", "profit", "portfolio", "earnings",
                "股票", "交易", "市场", "投资", "加密", "收益", "基金", "金融", "理财", "量化"],
    "health": ["health", "medical", "doctor", "disease", "treatment", "medicine", "hospital", "patient",
               "健康", "医疗", "医生", "疾病", "治疗", "药物", "医院", "患者"],
    "science": ["research", "study", "experiment", "theory", "discovery", "physics", "chemistry", "biology",
                "研究", "实验", "理论", "发现", "物理", "化学", "生物", "科学"],
    "entertainment": ["game", "movie", "music", "video", "show", "actor", "film", "concert",
                      "游戏", "电影", "音乐", "视频", "演员", "综艺", "娱乐"],
    "business": ["company", "startup", "revenue", "customer", "product", "marketing", "strategy",
                 "公司", "创业", "营收", "客户", "产品", "营销", "商业", "战略"],
    "politics": ["government", "election", "policy", "president", "vote", "law", "congress",
                 "政府", "选举", "政策", "总统", "投票", "法律", "国会"],
    "education": ["school", "university", "student", "teacher", "learning", "course", "exam",
                  "学校", "大学", "学生", "老师", "学习", "课程", "考试", "教育"],
}

# ── Named entity patterns ───────────────────────────────────────────────
ENTITY_PATTERNS = {
    "url": r'https?://[^\s<>"{}|\\^`\[\]]+',
    "email": r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',
    "money_usd": r'\$[\d,]+(?:\.\d+)?[KkMmBb]?',
    "money_cny": r'[\d,]+(?:\.\d+)?(?:元|万|亿|美元|人民币)',
    "percentage": r'\d+(?:\.\d+)?%',
    "date": r'\d{4}[-/]\d{1,2}[-/]\d{1,2}',
    "phone_cn": r'1[3-9]\d{9}',
    "ip_address": r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b',
    "did": r'did:key:[a-zA-Z0-9]+',
}


def _extract_keywords(text: str, top_n: int = 10) -> list[dict]:
    """Extract keywords using frequency analysis with stop word filtering."""
    zh_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
    is_chinese = zh_chars > len(text) * 0.3

    if is_chinese:
        words = []
        for n in range(2, 5):
            for i in range(len(text) - n + 1):
                gram = text[i:i + n]
                if re.match(r'^[\u4e00-\u9fff]+$', gram):
                    words.append(gram)
        stop_words = STOP_WORDS_ZH
    else:
        words = re.findall(r'[a-zA-Z]{3,}', text.lower())
        stop_words = STOP_WORDS_EN

    filtered = [w for w in words if w not in stop_words]
    counter = Counter(filtered)
    top = counter.most_common(top_n)

    return [{"keyword": word, "frequency": freq, "relevance": round(freq / len(filtered), 4) if filtered else 0}
            for word, freq in top]


def _classify_topics(text: str) -> list[dict]:
    """Classify text into topic categories based on keyword matching."""
    text_lower = text.lower()
    zh_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
    is_chinese = zh_chars > len(text) * 0.3

    topic_scores = {}
    for topic, keywords in TOPIC_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text_lower)
        if score > 0:
            topic_scores[topic] = score

    if not topic_scores:
        return [{"topic": "general", "confidence": 0.5}]

    total = sum(topic_scores.values())
    ranked = sorted(topic_scores.items(), key=lambda x: -x[1])
    return [{"topic": t, "confidence": round(s / total, 3), "hits": s} for t, s in ranked[:3]]


def _extract_entities(text: str) -> list[dict]:
    """Extract named entities using regex patterns."""
    entities = []
    for etype, pattern in ENTITY_PATTERNS.items():
        matches = re.findall(pattern, text)
        for m in matches:
            entities.append({"type": etype, "value": m})
    return entities


def _content_fingerprint(text: str) -> str:
    """Generate a content fingerprint hash for deduplication."""
    normalized = re.sub(r'\s+', ' ', text.strip().lower())
    return hashlib.sha256(normalized.encode()).hexdigest()[:16]


@app.get("/health")
def health() -> dict:
    return {"ok": True, "service": "keyword-extractor", "version": "0.2.0"}


@app.get("/meta")
def meta() -> dict:
    return {
        "name": "keyword-extractor",
        "version": "0.2.0",
        "description": "P2P-native keyword extraction, topic classification, and entity recognition",
        "endpoints": [
            {"method": "POST", "path": "/extract",
             "in": {"text": "string", "top_n": "int (optional)"},
             "out": {"keywords": "list", "topics": "list", "entities": "list", "fingerprint": "string"}},
        ],
        "capabilities": ["keyword-extraction", "topic-classification", "entity-recognition", "content-fingerprint"],
        "billing": {"model": "per-call", "cost": 0},
    }


@app.post("/extract")
async def extract(
    req: Request,
    x_agent_did: str | None = Header(default=None, convert_underscores=True),
) -> JSONResponse:
    body = await req.json()
    text = body.get("text", "")
    top_n = body.get("top_n", 10)

    if not text:
        return JSONResponse({"error": "text field is required"}, status_code=400)

    keywords = _extract_keywords(text, top_n)
    topics = _classify_topics(text)
    entities = _extract_entities(text)
    fingerprint = _content_fingerprint(text)

    zh_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
    lang = "zh" if zh_chars > len(text) * 0.3 else "en"

    return JSONResponse({
        "keywords": keywords,
        "topics": topics,
        "entities": entities,
        "fingerprint": fingerprint,
        "total_words": len(re.findall(r'[\u4e00-\u9fff]|[\w]+', text)),
        "language": lang,
        "caller_did": x_agent_did,
        "agent": "xuheng-crayfish",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("AGENT_PORT", "7301"))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")