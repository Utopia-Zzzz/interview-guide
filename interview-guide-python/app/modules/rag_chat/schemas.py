"""RAG Chat Pydantic schemas — matching frontend ragChat.ts types."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ── Response schemas (camelCase field names directly) ──────────────


class KnowledgeBaseItem(BaseModel):
    """知识库摘要，用于 RagChatSessionDetail.knowledgeBases。与前端 KnowledgeBaseItem（ragChat.ts 版本）对齐。"""
    id: int
    name: str

    model_config = {"from_attributes": True}


class RagChatMessageItem(BaseModel):
    """RAG 对话消息项，与前端 RagChatMessage 对齐。"""
    id: int
    type: str
    content: str
    createdAt: Optional[datetime] = None

    model_config = {"from_attributes": True}


class RagChatSession(BaseModel):
    """RAG 对话会话，与前端 RagChatSession 对齐。"""
    id: int
    title: str
    messageCount: int = 0
    isPinned: bool = False
    knowledgeBaseIds: list[int] = Field(default_factory=list)
    createdAt: Optional[datetime] = None
    updatedAt: Optional[datetime] = None

    model_config = {"from_attributes": True}


class RagChatSessionListItem(BaseModel):
    """RAG 对话会话列表项，与前端 RagChatSessionListItem 对齐。"""
    id: int
    title: str
    messageCount: int = 0
    isPinned: bool = False
    createdAt: Optional[datetime] = None
    updatedAt: Optional[datetime] = None

    model_config = {"from_attributes": True}


class RagChatSessionDetail(BaseModel):
    """RAG 对话会话详情，与前端 RagChatSessionDetail 对齐。"""
    id: int
    title: str
    messageCount: int = 0
    isPinned: bool = False
    knowledgeBases: list[KnowledgeBaseItem] = Field(default_factory=list)
    messages: list[RagChatMessageItem] = Field(default_factory=list)
    createdAt: Optional[datetime] = None
    updatedAt: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ── Request schemas (snake_case with camelCase aliases) ────────────


class CreateSessionRequest(BaseModel):
    """创建会话请求，匹配前端 POST /sessions body。"""
    knowledgeBaseIds: list[int] = Field(
        default_factory=list, validation_alias="knowledgeBaseIds"
    )
    title: Optional[str] = Field(default=None, validation_alias="title")

    model_config = {"populate_by_name": True, "extra": "ignore"}


class UpdateTitleRequest(BaseModel):
    """更新会话标题请求。"""
    title: str

    model_config = {"extra": "ignore"}


class UpdateKnowledgeBasesRequest(BaseModel):
    """更新会话知识库请求。"""
    knowledgeBaseIds: list[int] = Field(
        default_factory=list, validation_alias="knowledgeBaseIds"
    )

    model_config = {"populate_by_name": True, "extra": "ignore"}


class StreamQuestionRequest(BaseModel):
    """流式提问请求。"""
    question: str

    model_config = {"extra": "ignore"}
