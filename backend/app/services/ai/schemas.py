"""Validated output schemas for every structured AI feature."""
from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field, field_validator


def _clip(items: list, n: int, max_len: int = 400) -> list:
    return [str(x).strip()[:max_len] for x in items if str(x).strip()][:n]


class Improvement(BaseModel):
    section: str = Field(default="", max_length=60)
    issue: str = Field(max_length=300)
    original: str = Field(default="", max_length=600)
    suggested: str = Field(max_length=600)


class ResumeReview(BaseModel):
    summary: str = Field(max_length=600)
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    improvements: List[Improvement] = Field(default_factory=list)
    ats_suggestions: List[str] = Field(default_factory=list)

    @field_validator("strengths", "weaknesses", "ats_suggestions")
    @classmethod
    def _lists(cls, v):
        return _clip(v, 8)

    @field_validator("improvements")
    @classmethod
    def _imps(cls, v):
        return v[:8]


class MatchExplanation(BaseModel):
    headline: str = Field(max_length=240)
    why_it_fits: List[str] = Field(default_factory=list)
    gaps: List[str] = Field(default_factory=list)
    next_steps: List[str] = Field(default_factory=list)

    @field_validator("why_it_fits", "gaps", "next_steps")
    @classmethod
    def _lists(cls, v):
        return _clip(v, 6)


class Phase(BaseModel):
    title: str = Field(max_length=120)
    weeks: int = Field(ge=1, le=52)
    goals: List[str] = Field(default_factory=list)
    resources: List[str] = Field(default_factory=list)

    @field_validator("goals", "resources")
    @classmethod
    def _lists(cls, v):
        return _clip(v, 6, 240)


class SkillGapRoadmap(BaseModel):
    target_role: str = Field(max_length=120)
    phases: List[Phase] = Field(min_length=1, max_length=8)
    notes: str = Field(default="", max_length=600)


class InterviewPrep(BaseModel):
    role: str = Field(max_length=120)
    technical_questions: List[str] = Field(default_factory=list)
    behavioural_questions: List[str] = Field(default_factory=list)
    topics_to_revise: List[str] = Field(default_factory=list)
    questions_to_ask: List[str] = Field(default_factory=list)

    @field_validator("technical_questions", "behavioural_questions", "topics_to_revise", "questions_to_ask")
    @classmethod
    def _lists(cls, v):
        return _clip(v, 10)


SCHEMAS = {
    "resume_review": ResumeReview,
    "match_explanation": MatchExplanation,
    "skill_gap_roadmap": SkillGapRoadmap,
    "interview_prep": InterviewPrep,
}


def schema_hint(feature: str) -> str:
    """Compact JSON shape description included in the prompt."""
    model = SCHEMAS[feature]
    return str(model.model_json_schema())[:1800]
