"""Conversational Product Intelligence Assistant combining SQL stats + RAG evidence."""

from typing import Dict, List
from sqlalchemy.orm import Session
from agents.llm_client import generate_text
from database import crud
from rag.retrieval import retrieve_context


def answer_pm_question(db: Session, workspace_id: str, question: str, top_k: int = 6) -> Dict:
    """
    Answer a PM's natural-language question using:
    1. Structured SQL counts/rankings (exact numbers, never hallucinated from chunks).
    2. RAG vector retrieval for qualitative customer quotes and citations.
    """
    stats = crud.get_feedback_stats(db, workspace_id=workspace_id)
    themes = crud.get_themes(db, workspace_id=workspace_id)
    priorities = crud.get_priorities(db, workspace_id=workspace_id)
    metrics = crud.get_analytics_metrics(db, workspace_id=workspace_id)

    total_feedback = stats["total_feedback"]
    unique_customers = stats["unique_customers"]
    neg_count = stats["negative_count"]
    pos_count = stats["positive_count"]

    structured_stats = {
        "total_feedback": total_feedback,
        "unique_customers": unique_customers,
        "negative_count": neg_count,
        "positive_count": pos_count,
        "top_themes": [
            {
                "theme": t.theme_name,
                "unique_customers": t.unique_customer_count,
                "mentions": t.mention_count,
            }
            for t in themes[:5]
        ],
        "top_priorities": [
            {
                "feature": p.feature_name,
                "score": p.pm_override_score if p.pm_override_score is not None else p.priority_score,
                "approved": p.pm_approved,
            }
            for p in priorities[:5]
        ],
    }

    retrieved = retrieve_context(workspace_id=workspace_id, query=question, top_k=top_k)
    citations: List[Dict] = []
    for item in retrieved:
        meta = item["metadata"]
        citations.append(
            {
                "feedback_id": meta.get("feedback_id", ""),
                "source": meta.get("source", "unknown"),
                "customer_id": meta.get("customer_id"),
                "excerpt": item["text"][:200],
                "relevance_score": item["score"],
            }
        )

    evidence_block = "\n".join(
        f"- [{c['feedback_id'][:8]}] ({c['source']}, {c['customer_id']}): {c['excerpt']}"
        for c in citations
    )
    theme_block = ", ".join(f"{t['theme']} ({t['unique_customers']} customers)" for t in structured_stats["top_themes"])
    priority_block = ", ".join(f"{p['feature']} (score {p['score']})" for p in structured_stats["top_priorities"])

    prompt = (
        f"PM Question: {question}\n\n"
        f"Structured Workspace Stats (exact):\n"
        f"- Total Feedback: {total_feedback} from {unique_customers} unique customers\n"
        f"- Negative: {neg_count}, Positive: {pos_count}\n"
        f"- Top Themes: {theme_block or 'Not analyzed yet'}\n"
        f"- Top Priorities: {priority_block or 'Not prioritized yet'}\n"
        f"- Analytics Metrics: {len(metrics)} recorded\n\n"
        f"Retrieved Customer Evidence:\n{evidence_block or 'No matching chunks'}\n\n"
        "Answer concisely, cite feedback IDs in brackets like [abc12345], and never invent numbers."
    )

    llm_answer = generate_text(prompt)
    if llm_answer:
        return {"answer": llm_answer, "citations": citations, "structured_stats": structured_stats}

    # Grounded deterministic fallback answer
    lines = [
        f"Based on **{total_feedback}** feedback items from **{unique_customers}** unique customers "
        f"({neg_count} negative, {pos_count} positive):"
    ]
    if structured_stats["top_themes"]:
        lines.append("\n**Top Themes (by unique customers):**")
        for t in structured_stats["top_themes"][:3]:
            lines.append(f"- **{t['theme']}**: {t['unique_customers']} unique customers ({t['mentions']} mentions)")
    if citations:
        lines.append("\n**Most Relevant Supporting Evidence:**")
        for c in citations[:4]:
            lines.append(f"- `[{c['feedback_id'][:8]}]` ({c['source']}): \"{c['excerpt']}\"")
    else:
        lines.append("\nNo matching feedback chunks found yet. Try uploading feedback or running the analysis pipeline.")

    return {
        "answer": "\n".join(lines),
        "citations": citations,
        "structured_stats": structured_stats,
    }
