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

    model_config = {"extra": "ignore"}


class CreateSessionRequest(BaseModel):
    """创建面试会话请求，支持前端 camelCase 字段。"""
    skillId: str = Field(default="general")
    difficulty: str = Field(default="MEDIUM")
    resumeId: Optional[int] = None
    totalQuestions: int = Field(default=10, ge=3, le=30, validation_alias="questionCount")
    llmProvider: Optional[str] = None
    # 前端额外字段，接受但不使用
    resumeText: Optional[str] = None
    forceCreate: Optional[bool] = None
    customCategories: Optional[str] = None
    jdText: Optional[str] = None

    model_config = {"populate_by_name": True, "extra": "ignore"}


class InterviewSessionDTO(BaseModel):
    """会话列表/详情响应，与前端 TextSessionMeta 对齐。"""
    sessionId: str
    skillId: Optional[str] = None
    difficulty: Optional[str] = None
    resumeId: Optional[int] = None
    totalQuestions: int
    currentQuestionIndex: int = 0
    status: str = "CREATED"
    evaluateStatus: Optional[str] = None
    evaluateError: Optional[str] = None
    overallScore: Optional[int] = None
    overallFeedback: Optional[str] = None
    createdAt: Optional[datetime] = None
    completedAt: Optional[datetime] = None
    resumeText: Optional[str] = None
    questions: list[InterviewQuestionDTO] = Field(default_factory=list)


class SubmitAnswerRequest(BaseModel):
    """提交答案请求，sessionId 从 URL 路径获取，请求体可不传。"""
    sessionId: Optional[str] = None
    questionIndex: int
    answer: str

    model_config = {"extra": "ignore"}


class SubmitAnswerResponse(BaseModel):
    hasNextQuestion: bool
    nextQuestion: Optional[InterviewQuestionDTO] = None
    currentIndex: int
    totalQuestions: int


class CategoryScore(BaseModel):
    category: str
    score: int
    questionCount: int = 0


class InterviewReportDTO(BaseModel):
    sessionId: str
    totalQuestions: int
    overallScore: int
    categoryScores: list[CategoryScore] = Field(default_factory=list)
    questionDetails: list[dict] = Field(default_factory=list)
    overallFeedback: str
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    referenceAnswers: list[dict] = Field(default_factory=list)
