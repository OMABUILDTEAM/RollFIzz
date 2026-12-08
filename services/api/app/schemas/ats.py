from typing import Any

from pydantic import BaseModel, Field


class Finding(BaseModel):
    code: str
    severity: str
    message: str


class Readability(BaseModel):
    word_count: int
    bullet_count: int
    metric_count: int
    action_verbs: list[str] = Field(default_factory=list)
    weak_phrases: list[str] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    score: int


class Sections(BaseModel):
    present: dict[str, bool]
    missing: list[str] = Field(default_factory=list)
    count: int
    score: int


class JdMatch(BaseModel):
    provided: bool
    score: int | None = None
    matched: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    coverage: float | None = None


class ScanPayload(BaseModel):
    readability: dict[str, Any]
    sections: dict[str, Any]
    jd_match: dict[str, Any]
    estimated_score: int
