"""Tools the PM agent can use. Read tools run at once. Tools that change the workspace wait for the PM."""

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from agents.prioritization_agent import detect_analytics_conflicts
from agents.roadmap_agent import propose_roadmap
from database import crud, models
from rag.retrieval import retrieve_context


class ToolError(Exception):
    """A problem the agent can read and recover from."""


@dataclass
class ToolContext:
    db: Session
    workspace_id: str
    user: models.User


@dataclass
class Tool:
    description: str
    args: Dict[str, str]
    run: Callable[..., str]
    preview: Optional[Callable[..., str]] = None  # set only on tools that need approval

    @property
    def needs_approval(self) -> bool:
        return self.preview is not None


def _quote(feedback_id: str, text: str) -> str:
    """Feedback can't fake a citation, because its own square brackets are replaced."""
    clean = " ".join((text or "").split()).replace("[", "(").replace("]", ")")
    return f'[{feedback_id[:8]}] "{clean[:180]}"'


def _score(p: models.Priority) -> float:
    return p.pm_override_score if p.pm_override_score is not None else p.priority_score


def ranked(ctx: ToolContext) -> List[models.Priority]:
    return sorted(crud.get_priorities(ctx.db, ctx.workspace_id), key=_score, reverse=True)


def _feature(ctx: ToolContext, feature: str) -> models.Priority:
    wanted = (feature or "").strip().lower()
    for p in ranked(ctx):
        if wanted in (p.feature_id.lower(), p.feature_name.lower()):
            if p.pm_approved == "rejected":
                raise ToolError(f"The PM rejected '{p.feature_name}'. Choose another feature.")
            return p
    raise ToolError(f"No feature is called '{feature}'. Use an exact name from list_priorities.")


# --- Read tools ---

def workspace_overview(ctx: ToolContext) -> str:
    rows = ctx.db.query(models.Feedback).filter(
        models.Feedback.workspace_id == ctx.workspace_id, models.Feedback.is_duplicate.is_(False)
    )
    rows = rows.with_entities(models.Feedback.feedback_id, models.Feedback.customer_id, models.Feedback.sentiment).all()
    if not rows:
        raise ToolError("This workspace has no feedback yet. The PM must upload some first.")
    moods = {m: sum(r.sentiment == m for r in rows) for m in ("negative", "neutral", "positive")}
    themes = crud.get_themes(ctx.db, ctx.workspace_id)
    lines = [f"{len(rows)} comments from {len({r.customer_id or r.feedback_id for r in rows})} customers."]
    if not themes:
        return lines[0] + " The analysis has not been run, so there are no themes or priorities yet."
    lines.append(f"Sentiment: {moods['negative']} negative, {moods['neutral']} neutral, {moods['positive']} positive.")
    lines += [f"- {t.theme_name}: {t.unique_customer_count} customers, {t.mention_count} mentions, {round(t.negative_ratio * 100)}% negative" for t in themes[:8]]
    lines.append(f"Saved so far: {len(crud.get_prds(ctx.db, ctx.workspace_id))} PRDs, {len(crud.get_roadmap(ctx.db, ctx.workspace_id))} roadmap items.")
    return "\n".join(lines)


def search_feedback(ctx: ToolContext, query: str) -> str:
    if not (query or "").strip():
        raise ToolError("Give a search query.")
    hits = retrieve_context(ctx.workspace_id, query, top_k=6)
    if not hits:
        raise ToolError("Nothing was found.")
    return "\n".join(_quote(h["metadata"].get("feedback_id", ""), h["text"]) for h in hits)


def list_priorities(ctx: ToolContext) -> str:
    rows = ranked(ctx)
    if not rows:
        raise ToolError("Nothing is ranked yet. Use run_analysis first.")
    return "\n".join(
        f"{n}. {p.feature_name}: score {_score(p):g}, {p.unique_customer_count} customers, effort {p.implementation_effort:g}/10, PM decision: {p.pm_approved}"
        for n, p in enumerate(rows[:10], start=1)
    )


def check_conflicts(ctx: ToolContext) -> str:
    themes = [
        {"theme_name": t.theme_name, "mention_count": t.mention_count, "unique_customer_count": t.unique_customer_count}
        for t in crud.get_themes(ctx.db, ctx.workspace_id)
    ]
    metrics = [
        {"metric_name": m.metric_name, "metric_value": m.metric_value, "unit": m.unit, "related_theme": m.related_theme}
        for m in crud.get_analytics_metrics(ctx.db, ctx.workspace_id)
    ]
    alerts = detect_analytics_conflicts(themes, metrics)
    if not alerts:
        return "No conflicts were found." if metrics else "No conflicts were found, but no usage metrics have been uploaded."
    return "\n".join(f"- {a['topic']}: {a['feedback_signal']} {a['analytics_signal']}" for a in alerts)


# --- Tools that change the workspace. They reuse the API routes, so both follow the same rules. ---

def run_analysis(ctx: ToolContext) -> str:
    from backend.routes.features import run_analysis as route

    res = route(ctx.workspace_id, weights=None, current_user=ctx.user, db=ctx.db)
    return f"Analysis finished: {res['themes_count']} themes and {res['features_count']} features."


def preview_analysis(ctx: ToolContext) -> str:
    if not ctx.db.query(models.Feedback).filter(models.Feedback.workspace_id == ctx.workspace_id).first():
        raise ToolError("This workspace has no feedback yet. The PM must upload some first.")
    prds = len(crud.get_prds(ctx.db, ctx.workspace_id))
    items = len(crud.get_roadmap(ctx.db, ctx.workspace_id))
    decided = sum(p.pm_approved != "pending" or p.pm_override_score is not None for p in crud.get_priorities(ctx.db, ctx.workspace_id))
    text = "Finds themes and ranks features again."
    if prds or items or decided:
        text += f" This can remove {prds} PRDs, {items} roadmap items and {decided} of your decisions."
    return text


def write_prd(ctx: ToolContext, feature: str) -> str:
    from backend.routes.documents import create_prd
    from schemas.prd_schema import PRDGenerateIn

    prd = create_prd(ctx.workspace_id, PRDGenerateIn(feature_id=_feature(ctx, feature).feature_id), current_user=ctx.user, db=ctx.db)
    return f"Saved as a draft: {prd.title}. It has {len(prd.requirements)} requirements and {len(prd.user_stories)} user stories."


def preview_prd(ctx: ToolContext, feature: str) -> str:
    p = _feature(ctx, feature)
    text = f"Writes a PRD with user stories for '{p.feature_name}' ({p.unique_customer_count} customers) and saves it as a draft."
    if any(d.feature_id == p.feature_id for d in crud.get_prds(ctx.db, ctx.workspace_id)):
        text += " This feature already has a PRD, so you would have two."
    return text


def _plan(ctx: ToolContext) -> List[Dict]:
    keys = ("feature_id", "feature_name", "priority_score", "pm_override_score", "implementation_effort", "pm_approved", "reasoning")
    plan = propose_roadmap([{k: getattr(p, k) for k in keys} for p in crud.get_priorities(ctx.db, ctx.workspace_id)])
    if not plan:
        raise ToolError("There is nothing to plan. Use run_analysis first, or ask the PM to approve a feature.")
    return plan


def build_roadmap(ctx: ToolContext) -> str:
    from backend.routes.documents import generate_roadmap

    items = generate_roadmap(ctx.workspace_id, current_user=ctx.user, db=ctx.db)
    return "Roadmap saved:\n" + "\n".join(f"- {i.quarter}: {i.feature_title}" for i in items)


def preview_roadmap(ctx: ToolContext) -> str:
    text = "Saves this roadmap:\n" + "\n".join(f"- {i['quarter']}: {i['feature_title']}" for i in _plan(ctx))
    current = len(crud.get_roadmap(ctx.db, ctx.workspace_id))
    return text + (f"\nIt replaces the current roadmap of {current} items." if current else "")


TOOLS: Dict[str, Tool] = {
    "workspace_overview": Tool("Counts of comments, customers, sentiment and themes.", {}, workspace_overview),
    "list_priorities": Tool("Ranked features with scores, effort and the PM's decision.", {}, list_priorities),
    "search_feedback": Tool("Finds customer quotes about a topic.", {"query": "what to look for"}, search_feedback),
    "check_conflicts": Tool("Compares feedback with product usage metrics.", {}, check_conflicts),
    "run_analysis": Tool("Finds themes and ranks features. Needed only if nothing is ranked yet or the PM asks.", {}, run_analysis, preview_analysis),
    "write_prd": Tool("Writes and saves a PRD with user stories.", {"feature": "exact feature name"}, write_prd, preview_prd),
    "build_roadmap": Tool("Places features into Q1, Q2 and Q3 and saves the roadmap.", {}, build_roadmap, preview_roadmap),
}


def call(ctx: ToolContext, name: str, args: Dict, preview: bool = False) -> str:
    """Run a tool, or describe what it would do. Every expected problem becomes a ToolError."""
    tool = TOOLS.get(name)
    if tool is None:
        raise ToolError(f"There is no tool called '{name}'. Use one of: {', '.join(TOOLS)}. To finish, reply with an answer.")
    missing = [a for a in tool.args if not isinstance(args.get(a), str) or not args[a].strip()]
    if missing:
        raise ToolError(f"{name} needs: {', '.join(missing)}.")
    try:
        return (tool.preview if preview else tool.run)(ctx, **{a: args[a].strip()[:300] for a in tool.args})
    except HTTPException as exc:
        ctx.db.rollback()
        raise ToolError(str(exc.detail)) from exc
