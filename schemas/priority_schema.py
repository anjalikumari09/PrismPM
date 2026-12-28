"""Prioritization and scoring framework schemas."""

from typing import Literal, Optional
from pydantic import BaseModel, Field


class ScoringWeights(BaseModel):
    framework: str = "RICE_WEIGHTED"  # RICE_WEIGHTED or IMPACT_VALUE_EFFORT
    impact_weight: float = Field(default=0.45, ge=0.0, le=1.0)
    business_value_weight: float = Field(default=0.35, ge=0.0, le=1.0)
    effort_penalty_weight: float = Field(default=0.20, ge=0.0, le=1.0)
    vocal_customer_cap: bool = True  # Cap mentions per unique customer to prevent loud-customer bias


class FeaturePrioritySchema(BaseModel):
    feature_id: str
    feature_name: str
    request_count: int = 1
    unique_customer_count: int = 1
    customer_impact: float
    business_value: float
    implementation_effort: float
    priority_score: float
    reasoning: str
    pm_override_score: Optional[float] = None
    pm_approved: str = "pending"  # pending, approved, rejected
    pm_notes: Optional[str] = None

    class Config:
        from_attributes = True


class PriorityOverrideIn(BaseModel):
    pm_override_score: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    customer_impact: Optional[float] = Field(default=None, ge=1.0, le=10.0)
    business_value: Optional[float] = Field(default=None, ge=1.0, le=10.0)
    implementation_effort: Optional[float] = Field(default=None, ge=1.0, le=10.0)
    pm_approved: Optional[Literal["pending", "approved", "rejected"]] = None
    pm_notes: Optional[str] = None
