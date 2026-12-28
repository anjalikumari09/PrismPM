"""Analysis, Themes, Feature Aggregation, Prioritization, and Conflict Detection routes."""

from typing import List, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.orm import Session

from agents.prioritization_agent import detect_analytics_conflicts
from backend.auth import get_current_user
from backend.workspace import require_workspace_access
from database import crud, models
from database.connection import get_db
from orchestration.graph import run_analysis_workflow
from schemas.analytics_schema import ConflictAlert
from schemas.feature_schema import FeatureRequestOut
from schemas.feedback_schema import ThemeOut
from schemas.priority_schema import FeaturePrioritySchema, PriorityOverrideIn, ScoringWeights

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["Analysis & Prioritization"])


@router.post("/analyze")
def run_analysis(
    workspace_id: str,
    weights: Optional[ScoringWeights] = Body(default=None),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    fb_rows = crud.get_feedback(db, workspace_id=workspace_id, include_duplicates=False, limit=2000)
    if not fb_rows:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No feedback in workspace to analyze")

    metric_rows = crud.get_analytics_metrics(db, workspace_id=workspace_id)
    fb_dicts = [
        {
            "feedback_id": f.feedback_id,
            "customer_id": f.customer_id,
            "feedback_text": f.feedback_text,
            "rating": f.rating,
            "source": f.source,
            "is_duplicate": f.is_duplicate,
        }
        for f in fb_rows
    ]
    metric_dicts = [
        {
            "metric_name": m.metric_name,
            "metric_value": m.metric_value,
            "unit": m.unit,
            "related_theme": m.related_theme,
        }
        for m in metric_rows
    ]

    result = run_analysis_workflow(
        {
            "workspace_id": workspace_id,
            "feedback_items": fb_dicts,
            "analytics_metrics": metric_dicts,
            "scoring_weights": (weights or ScoringWeights()).model_dump(),
        }
    )

    # Index existing features, priorities, themes, and PRDs so PM decisions & PRDs are preserved
    old_themes = {t.theme_id: t.theme_name for t in crud.get_themes(db, workspace_id)}
    existing_features = crud.get_features(db, workspace_id)
    feat_by_title = {f.title.strip().lower(): f for f in existing_features}
    feat_by_theme = {}
    for f in existing_features:
        t_name = old_themes.get(f.theme_id)
        if t_name:
            feat_by_theme[t_name.strip().lower()] = f

    existing_priorities = {p.feature_id: p for p in crud.get_priorities(db, workspace_id)}
    prd_feature_ids = {p.feature_id for p in crud.get_prds(db, workspace_id)}

    # Clear theme links and regenerate themes cleanly
    db.query(models.Feedback).filter(models.Feedback.workspace_id == workspace_id).update(
        {"theme_id": None, "feature_id": None}
    )
    db.query(models.Theme).filter(models.Theme.workspace_id == workspace_id).delete()
    db.flush()

    # Update feedback sentiments
    sent_map = {item["feedback_id"]: (item["sentiment"], item["sentiment_score"]) for item in result.get("feedback_items", [])}
    for fb in fb_rows:
        if fb.feedback_id in sent_map:
            fb.sentiment, fb.sentiment_score = sent_map[fb.feedback_id]

    # Persist themes
    theme_id_by_name = {}
    for t in result.get("themes", []):
        theme_obj = models.Theme(
            workspace_id=workspace_id,
            theme_name=t["theme_name"],
            description=t.get("description"),
            pain_point_summary=t.get("pain_point_summary"),
            mention_count=t["mention_count"],
            unique_customer_count=t["unique_customer_count"],
            negative_ratio=t["negative_ratio"],
            supporting_feedback_ids=t["supporting_feedback_ids"],
        )
        db.add(theme_obj)
        db.flush()
        theme_id_by_name[t["theme_name"]] = theme_obj.theme_id
        db.query(models.Feedback).filter(
            models.Feedback.workspace_id == workspace_id,
            models.Feedback.feedback_id.in_(t["supporting_feedback_ids"]),
        ).update({"theme_id": theme_obj.theme_id}, synchronize_session=False)

    # Upsert features in place (preserving feature_id, status, PRDs & PM decisions)
    feature_id_by_title = {}
    matched_feature_ids = set()
    for feat in result.get("features", []):
        title_key = feat["title"].strip().lower()
        theme_key = (feat.get("theme_name") or "").strip().lower()
        feat_obj = feat_by_title.get(title_key) or feat_by_theme.get(theme_key)
        if feat_obj and feat_obj.feature_id in matched_feature_ids:
            feat_obj = None

        if feat_obj:
            feat_obj.title = feat["title"]
            feat_obj.description = feat["description"]
            feat_obj.request_count = feat["request_count"]
            feat_obj.unique_customer_count = feat["unique_customer_count"]
            feat_obj.theme_id = theme_id_by_name.get(feat.get("theme_name"))
            feat_obj.supporting_feedback_ids = feat["supporting_feedback_ids"]
        else:
            feat_obj = models.FeatureRequest(
                workspace_id=workspace_id,
                title=feat["title"],
                description=feat["description"],
                request_count=feat["request_count"],
                unique_customer_count=feat["unique_customer_count"],
                theme_id=theme_id_by_name.get(feat.get("theme_name")),
                supporting_feedback_ids=feat["supporting_feedback_ids"],
            )
            db.add(feat_obj)
            db.flush()

        matched_feature_ids.add(feat_obj.feature_id)
        feature_id_by_title[feat["title"]] = feat_obj.feature_id
        db.query(models.Feedback).filter(
            models.Feedback.workspace_id == workspace_id,
            models.Feedback.feedback_id.in_(feat["supporting_feedback_ids"]),
        ).update({"feature_id": feat_obj.feature_id}, synchronize_session=False)

    # Upsert priorities in place (preserving pm_override_score, pm_approved, pm_notes)
    for p in result.get("priorities", []):
        fid = feature_id_by_title.get(p["title"])
        if not fid:
            continue
        p_obj = existing_priorities.get(fid)
        if p_obj:
            p_obj.feature_name = p["title"]
            p_obj.request_count = p["request_count"]
            p_obj.unique_customer_count = p["unique_customer_count"]
            p_obj.customer_impact = p["customer_impact"]
            p_obj.business_value = p["business_value"]
            p_obj.implementation_effort = p["implementation_effort"]
            p_obj.priority_score = p["priority_score"]
            p_obj.reasoning = p["reasoning"]
        else:
            p_obj = models.Priority(
                workspace_id=workspace_id,
                feature_id=fid,
                feature_name=p["title"],
                request_count=p["request_count"],
                unique_customer_count=p["unique_customer_count"],
                customer_impact=p["customer_impact"],
                business_value=p["business_value"],
                implementation_effort=p["implementation_effort"],
                priority_score=p["priority_score"],
                reasoning=p["reasoning"],
            )
            db.add(p_obj)

    # Only remove unmatched old features if they have no PRDs and no PM review decisions
    for old_f in existing_features:
        if old_f.feature_id in matched_feature_ids:
            continue
        old_p = existing_priorities.get(old_f.feature_id)
        has_pm_decision = bool(
            old_p
            and (
                old_p.pm_approved != "pending"
                or old_p.pm_override_score is not None
                or (old_p.pm_notes or "").strip()
            )
        )
        if old_f.feature_id in prd_feature_ids or has_pm_decision:
            old_f.theme_id = None
            continue
        db.query(models.RoadmapItem).filter(
            models.RoadmapItem.workspace_id == workspace_id,
            models.RoadmapItem.feature_id == old_f.feature_id,
        ).delete()
        if old_p:
            db.delete(old_p)
        db.delete(old_f)

    db.commit()
    crud.log_audit(db, workspace_id, current_user.email, "analysis_completed", f"{len(theme_id_by_name)} themes, {len(feature_id_by_title)} features")

    return {
        "status": result.get("status", "awaiting_pm_review"),
        "themes_count": len(theme_id_by_name),
        "features_count": len(feature_id_by_title),
        "conflict_alerts": result.get("conflict_alerts", []),
    }


@router.get("/themes", response_model=List[ThemeOut])
def list_themes(
    workspace_id: str,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    return crud.get_themes(db, workspace_id=workspace_id)


@router.get("/features", response_model=List[FeatureRequestOut])
def list_features(
    workspace_id: str,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    return crud.get_features(db, workspace_id=workspace_id)


@router.get("/priorities", response_model=List[FeaturePrioritySchema])
def list_priorities(
    workspace_id: str,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    return crud.get_priorities(db, workspace_id=workspace_id)


@router.patch("/priorities/{feature_id}", response_model=FeaturePrioritySchema)
def override_priority(
    workspace_id: str,
    feature_id: str,
    payload: PriorityOverrideIn,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    p = (
        db.query(models.Priority)
        .filter(models.Priority.workspace_id == workspace_id, models.Priority.feature_id == feature_id)
        .first()
    )
    if not p:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Priority record not found")

    if payload.customer_impact is not None:
        p.customer_impact = payload.customer_impact
    if payload.business_value is not None:
        p.business_value = payload.business_value
    if payload.implementation_effort is not None:
        p.implementation_effort = payload.implementation_effort
    if payload.pm_override_score is not None:
        p.pm_override_score = payload.pm_override_score
    if payload.pm_approved is not None:
        p.pm_approved = payload.pm_approved
        feat = db.query(models.FeatureRequest).filter(models.FeatureRequest.feature_id == feature_id).first()
        if feat:
            feat.status = payload.pm_approved
    if payload.pm_notes is not None:
        p.pm_notes = payload.pm_notes

    db.commit()
    db.refresh(p)
    crud.log_audit(db, workspace_id, current_user.email, "priority_pm_override", f"feature={feature_id} approved={p.pm_approved}")
    return p


@router.get("/conflicts", response_model=List[ConflictAlert])
def list_conflicts(
    workspace_id: str,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    themes = [
        {
            "theme_name": t.theme_name,
            "mention_count": t.mention_count,
            "unique_customer_count": t.unique_customer_count,
        }
        for t in crud.get_themes(db, workspace_id)
    ]
    metrics = [
        {
            "metric_name": m.metric_name,
            "metric_value": m.metric_value,
            "unit": m.unit,
            "related_theme": m.related_theme,
        }
        for m in crud.get_analytics_metrics(db, workspace_id)
    ]
    return detect_analytics_conflicts(themes, metrics)
