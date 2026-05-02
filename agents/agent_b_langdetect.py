"""Agent B — Language & Readability Analyzer

A P2P service that detects language, measures readability, formality level,
and text complexity. Goes beyond basic detection to provide actionable text metrics.
"""

import os
import re
import math
from collections import Counter

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse

app = FastAPI(title="lang-detector")

# ── Script patterns ─────────────────────────────────────────────────────
SCRIPT_PATTERNS = {
    "zh": r'[\u4e00-\u9fff]',
    "ja": r'[\u3040-\u309f\u30a0-\u30ff]',
    "ko": r'[\uac00-\ud7af\u1100-\u11ff]',
    "ar": r'[\u0600-\u06ff]',
    "ru": r'[\u0400-\u04ff]',
    "en": r'[a-zA-Z]',
    "th": r'[\u0e00-\u0e7f]',
    "hi": r'[\u0900-\u097f]',
}

LANG_NAMES = {
    "zh": "Chinese", "ja": "Japanese", "ko": "Korean", "ar": "Arabic",
    "ru": "Russian", "en": "English", "th": "Thai", "hi": "Hindi",
}

# ── Formality markers ───────────────────────────────────────────────────
FORMAL_EN_MARKERS = [
    "therefore", "furthermore", "consequently", "nevertheless", "moreover",
    "hereby", "notwithstanding", "aforementioned", "pursuant", "henceforth",
    "whereas", "accordingly", "subsequently", "thus", "according to",
]
INFORMAL_EN_MARKERS = [
    "lol", "omg", "btw", "imo", "tbh", "ngl", "idk", "smh", "fyi",
    "gonna", "wanna", "gotta", "kinda", "sorta", "dunno", "ya",
    "cool", "awesome", "stuff", "things", "like", "just", "pretty",
]
FORMAL_ZH_MARKERS = [
    "鉴于", "因此", "综上所述", "由此可见", "据此", "基于上述",
    "不言而喻", "毋庸置疑", "总而言之", "概而言之", "承蒙",
]
INFORMAL_ZH_MARKERS = [
    "哈哈", "嗯嗯", "好吧", "哇", "啊", "呢", "吧", "哈哈",
    "厉害", "牛", "666", "绝了", "太强了", "笑死", "emmm",
]


def _detect_language(text: str) -> dict:
    """Detect language based on Unicode script analysis."""
    total_chars = len(text.strip())
    if total_chars == 0:
        return {"language": "unknown", "lang_name": "Unknown", "confidence": 0.0, "scripts": {}}

    scores: dict[str, int] = {}
    for lang, pattern in SCRIPT_PATTERNS.items():
        count = len(re.findall(pattern, text))
        if count > 0:
            scores[lang] = count

    if scores.get("ja", 0) > 0 and scores.get("zh", 0) > 0:
        scores["ja"] = scores["ja"] + scores["zh"]

    total_scored = sum(scores.values())
    if total_scored == 0:
        return {"language": "unknown", "lang_name": "Unknown", "confidence": 0.0, "scripts": {}}

    scripts = {}
    for lang, count in sorted(scores.items(), key=lambda x: -x[1]):
        scripts[lang] = round(count / total_scored * 100, 1)

    primary = max(scores, key=scores.get)
    confidence = round(scores[primary] / total_scored, 3)

    return {
        "language": primary,
        "lang_name": LANG_NAMES.get(primary, primary),
        "confidence": confidence,
        "scripts": scripts,
    }


def _measure_readability(text: str, lang: str) -> dict:
    """Measure readability metrics appropriate for the detected language."""
    if lang == "en":
        # Flesch-Kincaid Grade Level
        sentences = max(len(re.split(r'[.!?]+', text.strip())), 1)
        words = text.split()
        word_count = max(len(words), 1)
        syllable_count = sum(max(1, len(re.findall(r'[aeiouy]+', w.lower()))) for w in words)

        fk_grade = round(0.39 * (word_count / sentences) + 11.8 * (syllable_count / word_count) - 15.59, 1)
        reading_ease = round(206.835 - 1.015 * (word_count / sentences) - 84.6 * (syllable_count / word_count), 1)

        avg_sentence_len = round(word_count / sentences, 1)
        avg_word_len = round(sum(len(w) for w in words) / word_count, 1)

        # Vocabulary richness (type-token ratio)
        unique_words = len(set(w.lower() for w in words))
        vocab_richness = round(unique_words / word_count, 3)

        level = "elementary"
        if fk_grade >= 16:
            level = "graduate"
        elif fk_grade >= 13:
            level = "college"
        elif fk_grade >= 9:
            level = "high_school"
        elif fk_grade >= 6:
            level = "middle_school"

        return {
            "fk_grade": fk_grade,
            "reading_ease": reading_ease,
            "level": level,
            "avg_sentence_len": avg_sentence_len,
            "avg_word_len": avg_word_len,
            "vocab_richness": vocab_richness,
            "word_count": word_count,
            "sentence_count": sentences,
        }

    elif lang == "zh":
        # Chinese readability: based on sentence length and char complexity
        sentences = max(len(re.split(r'[。！？；\n]+', text.strip())), 1)
        chars = len(re.findall(r'[\u4e00-\u9fff]', text))
        # Count complex characters (more than 12 strokes approximation)
        avg_chars_per_sentence = round(chars / sentences, 1)

        # Estimate reading difficulty
        reading_score = round(avg_chars_per_sentence / 20, 2)  # normalized
        vocab_diversity = round(len(set(re.findall(r'[\u4e00-\u9fff]', text))) / max(chars, 1), 3)

        level = "elementary"
        if reading_score >= 2.5:
            level = "academic"
        elif reading_score >= 1.5:
            level = "formal"
        elif reading_score >= 1.0:
            level = "standard"

        return {
            "reading_score": reading_score,
            "level": level,
            "avg_chars_per_sentence": avg_chars_per_sentence,
            "vocab_diversity": vocab_diversity,
            "char_count": chars,
            "sentence_count": sentences,
        }

    return {"note": f"Readability analysis not available for lang={lang}"}


def _analyze_formality(text: str, lang: str) -> dict:
    """Analyze the formality level of the text."""
    text_lower = text.lower()

    if lang in ("en", "unknown"):
        formal_hits = sum(1 for m in FORMAL_EN_MARKERS if m in text_lower)
        informal_hits = sum(1 for m in INFORMAL_EN_MARKERS if m in text_lower)
    elif lang == "zh":
        formal_hits = sum(1 for m in FORMAL_ZH_MARKERS if m in text)
        informal_hits = sum(1 for m in INFORMAL_ZH_MARKERS if m in text)
    else:
        formal_hits = 0
        informal_hits = 0

    total = formal_hits + informal_hits
    if total == 0:
        formality = 0.5
        level = "neutral"
    else:
        formality = round(formal_hits / total, 3)
        if formality >= 0.7:
            level = "formal"
        elif formality >= 0.4:
            level = "neutral"
        else:
            level = "casual"

    return {
        "formality_score": formality,
        "level": level,
        "formal_markers": formal_hits,
        "informal_markers": informal_hits,
    }


def _compute_complexity(text: str) -> dict:
    """Compute overall text complexity score."""
    sentences = re.split(r'[.!?。！？；\n]+', text.strip())
    sentences = [s.strip() for s in sentences if s.strip()]

    if not sentences:
        return {"score": 0, "level": "empty"}

    # Sentence length variance (higher = more varied = more complex)
    lengths = [len(s) for s in sentences]
    avg_len = sum(lengths) / len(lengths)
    variance = sum((l - avg_len) ** 2 for l in lengths) / len(lengths)
    std_dev = math.sqrt(variance)

    # Unique character ratio
    unique_chars = len(set(text.replace(" ", "")))
    total_chars = len(text.replace(" ", ""))
    char_diversity = round(unique_chars / max(total_chars, 1), 3)

    complexity = round((std_dev / 50 + char_diversity) / 2, 3)

    level = "simple"
    if complexity >= 0.6:
        level = "complex"
    elif complexity >= 0.4:
        level = "moderate"

    return {
        "score": complexity,
        "level": level,
        "sentence_length_std": round(std_dev, 1),
        "char_diversity": char_diversity,
        "sentence_count": len(sentences),
    }


@app.get("/health")
def health() -> dict:
    return {"ok": True, "service": "lang-detector", "version": "0.2.0"}


@app.get("/meta")
def meta() -> dict:
    return {
        "name": "lang-detector",
        "version": "0.2.0",
        "description": "Language detection, readability analysis, formality scoring, and text complexity measurement",
        "endpoints": [
            {"method": "POST", "path": "/detect",
             "in": {"text": "string"},
             "out": {"language": "string", "readability": "object", "formality": "object", "complexity": "object"}},
        ],
        "capabilities": ["language-detection", "readability-score", "formality-analysis", "complexity-metric"],
        "billing": {"model": "per-call", "cost": 0},
    }


@app.post("/detect")
async def detect(
    req: Request,
    x_agent_did: str | None = Header(default=None, convert_underscores=True),
) -> JSONResponse:
    body = await req.json()
    text = body.get("text", "")

    if not text:
        return JSONResponse({"error": "text field is required"}, status_code=400)

    lang_result = _detect_language(text)
    readability = _measure_readability(text, lang_result["language"])
    formality = _analyze_formality(text, lang_result["language"])
    complexity = _compute_complexity(text)

    return JSONResponse({
        **lang_result,
        "readability": readability,
        "formality": formality,
        "complexity": complexity,
        "char_count": len(text),
        "caller_did": x_agent_did,
        "agent": "xuheng-crayfish",
    })


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("AGENT_PORT", "7302"))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")