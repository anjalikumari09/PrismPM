"""PRD and User Story Generation Agent grounded in real customer evidence."""

import re
from typing import Dict, List, Optional
from agents.llm_client import generate_json

PROBLEM_OR_REQUEST_CUES = {
    "bug", "error", "fail", "fails", "failed", "slow", "broken", "issue", "problem",
    "crash", "crashes", "timeout", "hang", "hangs", "lag", "freeze", "freezes",
    "cannot", "can't", "unable", "missing", "need", "please", "add", "fix", "wish",
    "want", "improve", "support", "stuck", "blocked", "refund", "wrong",
}
PRAISE_CUES = {"love", "great", "amazing", "awesome", "best", "smooth", "easy", "perfect", "excellent"}


def _is_problem_or_request(fb: Dict) -> bool:
    """Return True if a feedback record describes a problem or feature request rather than pure praise."""
    sentiment = (fb.get("sentiment") or "").lower()
    rating = fb.get("rating")
    text_lower = (fb.get("feedback_text") or "").lower()
    words = set(re.findall(r"[a-z']+", text_lower))

    has_problem_cue = bool(words & PROBLEM_OR_REQUEST_CUES)
    has_praise_cue = bool(words & PRAISE_CUES)

    if sentiment == "negative":
        return True
    if rating is not None and rating <= 3 and has_problem_cue:
        return True
    if rating is not None and rating <= 2:
        return True
    if sentiment == "positive" and not has_problem_cue:
        return False
    if has_praise_cue and not has_problem_cue and (rating is None or rating >= 4):
        return False
    return has_problem_cue or sentiment != "positive"


def select_problem_evidence(evidence_feedback: List[Dict]) -> List[Dict]:
    """Select problem/request evidence first; never return pure praise as a problem."""
    problems = [fb for fb in evidence_feedback if _is_problem_or_request(fb)]
    if problems:
        # Sort negative/low-rating items first
        problems.sort(
            key=lambda x: (
                0 if x.get("sentiment") == "negative" else 1,
                x.get("rating") if x.get("rating") is not None else 3,
            )
        )
        return problems
    # If all items were neutral/unclassified without strong praise, exclude obvious praise
    non_praise = [fb for fb in evidence_feedback if (fb.get("sentiment") or "").lower() != "positive"]
    return non_praise


def generate_prd(
    feature: Dict,
    evidence_feedback: List[Dict],
    analytics_metrics: Optional[List[Dict]] = None,
    target_audience: str = "End users & product team",
) -> Dict:
    """
    Generate an evidence-grounded PRD and User Stories for a chosen feature.
    Only cites valid workspace feedback_ids and problem/request evidence.
    """
    analytics_metrics = analytics_metrics or []
    actionable_evidence = select_problem_evidence(evidence_feedback)
    valid_id_prefixes = {fb["feedback_id"][:8] for fb in evidence_feedback if fb.get("feedback_id")}

    quotes = [
        f"[{fb['feedback_id'][:8]}] ({fb.get('source', 'unknown')}, customer={fb.get('customer_id') or 'anon'}): \"{fb['feedback_text'][:160]}\""
        for fb in actionable_evidence[:6]
    ]
    metric_lines = [
        f"{m['metric_name']}: {m['metric_value']} {m.get('unit') or ''} ({m.get('period') or 'current'})"
        for m in analytics_metrics[:4]
    ]

    prompt = (
        f"Create a concise, evidence-grounded PRD JSON for feature '{feature['title']}'.\n"
        f"Description: {feature['description']}\n"
        f"Unique customers affected: {feature.get('unique_customer_count', 1)}\n"
        f"Customer Problem/Request Evidence (cite ONLY these IDs in brackets):\n"
        + ("\n".join(quotes) or "No problem evidence provided.")
        + "\n"
        f"Analytics:\n" + ("\n".join(metric_lines) or "None") + "\n"
        "Return JSON with keys: title, problem_statement, goals (list), non_goals (list), "
        "requirements (list), success_metrics (list), user_stories (list of {persona, user_story, acceptance_criteria (list), priority})."
    )
    llm_data = generate_json(prompt)
    if llm_data and isinstance(llm_data, dict) and llm_data.get("problem_statement"):
        llm_data["evidence_citations"] = quotes
        llm_data["generation_source"] = "llm"
        # Ensure requirements only reference real workspace feedback IDs if bracketed IDs appear
        cleaned_reqs = []
        for req in llm_data.get("requirements", []):
            req_str = str(req)
            for ref in re.findall(r"\[([a-f0-9-]{6,36})\]", req_str, re.IGNORECASE):
                if ref[:8] not in valid_id_prefixes:
                    req_str = req_str.replace(f"[{ref}]", "").strip()
            cleaned_reqs.append(req_str)
        llm_data["requirements"] = cleaned_reqs
        return llm_data

    # Evidence-grounded deterministic synthesis fallback
    cust_count = feature.get("unique_customer_count", len(evidence_feedback))
    mention_count = feature.get("request_count", len(evidence_feedback))
    top_quote_ids = ", ".join(fb["feedback_id"][:8] for fb in actionable_evidence[:3]) or "N/A"

    problem_statement = (
        f"{cust_count} unique customers ({mention_count} total mentions) reported friction with "
        f"'{feature['title']}'. Specifically: {feature['description']} "
        f"(Grounded in feedback IDs: {top_quote_ids})."
    )

    goals = [
        f"Eliminate the core customer pain points identified in {feature['title']} across {target_audience}.",
        f"Address verified blockers raised in feedback records ({top_quote_ids}).",
        "Instrument post-launch telemetry to verify measurable improvement within 30 days.",
    ]
    non_goals = [
        "Unrelated UI redesigns not supported by customer feedback in this theme.",
        "Custom one-off workarounds for single accounts without broader workspace value.",
    ]

    requirements = []
    for idx, fb in enumerate(actionable_evidence[:4], start=1):
        snippet = fb["feedback_text"][:100].rstrip(".")
        requirements.append(
            f"REQ-{idx}: Resolve customer-reported issue \"{snippet}\" [Evidence: {fb['feedback_id'][:8]}]."
        )
    if not requirements:
        requirements.append(f"REQ-1: Implement {feature['title']} based on verified workspace requirements.")

    success_metrics = [
        f"Reduce negative feedback volume for '{feature['title']}' by >= 60% in the next release cycle.",
        "Achieve >= 99.5% reliability / completion rate on affected workflows.",
    ]
    for m in analytics_metrics[:2]:
        success_metrics.append(f"Improve baseline metric '{m['metric_name']}' from {m['metric_value']} {m.get('unit') or ''}.")

    user_stories = [
        {
            "persona": "Workspace User",
            "user_story": f"As a Workspace User, I want {feature['title'].lower()} so that my daily workflow is not blocked.",
            "acceptance_criteria": [
                f"Given a user triggers the {feature['title']} flow, when it executes under normal load, then it completes without errors.",
                f"Telemetry logs completion and failure events for PM dashboard verification (ref: {top_quote_ids}).",
            ],
            "priority": "high",
        },
        {
            "persona": "Workspace Admin / PM",
            "user_story": f"As a Workspace Admin, I want visibility and control over {feature['title'].lower()} so our team can adopt it safely.",
            "acceptance_criteria": [
                "Workspace isolation is preserved so no cross-workspace data is exposed.",
                "Audit log records configuration or approval changes.",
            ],
            "priority": "medium",
        },
    ]

    return {
        "title": f"PRD: {feature['title']}",
        "problem_statement": problem_statement,
        "goals": goals,
        "non_goals": non_goals,
        "requirements": requirements,
        "success_metrics": success_metrics,
        "evidence_citations": quotes,
        "user_stories": user_stories,
        "generation_source": "template",
    }
