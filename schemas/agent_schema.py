"""PM agent run schemas."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class AgentRunIn(BaseModel):
    goal: str = Field(..., min_length=3, max_length=500)


class AgentDecisionIn(BaseModel):
    approved: bool
    note: Optional[str] = Field(default=None, max_length=300)


class AgentStepOut(BaseModel):
    n: int
    tool: str
    args: dict = {}
    why: str = ""
    by: str  # llm, rules, pm
    result: str
    ok: bool
    ms: int = 0
    in_chars: int = 0
    out_chars: int = 0


class AgentPendingOut(BaseModel):
    tool: str
    args: dict = {}
    why: str = ""
    preview: str


class AgentRunOut(BaseModel):
    run_id: str
    workspace_id: str
    goal: str
    status: str
    steps: List[AgentStepOut] = []
    pending: Optional[AgentPendingOut] = None
    answer: Optional[str] = None
    warnings: List[str] = []
    created_at: datetime

    class Config:
        from_attributes = True
