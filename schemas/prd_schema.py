"""PRD, User Story, Conversational Assistant, and Executive Summary schemas."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel


class UserStoryOut(BaseModel):
    story_id: str
    prd_id: str
    feature_id: str
    persona: str
    user_story: str
    acceptance_criteria: List[str] = []
    priority: str = "medium"

    class Config:
        from_attributes = True


class PRDGenerateIn(BaseModel):
    feature_id: str
    target_audience: Optional[str] = "End users & product team"
    include_user_stories: bool = True


class PRDOut(BaseModel):
    prd_id: str
    workspace_id: str
    feature_id: str
    title: str
    problem_statement: str
    goals: List[str] = []
    non_goals: List[str] = []
    requirements: List[str] = []
    success_metrics: List[str] = []
    evidence_citations: List[str] = []
    generation_source: str = "template"
    markdown_content: Optional[str] = None
    user_stories: List[UserStoryOut] = []
    status: str = "draft"
    created_at: datetime

    class Config:
        from_attributes = True


class PRDUpdateIn(BaseModel):
    markdown_content: Optional[str] = None
    status: Optional[str] = None


class ChatRequest(BaseModel):
    question: str
    top_k: int = 6


class ChatCitation(BaseModel):
    feedback_id: str
    source: str
    customer_id: Optional[str] = None
    excerpt: str
    relevance_score: float


class ChatResponse(BaseModel):
    answer: str
    citations: List[ChatCitation] = []
    structured_stats: dict = {}


class ExecutiveSummaryOut(BaseModel):
    workspace_id: str
    total_feedback: int
    unique_customers: int
    sentiment_breakdown: dict
    top_themes: List[dict]
    top_priorities: List[dict]
    conflict_alerts: List[dict]
    summary_markdown: str
