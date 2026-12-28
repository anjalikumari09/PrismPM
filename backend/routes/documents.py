"""PRD generation, Roadmap planning, Conversational Assistant, and Executive Summary routes."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from agents.conversational_agent import answer_pm_question
from agents.prd_agent import generate_prd
from agents.prioritization_agent import detect_analytics_conflicts
from agents.roadmap_agent import propose_roadmap
from backend.auth import get_current_user
from backend.workspace import require_workspace_access
from database import crud, models
from database.connection import get_db
from schemas.feature_schema import RoadmapItemOut, RoadmapUpdateIn
from schemas.prd_schema import (
    ChatRequest,
    ChatResponse,
    ExecutiveSummaryOut,
    PRDGenerateIn,
    PRDOut,
    PRDUpdateIn,
    UserStoryOut,
)

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["PRDs, Roadmap & Intelligence"])


@router.post("/generate-prd", response_model=PRDOut, status_code=status.HTTP_201_CREATED)
def create_prd(
    workspace_id: str,
    payload: PRDGenerateIn,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    feat = (
        db.query(models.FeatureRequest)
        .filter(models.FeatureRequest.workspace_id == workspace_id, models.FeatureRequest.feature_id == payload.feature_id)
        .first()
    )
    if not feat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feature request not found")

    evidence_rows = crud.get_feedback_by_ids(db, workspace_id, feat.supporting_feedback_ids or [])
    evidence_dicts = [
        {
            "feedback_id": fb.feedback_id,
            "customer_id": fb.customer_id,
            "source": fb.source,
            "sentiment": fb.sentiment,
            "rating": fb.rating,
            "feedback_text": fb.feedback_text,
        }
        for fb in evidence_rows
    ]
    metrics = [
        {"metric_name": m.metric_name, "metric_value": m.metric_value, "unit": m.unit, "period": m.period}
        for m in crud.get_analytics_metrics(db, workspace_id)
    ]

    generated = generate_prd(
        feature={
            "title": feat.title,
            "description": feat.description,
            "request_count": feat.request_count,
            "unique_customer_count": feat.unique_customer_count,
        },
        evidence_feedback=evidence_dicts,
        analytics_metrics=metrics,
        target_audience=payload.target_audience or "End users & product team",
    )

    prd_obj = models.PRD(
        workspace_id=workspace_id,
        feature_id=feat.feature_id,
        title=generated.get("title", f"PRD: {feat.title}"),
        problem_statement=generated["problem_statement"],
        goals=generated.get("goals", []),
        non_goals=generated.get("non_goals", []),
        requirements=generated.get("requirements", []),
        success_metrics=generated.get("success_metrics", []),
        evidence_citations=generated.get("evidence_citations", []),
        generation_source=generated.get("generation_source", "template"),
    )
    db.add(prd_obj)
    db.flush()

    story_objs = []
    if payload.include_user_stories:
        for st in generated.get("user_stories", []):
            s_obj = models.UserStory(
                workspace_id=workspace_id,
                prd_id=prd_obj.prd_id,
                feature_id=feat.feature_id,
                persona=st.get("persona", "User"),
                user_story=st.get("user_story", ""),
                acceptance_criteria=st.get("acceptance_criteria", []),
                priority=st.get("priority", "medium"),
            )
            db.add(s_obj)
            story_objs.append(s_obj)

    db.commit()
    db.refresh(prd_obj)
    for s in story_objs:
        db.refresh(s)

    crud.log_audit(db, workspace_id, current_user.email, "prd_generated", prd_obj.title)
    return PRDOut(
        prd_id=prd_obj.prd_id,
        workspace_id=prd_obj.workspace_id,
        feature_id=prd_obj.feature_id,
        title=prd_obj.title,
        problem_statement=prd_obj.problem_statement,
        goals=prd_obj.goals,
        non_goals=prd_obj.non_goals,
        requirements=prd_obj.requirements,
        success_metrics=prd_obj.success_metrics,
        evidence_citations=prd_obj.evidence_citations,
        generation_source=prd_obj.generation_source,
        markdown_content=prd_obj.markdown_content,
        user_stories=[UserStoryOut.model_validate(s) for s in story_objs],
        status=prd_obj.status,
        created_at=prd_obj.created_at,
    )


@router.get("/prds", response_model=List[PRDOut])
def list_prds(
    workspace_id: str,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    prds = crud.get_prds(db, workspace_id)
    out = []
    for p in prds:
        stories = crud.get_user_stories_for_prd(db, workspace_id, p.prd_id)
        out.append(
            PRDOut(
                prd_id=p.prd_id,
                workspace_id=p.workspace_id,
                feature_id=p.feature_id,
                title=p.title,
                problem_statement=p.problem_statement,
                goals=p.goals,
                non_goals=p.non_goals,
                requirements=p.requirements,
                success_metrics=p.success_metrics,
                evidence_citations=p.evidence_citations,
                generation_source=getattr(p, "generation_source", "template"),
                markdown_content=getattr(p, "markdown_content", None),
                user_stories=[UserStoryOut.model_validate(s) for s in stories],
                status=p.status,
                created_at=p.created_at,
            )
        )
    return out


@router.patch("/prds/{prd_id}", response_model=PRDOut)
def update_prd(
    workspace_id: str,
    prd_id: str,
    payload: PRDUpdateIn,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    p = (
        db.query(models.PRD)
        .filter(models.PRD.workspace_id == workspace_id, models.PRD.prd_id == prd_id)
        .first()
    )
    if not p:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PRD not found")
    if payload.markdown_content is not None:
        p.markdown_content = payload.markdown_content
    if payload.status is not None:
        p.status = payload.status
    db.commit()
    db.refresh(p)
    stories = crud.get_user_stories_for_prd(db, workspace_id, p.prd_id)
    crud.log_audit(db, workspace_id, current_user.email, "prd_updated", p.title)
    return PRDOut(
        prd_id=p.prd_id,
        workspace_id=p.workspace_id,
        feature_id=p.feature_id,
        title=p.title,
        problem_statement=p.problem_statement,
        goals=p.goals,
        non_goals=p.non_goals,
        requirements=p.requirements,
        success_metrics=p.success_metrics,
        evidence_citations=p.evidence_citations,
        generation_source=getattr(p, "generation_source", "template"),
        markdown_content=getattr(p, "markdown_content", None),
        user_stories=[UserStoryOut.model_validate(s) for s in stories],
        status=p.status,
        created_at=p.created_at,
    )


@router.post("/roadmap/generate", response_model=List[RoadmapItemOut])
def generate_roadmap(
    workspace_id: str,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    priorities = crud.get_priorities(db, workspace_id)
    if not priorities:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Run analysis & prioritization first")

    p_dicts = [
        {
            "feature_id": p.feature_id,
            "feature_name": p.feature_name,
            "priority_score": p.priority_score,
            "pm_override_score": p.pm_override_score,
            "implementation_effort": p.implementation_effort,
            "pm_approved": p.pm_approved,
            "reasoning": p.reasoning,
        }
        for p in priorities
    ]
    proposed = propose_roadmap(p_dicts)

    db.query(models.RoadmapItem).filter(models.RoadmapItem.workspace_id == workspace_id).delete()
    created = []
    for item in proposed:
        r_obj = models.RoadmapItem(workspace_id=workspace_id, **item)
        db.add(r_obj)
        created.append(r_obj)
    db.commit()
    for r in created:
        db.refresh(r)
    return created


@router.get("/roadmap", response_model=List[RoadmapItemOut])
def get_roadmap(
    workspace_id: str,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    return crud.get_roadmap(db, workspace_id)


@router.patch("/roadmap/{roadmap_id}", response_model=RoadmapItemOut)
def update_roadmap_item(
    workspace_id: str,
    roadmap_id: str,
    payload: RoadmapUpdateIn,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    item = (
        db.query(models.RoadmapItem)
        .filter(models.RoadmapItem.workspace_id == workspace_id, models.RoadmapItem.roadmap_id == roadmap_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap item not found")
    if payload.quarter is not None:
        item.quarter = payload.quarter
    if payload.status is not None:
        item.status = payload.status
    if payload.order_index is not None:
        item.order_index = payload.order_index
    if payload.rationale is not None:
        item.rationale = payload.rationale
    db.commit()
    db.refresh(item)
    return item


@router.post("/chat", response_model=ChatResponse)
def chat_with_copilot(
    workspace_id: str,
    payload: ChatRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    res = answer_pm_question(db, workspace_id=workspace_id, question=payload.question, top_k=payload.top_k)
    return ChatResponse(**res)


@router.get("/executive-summary", response_model=ExecutiveSummaryOut)
def get_executive_summary(
    workspace_id: str,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    fb_rows = crud.get_feedback(db, workspace_id, include_duplicates=False, limit=2000)
    themes = crud.get_themes(db, workspace_id)
    priorities = crud.get_priorities(db, workspace_id)
    metrics = crud.get_analytics_metrics(db, workspace_id)

    unique_customers = len({f.customer_id or f.feedback_id for f in fb_rows})
    sentiment_breakdown = {
        "positive": sum(1 for f in fb_rows if f.sentiment == "positive"),
        "negative": sum(1 for f in fb_rows if f.sentiment == "negative"),
        "neutral": sum(1 for f in fb_rows if f.sentiment == "neutral"),
    }
    top_themes = [
        {"theme_name": t.theme_name, "unique_customers": t.unique_customer_count, "mentions": t.mention_count, "negative_ratio": t.negative_ratio}
        for t in themes[:5]
    ]
    top_priorities = [
        {
            "feature_name": p.feature_name,
            "score": p.pm_override_score if p.pm_override_score is not None else p.priority_score,
            "pm_approved": p.pm_approved,
        }
        for p in priorities[:5]
    ]
    conflicts = detect_analytics_conflicts(
        [{"theme_name": t.theme_name, "mention_count": t.mention_count, "unique_customer_count": t.unique_customer_count} for t in themes],
        [{"metric_name": m.metric_name, "metric_value": m.metric_value, "unit": m.unit, "related_theme": m.related_theme} for m in metrics],
    )

    md_lines = [
        "# PrismPM Executive Summary",
        f"- **Feedback Analyzed:** {len(fb_rows)} items from **{unique_customers}** unique customers",
        f"- **Sentiment:** {sentiment_breakdown['negative']} Negative | {sentiment_breakdown['neutral']} Neutral | {sentiment_breakdown['positive']} Positive",
        "\n## Top Customer Pain Points & Themes",
    ]
    for t in top_themes:
        md_lines.append(f"- **{t['theme_name']}**: {t['unique_customers']} unique customers ({t['mentions']} mentions, {int(t['negative_ratio']*100)}% negative)")
    md_lines.append("\n## Top Prioritized Opportunities")
    for p in top_priorities:
        md_lines.append(f"- **{p['feature_name']}** — Score: `{p['score']}` (Status: {p['pm_approved']})")
    if conflicts:
        md_lines.append("\n## Feedback vs. Analytics Signals")
        for c in conflicts:
            md_lines.append(f"- **[{c['severity'].upper()}] {c['topic']}**: {c['recommendation']}")

    return ExecutiveSummaryOut(
        workspace_id=workspace_id,
        total_feedback=len(fb_rows),
        unique_customers=unique_customers,
        sentiment_breakdown=sentiment_breakdown,
        top_themes=top_themes,
        top_priorities=top_priorities,
        conflict_alerts=conflicts,
        summary_markdown="\n".join(md_lines),
    )
