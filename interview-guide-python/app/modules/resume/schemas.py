"""Resume module Pydantic schemas — matching frontend TypeScript types."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ScoreDetail(BaseModel):
    contentScore: int = Field(ge=0, le=25)
    structureScore: int = Field(ge=0, le=20)
    skillMatchScore: int = Field(ge=0, le=25)
    expressionScore: int = Field(ge=0, le=15)
    projectScore: int = Field(ge=0, le=15)


class Suggestion(BaseModel):
    category: str
    priority: str
    issue: str
    recommendation: str


class ResumeAnalysisResponse(BaseModel):
    overallScore: int
    scoreDetail: ScoreDetail
    summary: str
    strengths: list[str]
    suggestions: list[Suggestion]
    originalText: str


class StorageInfo(BaseModel):
    fileKey: str
    fileUrl: str
    resumeId: Optional[int] = None


class UploadResponse(BaseModel):
    analysis: Optional[ResumeAnalysisResponse] = None
    storage: StorageInfo
    duplicate: bool = False
    message: Optional[str] = None


class ResumeListItem(BaseModel):
    id: int
    filename: str
    fileSize: int
    uploadedAt: Optional[datetime] = None
    accessCount: int = 0
    latestScore: Optional[int] = None
    lastAnalyzedAt: Optional[datetime] = None
    interviewCount: int = 0
    analyzeStatus: Optional[str] = None
    analyzeError: Optional[str] = None
    storageUrl: Optional[str] = None

    model_config = {"from_attributes": True}


class AnalysisItem(BaseModel):
    id: int
    overallScore: int
    contentScore: int
    structureScore: int
    skillMatchScore: int
    expressionScore: int
    projectScore: int
    summary: str
    analyzedAt: Optional[datetime] = None
    strengths: list[str] = Field(default_factory=list)
    suggestions: list[dict] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class InterviewItem(BaseModel):
    id: int
    sessionId: str
    totalQuestions: int
    status: str
    evaluateStatus: Optional[str] = None
    evaluateError: Optional[str] = None
    overallScore: Optional[int] = None
    overallFeedback: Optional[str] = None
    createdAt: Optional[datetime] = None
    completedAt: Optional[datetime] = None
    questions: list[dict] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    referenceAnswers: list[dict] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class ResumeStats(BaseModel):
    totalCount: int = 0
    totalQuestionCount: int = 0
    totalAccessCount: int = 0
    completedCount: int = 0
    processingCount: int = 0


class ResumeDetail(BaseModel):
    id: int
    filename: str
    fileSize: int
    contentType: str
    storageUrl: Optional[str] = None
    uploadedAt: Optional[datetime] = None
    accessCount: int = 0
    resumeText: str
    analyzeStatus: Optional[str] = None
    analyzeError: Optional[str] = None
    analyses: list[AnalysisItem] = Field(default_factory=list)
    interviews: list[InterviewItem] = Field(default_factory=list)

    model_config = {"from_attributes": True}
