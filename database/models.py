"""SQLAlchemy ORM models for PrismPM."""

import uuid
from datetime import datetime
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from database.connection import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    user_id = Column(String(36), primary_key=True, default=_uuid)
    name = Column(String(120), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    workspaces = relationship("Workspace", back_populates="owner", cascade="all, delete-orphan")


class Workspace(Base):
    __tablename__ = "workspaces"

    workspace_id = Column(String(36), primary_key=True, default=_uuid)
    workspace_name = Column(String(120), nullable=False)
    description = Column(Text, nullable=True)
    owner_id = Column(String(36), ForeignKey("users.user_id"), nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    owner = relationship("User", back_populates="workspaces")


class Feedback(Base):
    __tablename__ = "feedback"

    feedback_id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.workspace_id"), nullable=False, index=True)
    customer_id = Column(String(120), nullable=True, index=True)
    feedback_text = Column(Text, nullable=False)
    cleaned_text = Column(Text, nullable=True)
    source = Column(String(80), nullable=False, default="manual")
    rating = Column(Integer, nullable=True)
    sentiment = Column(String(32), nullable=True)  # positive, negative, neutral
    sentiment_score = Column(Float, nullable=True)
    theme_id = Column(String(36), ForeignKey("themes.theme_id"), nullable=True, index=True)
    feature_id = Column(String(36), ForeignKey("feature_requests.feature_id"), nullable=True, index=True)
    pii_redacted = Column(Boolean, default=False, nullable=False)
    is_duplicate = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    ticket_id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.workspace_id"), nullable=False, index=True)
    customer_id = Column(String(120), nullable=True)
    issue = Column(Text, nullable=False)
    severity = Column(String(32), nullable=False, default="medium")
    status = Column(String(32), nullable=False, default="open")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class AnalyticsMetric(Base):
    __tablename__ = "analytics_metrics"

    metric_id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.workspace_id"), nullable=False, index=True)
    metric_name = Column(String(120), nullable=False)
    metric_value = Column(Float, nullable=False)
    unit = Column(String(40), nullable=True)
    segment = Column(String(80), nullable=True)
    period = Column(String(40), nullable=True)
    related_theme = Column(String(120), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class Theme(Base):
    __tablename__ = "themes"

    theme_id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.workspace_id"), nullable=False, index=True)
    theme_name = Column(String(160), nullable=False)
    description = Column(Text, nullable=True)
    pain_point_summary = Column(Text, nullable=True)
    mention_count = Column(Integer, default=0, nullable=False)
    unique_customer_count = Column(Integer, default=0, nullable=False)
    negative_ratio = Column(Float, default=0.0, nullable=False)
    supporting_feedback_ids = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class FeatureRequest(Base):
    __tablename__ = "feature_requests"

    feature_id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.workspace_id"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    request_count = Column(Integer, default=1, nullable=False)
    unique_customer_count = Column(Integer, default=1, nullable=False)
    theme_id = Column(String(36), ForeignKey("themes.theme_id"), nullable=True)
    supporting_feedback_ids = Column(JSON, default=list, nullable=False)
    status = Column(String(32), default="proposed", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class Priority(Base):
    __tablename__ = "priorities"

    priority_id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.workspace_id"), nullable=False, index=True)
    feature_id = Column(String(36), ForeignKey("feature_requests.feature_id"), nullable=False, index=True)
    feature_name = Column(String(200), nullable=False)
    request_count = Column(Integer, default=1, nullable=False)
    unique_customer_count = Column(Integer, default=1, nullable=False)
    customer_impact = Column(Float, nullable=False)
    business_value = Column(Float, nullable=False)
    implementation_effort = Column(Float, nullable=False)
    priority_score = Column(Float, nullable=False)
    reasoning = Column(Text, nullable=False)
    pm_override_score = Column(Float, nullable=True)
    pm_approved = Column(String(32), default="pending", nullable=False)
    pm_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class PRD(Base):
    __tablename__ = "prds"

    prd_id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.workspace_id"), nullable=False, index=True)
    feature_id = Column(String(36), ForeignKey("feature_requests.feature_id"), nullable=False, index=True)
    title = Column(String(240), nullable=False)
    problem_statement = Column(Text, nullable=False)
    goals = Column(JSON, default=list, nullable=False)
    non_goals = Column(JSON, default=list, nullable=False)
    requirements = Column(JSON, default=list, nullable=False)
    success_metrics = Column(JSON, default=list, nullable=False)
    evidence_citations = Column(JSON, default=list, nullable=False)
    status = Column(String(32), default="draft", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class UserStory(Base):
    __tablename__ = "user_stories"

    story_id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.workspace_id"), nullable=False, index=True)
    prd_id = Column(String(36), ForeignKey("prds.prd_id"), nullable=False, index=True)
    feature_id = Column(String(36), ForeignKey("feature_requests.feature_id"), nullable=False)
    persona = Column(String(120), nullable=False)
    user_story = Column(Text, nullable=False)
    acceptance_criteria = Column(JSON, default=list, nullable=False)
    priority = Column(String(32), default="medium", nullable=False)


class RoadmapItem(Base):
    __tablename__ = "roadmap_items"

    roadmap_id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.workspace_id"), nullable=False, index=True)
    feature_id = Column(String(36), ForeignKey("feature_requests.feature_id"), nullable=False)
    feature_title = Column(String(200), nullable=False)
    quarter = Column(String(40), nullable=False)
    priority_score = Column(Float, nullable=False)
    effort_estimate = Column(Float, nullable=False)
    status = Column(String(32), default="planned", nullable=False)
    rationale = Column(Text, nullable=False)
    order_index = Column(Integer, default=0, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    log_id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.workspace_id"), nullable=True, index=True)
    actor = Column(String(120), nullable=False)
    action = Column(String(120), nullable=False)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class AgentRun(Base):
    __tablename__ = "agent_runs"

    run_id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.workspace_id"), nullable=False, index=True)
    created_by = Column(String(255), nullable=False)
    goal = Column(Text, nullable=False)
    status = Column(String(32), default="running", nullable=False)  # running, working, awaiting_approval, done, stopped
    resume_status = Column(String(32), nullable=True)  # what the run was doing before "working"
    steps = Column(JSON, default=list, nullable=False)
    pending = Column(JSON, nullable=True)
    answer = Column(Text, nullable=True)
    warnings = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, nullable=False)
