"""Feature Request Aggregation Agent grounded strictly in actual workspace reviews."""

from typing import Dict, List


def _summarize_theme_reviews(theme_items: List[Dict], theme_name: str, desc: str) -> str:
    """Build an evidence-grounded feature description from actual reviews in the theme."""
    if not theme_items:
        return desc or f"Address customer feedback grouped under {theme_name}."

    # Prefer negative or request-oriented reviews for the problem description
    prioritized = sorted(
        theme_items,
        key=lambda x: (
            0 if x.get("sentiment") == "negative" else (1 if x.get("sentiment") == "neutral" else 2),
            x.get("rating") if x.get("rating") is not None else 3,
        ),
    )
    snippets = []
    seen = set()
    for item in prioritized:
        txt = (item.get("feedback_text") or "").strip()
        if not txt:
            continue
        short = txt[:115].rstrip(".")
        if short.lower() not in seen:
            seen.add(short.lower())
            snippets.append(f'"{short}"')
        if len(snippets) >= 2:
            break

    if not snippets:
        return desc or f"Address customer feedback grouped under {theme_name}."
    return f"Based on customer feedback for {theme_name}: " + "; ".join(snippets) + "."


def group_feature_requests(feedback_items: List[Dict], themes: List[Dict]) -> List[Dict]:
    """
    Aggregate actionable feature requests from extracted themes and actual feedback.
    Excludes pure praise themes and never invents details absent from the reviews.
    """
    fb_by_id = {item["feedback_id"]: item for item in feedback_items if item.get("feedback_id")}
    features: List[Dict] = []

    for theme in themes:
        t_name = theme["theme_name"]
        if t_name == "Positive Experience & Support" or (
            theme.get("negative_ratio", 0.0) == 0.0 and theme.get("positive_ratio", 0.0) >= 0.8
        ):
            continue

        sup_ids = theme.get("supporting_feedback_ids") or []
        theme_items = [fb_by_id[fid] for fid in sup_ids if fid in fb_by_id]
        title = f"Improve {t_name}"
        desc = _summarize_theme_reviews(theme_items, t_name, theme.get("description") or "")

        features.append(
            {
                "title": title,
                "description": desc,
                "theme_name": t_name,
                "request_count": theme["mention_count"],
                "unique_customer_count": theme["unique_customer_count"],
                "negative_ratio": theme.get("negative_ratio", 0.0),
                "supporting_feedback_ids": sup_ids,
            }
        )

    features.sort(key=lambda x: (x["unique_customer_count"], x["request_count"]), reverse=True)
    return features
