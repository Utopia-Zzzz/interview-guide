"""Knowledge Base Pydantic schemas — matching frontend TypeScript types."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class KnowledgeBaseItem(BaseModel):
    """知识库列表项，与前端 KnowledgeBaseItem 对齐。"""
    id: int
    name: str
    category: Optional[str] = None
    originalFilename: str
    fileSize: int
    contentType: str
    uploadedAt: Optional[datetime] = None
    accessCount: int = 0
    lastAccessedAt: Optional[datetime] = None
    questionCount: int = 0
    vectorStatus: str = "PENDING"
    vectorError: Optional[str] = None
    chunkCount: int = 0
    storageUrl: Optional[str] = None

    model_config = {"from_attributes": True}


class KnowledgeBaseStats(BaseModel):
    """知识库统计，与前端 KnowledgeBaseStats 对齐。"""
    totalCount: int = 0
    totalQuestionCount: int = 0
    totalAccessCount: int = 0
    completedCount: int = 0
    processingCount: int = 0


class UploadKnowledgeBaseResponse(BaseModel):
    """上传响应，与前端 UploadKnowledgeBaseResponse 对齐。"""
    knowledgeBase: KnowledgeBaseItem
    storage: dict = Field(default_factory=dict)
    duplicate: bool = False
    message: Optional[str] = None


class QueryResponse(BaseModel):
    """知识库查询响应。"""
    answer: str
    knowledgeBaseId: Optional[int] = None
    knowledgeBaseName: Optional[str] = None


class RAGChatSessionItem(BaseModel):
    """RAG 对话会话列表项。"""
    id: int
    title: str
    messageCount: int = 0
    isPinned: bool = False
    createdAt: Optional[datetime] = None
    updatedAt: Optional[datetime] = None

    model_config = {"from_attributes": True}


class RAGChatMessageItem(BaseModel):
    """RAG 对话消息。"""
    id: int
    sessionId: int
    messageType: str
    content: str
    messageOrder: int = 0
    completed: bool = True

    model_config = {"from_attributes": True}
