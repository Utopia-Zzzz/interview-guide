"""Interview Schedule Pydantic schemas — matching frontend TypeScript types."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ParseRequest(BaseModel):
    """解析面试邀约请求，支持前端 camelCase。"""
    rawText: str = Field(default="", validation_alias="text")
    source: Optional[str] = None

    model_config = {"populate_by_name": True, "extra": "ignore"}


class ParseResultData(BaseModel):
    """解析出的面试数据，与前端 CreateInterviewRequest 对齐。"""
    companyName: str = ""
    position: str = ""
    interviewTime: Optional[str] = None
    interviewType: Optional[str] = None
    meetingLink: Optional[str] = None
    roundNumber: Optional[int] = None
    interviewer: Optional[str] = None
    notes: Optional[str] = None


class ParseResponse(BaseModel):
    """解析响应，与前端 ParseResponse 对齐。"""
    success: bool = True
    data: Optional[ParseResultData] = None
    confidence: float = 0.0
    parseMethod: str = "ai"
    log: str = ""


class InterviewScheduleItem(BaseModel):
    """面试日程列表项，与前端 InterviewSchedule 对齐。"""
    id: int
    companyName: str
    position: str
    interviewTime: Optional[str] = None
    interviewType: Optional[str] = None
    meetingLink: Optional[str] = None
    roundNumber: Optional[int] = None
    interviewer: Optional[str] = None
    status: str = "PENDING"
    notes: Optional[str] = None
    createdAt: Optional[datetime] = None
    updatedAt: Optional[datetime] = None

    model_config = {"from_attributes": True}


class CreateScheduleRequest(BaseModel):
    """创建面试日程请求，与前端 CreateInterviewRequest 对齐。"""
    companyName: str
    position: str
    interviewTime: Optional[str] = None
    interviewType: Optional[str] = None
    meetingLink: Optional[str] = None
    roundNumber: Optional[int] = None
    interviewer: Optional[str] = None
    notes: Optional[str] = None


class UpdateStatusRequest(BaseModel):
    """更新状态请求。"""
    status: str
