"""Sentiment Analysis Agent with strong star-rating calibration."""

import re
from typing import Dict, Optional

POSITIVE_WORDS = {
    "love", "great", "amazing", "awesome", "helpful", "clean", "modern", "fast",
    "intuitive", "best", "solved", "easy", "clear", "good", "excellent", "smooth",
}
NEGATIVE_WORDS = {
    "fail", "fails", "failed", "broken", "crash", "crashes", "slow", "painfully",
    "timeout", "times", "error", "blocked", "frustrating", "hangs", "lag", "degraded",
    "missing", "confusing", "wrong", "double", "refund", "locked", "cannot", "cant",
    "unable", "bug", "issue", "problem", "noisy", "outdated", "lacks", "worst",
}
REQUEST_WORDS = {"please", "add", "need", "would", "wish", "want", "build", "support"}
TOKEN_RE = re.compile(r"[a-z0-9']+")


def analyze_sentiment(text: str, rating: Optional[int] = None) -> Dict:
    """
    Classify feedback sentiment into positive, negative, or neutral with a score in [-1, 1].
    Gives explicit star ratings strong priority when present so 1-2 star reviews are not
    misclassified as positive and 5-star reviews are not misclassified as negative.
    """
    tokens = TOKEN_RE.findall((text or "").lower())
    pos_hits = 0
    neg_hits = 0

    for i, tok in enumerate(tokens):
        negated = i > 0 and tokens[i - 1] in {"not", "no", "never", "cannot", "cant", "isnt", "wasnt"}
        if tok in POSITIVE_WORDS:
            if negated:
                neg_hits += 1
            else:
                pos_hits += 1
        elif tok in NEGATIVE_WORDS:
            if negated:
                pos_hits += 0.5
            else:
                neg_hits += 1

    req_hits = sum(1 for t in tokens if t in REQUEST_WORDS)

    text_score = 0.0
    if pos_hits + neg_hits > 0:
        text_score = (pos_hits - neg_hits) / (pos_hits + neg_hits + 1.0)

    # Strong star-rating calibration when rating is provided
    if rating is not None:
        if rating <= 2:
            score = round(min(-0.45, text_score - 0.5), 3)
            return {"sentiment": "negative", "score": max(-1.0, score)}
        if rating == 5:
            score = round(max(0.5, text_score + 0.4), 3)
            return {"sentiment": "positive", "score": min(1.0, score)}
        if rating == 4:
            if neg_hits >= 3 and pos_hits == 0:
                return {"sentiment": "neutral", "score": round(max(-0.1, text_score), 3)}
            score = round(max(0.35, text_score + 0.25), 3)
            return {"sentiment": "positive", "score": min(1.0, score)}

    # Pure polite feature request with rating 3 or no negative words
    if neg_hits == 0 and pos_hits <= 1 and req_hits >= 1 and (rating is None or rating == 3):
        return {"sentiment": "neutral", "score": round(text_score, 3)}

    if text_score >= 0.2:
        label = "positive"
    elif text_score <= -0.15:
        label = "negative"
    else:
        label = "neutral"

    return {"sentiment": label, "score": round(text_score, 3)}
