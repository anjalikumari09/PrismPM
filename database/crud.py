"""Workspace-scoped CRUD operations for PrismPM."""

from typing import Dict, List, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session
from database import models


def log_audit(db: Session, workspace_id: Optional[str], actor: str, action: str, details: str = "") -> None:
    entry = models.AuditLog(
        workspace_id=workspace_id,
        actor=actor,
        action=action,
        details=details,
    )
    db.add(entry)
    db.commit()


# --- Users & Workspaces ---

def get_user_by_email(db: Session, email: str) -> Optional[models.User]:
    return db.query(models.User).filter(models.User.email == email.lower().strip()).first()


def create_user(db: Session, name: str, email: str, password_hash: str) -> models.User:
    user = models.User(name=name.strip(), email=email.lower().strip(), password_hash=password_hash)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def create_workspace(db: Session, owner_id: str, workspace_name: str, description: Optional[str] = None) -> models.Workspace:
    ws = models.Workspace(owner_id=owner_id, workspace_name=workspace_name.strip(), description=description)
    db.add(ws)
    db.commit()
    db.refresh(ws)
    return ws


def get_user_workspaces(db: Session, owner_id: str) -> List[models.Workspace]:
    return db.query(models.Workspace).filter(models.Workspace.owner_id == owner_id).order_by(models.Workspace.created_at.desc()).all()


def get_workspace_for_user(db: Session, workspace_id: str, owner_id: str) -> Optional[models.Workspace]:
    return (
        db.query(models.Workspace)
        .filter(models.Workspace.workspace_id == workspace_id, models.Workspace.owner_id == owner_id)
        .first()
    )


# --- Feedback ---

def save_feedback_batch(db: Session, workspace_id: str, records: List[Dict]) -> List[models.Feedback]:
    created = []
    for rec in records:
        fb = models.Feedback(
            workspace_id=workspace_id,
            customer_id=rec.get("customer_id"),
            feedback_text=rec["feedback_text"],
            cleaned_text=rec.get("cleaned_text"),
            source=rec.get("source", "upload"),
            rating=rec.get("rating"),
            pii_redacted=rec.get("pii_redacted", False),
            is_duplicate=rec.get("is_duplicate", False),
        )
        if rec.get("created_at"):
            fb.created_at = rec["created_at"]
        db.add(fb)
        created.append(fb)
    db.commit()
    for fb in created:
        db.refresh(fb)
    return created


def get_feedback(
    db: Session,
    workspace_id: str,
    include_duplicates: bool = False,
    limit: Optional[int] = None,
    offset: int = 0,
) -> List[models.Feedback]:
    q = db.query(models.Feedback).filter(models.Feedback.workspace_id == workspace_id)
    if not include_duplicates:
        q = q.filter(models.Feedback.is_duplicate == False)  # noqa: E712
    q = q.order_by(models.Feedback.created_at.desc()).offset(offset)
    if limit is not None:
        q = q.limit(limit)
    return q.all()


def get_feedback_stats(db: Session, workspace_id: str) -> Dict:
    """Compute exact feedback & sentiment totals in SQL over ALL non-duplicate rows."""
    base = db.query(models.Feedback).filter(
        models.Feedback.workspace_id == workspace_id,
        models.Feedback.is_duplicate == False,  # noqa: E712
    )
    total_feedback = base.count()
    unique_customers = (
        db.query(func.count(func.distinct(func.coalesce(models.Feedback.customer_id, models.Feedback.feedback_id))))
        .filter(
            models.Feedback.workspace_id == workspace_id,
            models.Feedback.is_duplicate == False,  # noqa: E712
        )
        .scalar()
        or 0
    )
    rows = (
        db.query(models.Feedback.sentiment, func.count(models.Feedback.feedback_id))
        .filter(
            models.Feedback.workspace_id == workspace_id,
            models.Feedback.is_duplicate == False,  # noqa: E712
        )
        .group_by(models.Feedback.sentiment)
        .all()
    )
    counts = {(sent or "neutral"): cnt for sent, cnt in rows}
    return {
        "total_feedback": total_feedback,
        "unique_customers": unique_customers,
        "positive_count": counts.get("positive", 0),
        "negative_count": counts.get("negative", 0),
        "neutral_count": counts.get("neutral", 0),
    }


def get_feedback_by_ids(db: Session, workspace_id: str, feedback_ids: List[str]) -> List[models.Feedback]:
    if not feedback_ids:
        return []
    return (
        db.query(models.Feedback)
        .filter(models.Feedback.workspace_id == workspace_id, models.Feedback.feedback_id.in_(feedback_ids))
        .all()
    )


# --- Analytics ---

def save_analytics_metrics(db: Session, workspace_id: str, metrics: List[Dict]) -> List[models.AnalyticsMetric]:
    items = []
    for m in metrics:
        obj = models.AnalyticsMetric(
            workspace_id=workspace_id,
            metric_name=m["metric_name"],
            metric_value=float(m["metric_value"]),
            unit=m.get("unit"),
            segment=m.get("segment"),
            period=m.get("period"),
            related_theme=m.get("related_theme"),
        )
        db.add(obj)
        items.append(obj)
    db.commit()
    for obj in items:
        db.refresh(obj)
    return items


def get_analytics_metrics(db: Session, workspace_id: str) -> List[models.AnalyticsMetric]:
    return db.query(models.AnalyticsMetric).filter(models.AnalyticsMetric.workspace_id == workspace_id).all()


# --- Themes, Features, Priorities, PRDs, Roadmap ---

def get_themes(db: Session, workspace_id: str) -> List[models.Theme]:
    return (
        db.query(models.Theme)
        .filter(models.Theme.workspace_id == workspace_id)
        .order_by(models.Theme.unique_customer_count.desc(), models.Theme.mention_count.desc())
        .all()
    )


def get_features(db: Session, workspace_id: str) -> List[models.FeatureRequest]:
    return (
        db.query(models.FeatureRequest)
        .filter(models.FeatureRequest.workspace_id == workspace_id)
        .order_by(models.FeatureRequest.unique_customer_count.desc(), models.FeatureRequest.request_count.desc())
        .all()
    )


def get_priorities(db: Session, workspace_id: str) -> List[models.Priority]:
    effective_score = func.coalesce(models.Priority.pm_override_score, models.Priority.priority_score)
    return (
        db.query(models.Priority)
        .filter(models.Priority.workspace_id == workspace_id)
        .order_by(effective_score.desc(), models.Priority.priority_score.desc())
        .all()
    )


def get_prds(db: Session, workspace_id: str) -> List[models.PRD]:
    return db.query(models.PRD).filter(models.PRD.workspace_id == workspace_id).order_by(models.PRD.created_at.desc()).all()


def get_user_stories_for_prd(db: Session, workspace_id: str, prd_id: str) -> List[models.UserStory]:
    return (
        db.query(models.UserStory)
        .filter(models.UserStory.workspace_id == workspace_id, models.UserStory.prd_id == prd_id)
        .all()
    )


def delete_prd(db: Session, workspace_id: str, prd_id: str) -> bool:
    """Delete a PRD and its associated user stories atomically."""
    prd = (
        db.query(models.PRD)
        .filter(models.PRD.workspace_id == workspace_id, models.PRD.prd_id == prd_id)
        .first()
    )
    if not prd:
        return False
    db.query(models.UserStory).filter(
        models.UserStory.workspace_id == workspace_id,
        models.UserStory.prd_id == prd_id,
    ).delete(synchronize_session=False)
    db.delete(prd)
    db.commit()
    return True


def get_roadmap(db: Session, workspace_id: str) -> List[models.RoadmapItem]:
    return (
        db.query(models.RoadmapItem)
        .filter(models.RoadmapItem.workspace_id == workspace_id)
        .order_by(models.RoadmapItem.order_index.asc())
        .all()
    )
