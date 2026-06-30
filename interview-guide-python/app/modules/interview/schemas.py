"""Interview module Pydantic schemas — matching frontend TypeScript types."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class FollowUpQuestion(BaseModel):
    question: str
    expectedPoints: list[str] = Field(default_factory=list)


class InterviewQuestionDTO(BaseModel):
    questionIndex: int
    question: str
    type: str
    category: str
    topicSummary: str = ""
    userAnswer: Optional[str] = None
    score: Optional[int] = None
    feedback: Optional[str] = None
    isFollowUp: bool = False
    parentQuestionIndex: Optional[int] = None


class CreateSessionRequest(BaseModel):
    skillId: str = Field(default="general")
    difficulty: str = Field(default="MEDIUM")
    resumeId: Optional[int] = None
    totalQuestions: int = Field(default=10, ge=3, le=30)
    llmProvider: Optional[str] = None


class InterviewSessionDTO(BaseModel):
    sessionId: str
    resumeText: Optional[str] = None
    totalQuestions: int
    currentQuestionIndex: int
    questions: list[InterviewQuestionDTO] = Field(default_factory=list)
    status: str = "CREATED"

    model_config = {"from_attributes": True}


class SubmitAnswerRequest(BaseModel):
    sessionId: str
    questionIndex: int
    answer: str


class SubmitAnswerResponse(BaseModel):
    hasNextQuestion: bool
    nextQuestion: Optional[InterviewQuestionDTO] = None
    currentIndex: int
    totalQuestions: int


class InterviewReportDTO(BaseModel):
    sessionId: str
    totalQuestions: int
    overallScore: int
    categoryScores: dict[str, int] = Field(default_factory=dict)
    questionDetails: list[dict] = Field(default_factory=list)
    overallFeedback: str
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    referenceAnswers: list[dict] = Field(default_factory=list)
