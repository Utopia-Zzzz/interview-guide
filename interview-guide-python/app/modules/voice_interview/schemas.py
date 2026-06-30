"""Voice Interview Pydantic schemas — matching frontend TypeScript types."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class CreateSessionRequest(BaseModel):
    """创建语音面试会话请求，支持前端 camelCase。"""
    skillId: str = Field(default="general", validation_alias="skillId")
    difficulty: str = Field(default="MEDIUM")
    resumeId: Optional[int] = None
    plannedDuration: Optional[int] = Field(default=None, validation_alias="plannedDuration")
    llmProvider: Optional[str] = Field(default=None, validation_alias="llmProvider")
    # 前端额外字段
    roleType: Optional[str] = None
    customJdText: Optional[str] = None
    introEnabled: Optional[bool] = None
    techEnabled: Optional[bool] = None
    projectEnabled: Optional[bool] = None
    hrEnabled: Optional[bool] = None

    model_config = {"populate_by_name": True, "extra": "ignore"}


class SessionResponse(BaseModel):
    """语音面试会话响应，与前端 SessionResponse 对齐。"""
    sessionId: str
    roleType: Optional[str] = None
    currentPhase: str = "INTRO"
    status: str = "IN_PROGRESS"
    startTime: Optional[datetime] = None
    plannedDuration: Optional[int] = None
    webSocketUrl: Optional[str] = None


class SessionMeta(BaseModel):
    """语音面试会话列表项，与前端 SessionMeta 对齐。"""
    sessionId: str
    roleType: Optional[str] = None
    status: str = "IN_PROGRESS"
    currentPhase: str = "INTRO"
    createdAt: Optional[datetime] = None
    updatedAt: Optional[datetime] = None
    actualDuration: Optional[int] = None
    messageCount: int = 0
    evaluateStatus: str = "PENDING"
    evaluateError: Optional[str] = None


class InterviewMessage(BaseModel):
    """语音面试消息，与前端 InterviewMessage 对齐。"""
    id: int
    sessionId: str = ""
    messageType: str
    phase: str = "TECH"
    userRecognizedText: Optional[str] = None
    aiGeneratedText: Optional[str] = None
    timestamp: Optional[datetime] = None
    sequenceNum: int = 0


class VoiceAnswerDetail(BaseModel):
    """语音回答详情。"""
    questionIndex: int
    question: str
    category: str
    userAnswer: str = ""
    score: Optional[int] = None
    feedback: Optional[str] = None
    referenceAnswer: Optional[str] = None
    keyPoints: list[str] = Field(default_factory=list)


class VoiceEvaluationDetail(BaseModel):
    """语音面试评估详情，与前端 VoiceEvaluationDetail 对齐。"""
    sessionId: str
    totalQuestions: int = 0
    overallScore: int = 0
    overallFeedback: str = ""
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    answers: list[VoiceAnswerDetail] = Field(default_factory=list)


class EvaluationStatusResponse(BaseModel):
    """评估状态响应，与前端 EvaluationStatusResponse 对齐。"""
    evaluateStatus: str = "PENDING"
    evaluateError: Optional[str] = None
    evaluation: Optional[VoiceEvaluationDetail] = None
