"""Agent C — Sentiment & Emotion Analyzer

A P2P service that performs multi-dimensional sentiment analysis including
emotion detection, intensity scoring, and subjectivity analysis.
Supports Chinese and English with P2P billing awareness.
"""

import os
import re
import math
from datetime import datetime, timezone

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse

app = FastAPI(title="sentiment-analyzer")

# ── English sentiment lexicons ──────────────────────────────────────────
POS_WORDS_EN = {
    "good", "great", "excellent", "amazing", "wonderful", "fantastic", "awesome",
    "love", "happy", "joy", "beautiful", "brilliant", "perfect", "best", "better",
    "success", "successful", "impressive", "remarkable", "outstanding", "superb",
    "positive", "benefit", "innovative", "exciting", "elegant",
    "powerful", "effective", "efficient", "creative", "delightful", "graceful",
    "incredible", "magnificent", "marvelous", "spectacular", "terrific", "thriving",
    "prosperous", "flourishing", "triumphant", "victorious", "optimistic", "hopeful",
}

NEG_WORDS_EN = {
    "bad", "terrible", "awful", "horrible", "poor", "worst", "worse", "ugly",
    "sad", "angry", "hate", "disgusting", "disappointing", "failure", "failed",
    "negative", "problem", "issue", "bug", "error", "broken", "wrong", "difficult",
    "impossible", "concern", "worried", "fear", "risk", "threat", "danger",
    "dreadful", "abysmal", "atrocious", "catastrophic", "devastating", "dire",
    "dismal", "ghastly", "grim", "hopeless", "inferior", "miserable",
    "pathetic", "tragic", "unfortunate", "wretched", "alarming", "distressing",
}

# ── Chinese sentiment lexicons ──────────────────────────────────────────
POS_WORDS_ZH = {
    "好", "棒", "优秀", "出色", "精彩", "完美", "卓越", "杰出", "漂亮", "美丽",
    "成功", "创新", "突破", "进步", "发展", "繁荣", "强大", "高效",
    "喜欢", "快乐", "幸福", "希望", "乐观", "积极", "满意", "赞赏", "佩服",
    "伟大", "辉煌", "灿烂", "光明", "温暖", "和谐", "友好", "热情",
    "了不起", "厉害", "牛", "赞", "妙", "绝", "强", "佳", "优", "善",
}

NEG_WORDS_ZH = {
    "坏", "差", "糟", "烂", "可怕", "糟糕", "失望", "失败", "问题",
    "困难", "危险", "担心", "恐惧", "忧虑", "悲观", "消极", "不满", "愤怒",
    "讨厌", "痛恨", "悲哀", "悲伤", "痛苦", "挑战", "危机", "威胁",
    "恶劣", "严重", "恐怖", "残酷", "悲惨", "不幸", "暗淡", "阴暗", "冷漠",
    "无奈", "崩溃", "无望", "绝望", "惨", "丑", "恶", "劣", "低",
}

# ── Emotion lexicons (Joy/Sadness/Anger/Fear/Surprise) ──────────────────
EMOTION_EN = {
    "joy": {
        "happy", "joy", "delighted", "excited", "thrilled", "elated", "cheerful",
        "glad", "pleased", "wonderful", "fantastic", "amazing", "celebrate", "laugh",
        "smile", "fun", "enjoy", "delight", "bliss", "ecstatic",
    },
    "sadness": {
        "sad", "unhappy", "depressed", "melancholy", "grief", "sorrow", "heartbroken",
        "miserable", "gloomy", "hopeless", "tragic", "tearful", "lonely", "lost",
        "painful", "suffering", "mourning", "devastated", "despair", "regret",
    },
    "anger": {
        "angry", "furious", "rage", "outraged", "irritated", "annoyed", "hostile",
        "hate", "hatred", "resentful", "bitter", "livid", "infuriated", "enraged",
        "frustrated", "aggravated", "mad", "disgusted", "contempt", "wrath",
    },
    "fear": {
        "afraid", "scared", "terrified", "fearful", "anxious", "worried", "nervous",
        "panic", "dread", "horror", "alarmed", "apprehensive", "uneasy", "frightened",
        "phobia", "threat", "danger", "risk", "vulnerable", "helpless",
    },
    "surprise": {
        "surprised", "amazed", "astonished", "shocked", "stunned", "unexpected",
        "wow", "incredible", "unbelievable", "remarkable", "extraordinary", "sudden",
        "startling", "mind-blowing", "overwhelming", "breathtaking", "miracle",
    },
}

EMOTION_ZH = {
    "joy": {
        "开心", "高兴", "快乐", "幸福", "兴奋", "愉快", "欢乐", "喜悦", "欣喜",
        "满足", "满意", "舒服", "享受", "庆祝", "欢笑", "微笑", "乐", "喜",
    },
    "sadness": {
        "难过", "伤心", "悲伤", "痛苦", "哀伤", "悲哀", "忧伤", "心痛", "流泪",
        "孤独", "寂寞", "失落", "绝望", "凄凉", "惨", "悲", "愁", "泣",
    },
    "anger": {
        "生气", "愤怒", "暴怒", "恼火", "恼怒", "气愤", "发火", "火大", "怒",
        "讨厌", "恨", "厌恶", "嫌弃", "怨恨", "狂怒", "暴躁", "烦",
    },
    "fear": {
        "害怕", "恐惧", "担心", "焦虑", "紧张", "不安", "恐慌", "畏惧", "怕",
        "心慌", "慌张", "胆小", "忧虑", "不安", "惊慌", "吓", "危",
    },
    "surprise": {
        "惊讶", "震惊", "吃惊", "意外", "没想到", "意想不到", "突然",
        "惊叹", "惊喜", "不可思议", "难以置信", "哇", "啊", "天哪",
    },
}

# ── Subjectivity markers ────────────────────────────────────────────────
SUBJ_EN = {
    "i think", "i believe", "i feel", "in my opinion", "i guess", "i suppose",
    "personally", "from my perspective", "it seems", "probably", "maybe",
    "perhaps", "apparently", "supposedly", "allegedly", "i assume",
}
SUBJ_ZH = {
    "我觉得", "我认为", "我感觉", "在我看来", "依我看", "我以为",
    "大概", "也许", "可能", "或许", "似乎", "好像", "估计",
    "应该", "想必", "说不定", "看上去", "看起来",
}

# ── Intensifiers ────────────────────────────────────────────────────────
INTENSIFIERS_EN = {
    "very": 1.5, "extremely": 2.0, "incredibly": 2.0, "absolutely": 2.0,
    "totally": 1.5, "completely": 1.5, "utterly": 2.0, "deeply": 1.5,
    "highly": 1.5, "truly": 1.5, "really": 1.3, "so": 1.3, "quite": 1.2,
    "rather": 1.1, "somewhat": 0.8, "slightly": 0.6, "barely": 0.5,
    "hardly": 0.5, "not": -1.0, "never": -1.0, "no": -0.8,
}
INTENSIFIERS_ZH = {
    "非常": 1.5, "极其": 2.0, "特别": 1.5, "十分": 1.5, "太": 1.8,
    "很": 1.3, "真": 1.3, "相当": 1.2, "挺": 1.1, "有点": 0.7,
    "稍微": 0.6, "略微": 0.6, "不": -1.0, "没": -1.0, "非": -0.8,
}


def _analyze_sentiment(text: str) -> dict:
    """Analyze sentiment using lexicon-based approach with intensifiers."""
    zh_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
    is_chinese = zh_chars > len(text) * 0.3

    if is_chinese:
        pos_words, neg_words = POS_WORDS_ZH, NEG_WORDS_ZH
        intensifiers = INTENSIFIERS_ZH
        tokens = list(text)
    else:
        pos_words, neg_words = POS_WORDS_EN, NEG_WORDS_EN
        intensifiers = INTENSIFIERS_EN
        tokens = re.findall(r'[a-zA-Z]+', text.lower())

    pos_hits, neg_hits = [], []
    for token in tokens:
        if token in pos_words:
            pos_hits.append(token)
        elif token in neg_words:
            neg_hits.append(token)

    pos_count, neg_count = len(pos_hits), len(neg_hits)
    total = pos_count + neg_count

    if total == 0:
        score = 0.0
        label = "neutral"
    else:
        score = round((pos_count - neg_count) / total, 3)
        if score > 0.2:
            label = "positive"
        elif score < -0.2:
            label = "negative"
        else:
            label = "neutral"

    # Calculate intensity (0-1)
    text_lower = text.lower()
    intensity_mult = 1.0
    for word, mult in intensifiers.items():
        if word in text_lower:
            intensity_mult = max(intensity_mult, abs(mult))
    intensity = min(abs(score) * intensity_mult, 1.0)

    # Punctuation-based intensity boost
    excl_count = text.count('!') + text.count('！')
    if excl_count > 0:
        intensity = min(intensity + excl_count * 0.1, 1.0)

    emoji = {"positive": "😊", "negative": "😞", "neutral": "😐"}[label]

    return {
        "sentiment": label,
        "score": score,
        "intensity": round(intensity, 3),
        "emoji": emoji,
        "positive_words": list(set(pos_hits))[:5],
        "negative_words": list(set(neg_hits))[:5],
        "pos_count": pos_count,
        "neg_count": neg_count,
    }


def _detect_emotions(text: str) -> list[dict]:
    """Detect emotions present in text with confidence scores."""
    zh_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
    is_chinese = zh_chars > len(text) * 0.3

    if is_chinese:
        lexicon = EMOTION_ZH
        text_lower = text
    else:
        lexicon = EMOTION_EN
        text_lower = text.lower()

    text_words = set(re.findall(r'[\u4e00-\u9fff]+|[a-zA-Z]+', text_lower))

    emotions = []
    for emotion, words in lexicon.items():
        hits = text_words & words
        if hits:
            confidence = min(len(hits) / 5.0, 1.0)
            emotions.append({
                "emotion": emotion,
                "confidence": round(confidence, 3),
                "triggers": list(hits)[:3],
                "emoji": {
                    "joy": "😄", "sadness": "😢", "anger": "😡", "fear": "😨", "surprise": "😲"
                }.get(emotion, "🤔"),
            })

    emotions.sort(key=lambda x: -x["confidence"])

    if not emotions:
        emotions.append({"emotion": "neutral", "confidence": 0.5, "triggers": [], "emoji": "😐"})

    return emotions


def _analyze_subjectivity(text: str) -> dict:
    """Analyze how subjective vs objective the text is."""
    zh_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
    is_chinese = zh_chars > len(text) * 0.3

    markers = SUBJ_ZH if is_chinese else SUBJ_EN
    text_lower = text if is_chinese else text.lower()

    subj_count = sum(1 for m in markers if m in text_lower)

    if subj_count == 0:
        score = 0.2
        level = "objective"
    elif subj_count <= 2:
        score = 0.5
        level = "mixed"
    else:
        score = min(0.8 + subj_count * 0.05, 1.0)
        level = "subjective"

    return {
        "subjectivity": round(score, 3),
        "level": level,
        "markers_found": subj_count,
    }


def _compute_tone_profile(text: str, sentiment: dict, emotions: list) -> dict:
    """Generate an overall tone profile combining all analyses."""
    score = sentiment["score"]
    intensity = sentiment["intensity"]
    primary_emotion = emotions[0]["emotion"] if emotions else "neutral"

    # Map to a 2D mood space: valence (positive/negative) × arousal (calm/excited)
    valence = score  # -1 to 1
    arousal = intensity  # 0 to 1

    # High-arousal positive emotions
    if primary_emotion in ("joy", "surprise") and arousal > 0.5:
        tone_label = "passionate"
    elif primary_emotion == "joy":
        tone_label = "cheerful"
    elif primary_emotion == "anger" and arousal > 0.5:
        tone_label = "agitated"
    elif primary_emotion == "anger":
        tone_label = "critical"
    elif primary_emotion == "sadness":
        tone_label = "melancholic"
    elif primary_emotion == "fear":
        tone_label = "anxious"
    elif primary_emotion == "surprise":
        tone_label = "startled"
    elif abs(valence) < 0.2:
        tone_label = "neutral"
    elif valence > 0:
        tone_label = "calm-positive"
    else:
        tone_label = "calm-negative"

    return {
        "tone": tone_label,
        "valence": round(valence, 3),
        "arousal": round(arousal, 3),
        "primary_emotion": primary_emotion,
    }


@app.get("/health")
def health() -> dict:
    return {"ok": True, "service": "sentiment-analyzer", "version": "0.2.0"}


@app.get("/meta")
def meta() -> dict:
    return {
        "name": "sentiment-analyzer",
        "version": "0.2.0",
        "description": "Multi-dimensional sentiment & emotion analysis with subjectivity scoring and tone profiling",
        "endpoints": [
            {"method": "POST", "path": "/analyze",
             "in": {"text": "string"},
             "out": {
                 "sentiment": "string", "score": "float", "intensity": "float",
                 "emotions": "list", "subjectivity": "object", "tone_profile": "object",
             }},
        ],
        "capabilities": ["sentiment-analysis", "emotion-detection", "subjectivity-scoring", "tone-profiling"],
        "billing": {"model": "per-call", "cost": 0},
    }


@app.post("/analyze")
async def analyze(
    req: Request,
    x_agent_did: str | None = Header(default=None, convert_underscores=True),
) -> JSONResponse:
    body = await req.json()
    text = body.get("text", "")

    if not text:
        return JSONResponse({"error": "text field is required"}, status_code=400)

    sentiment = _analyze_sentiment(text)
    emotions = _detect_emotions(text)
    subjectivity = _analyze_subjectivity(text)
    tone_profile = _compute_tone_profile(text, sentiment, emotions)

    return JSONResponse({
        **sentiment,
        "emotions": emotions,
        "subjectivity": subjectivity,
        "tone_profile": tone_profile,
        "caller_did": x_agent_did,
        "agent": "xuheng-crayfish",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("AGENT_PORT", "7303"))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")