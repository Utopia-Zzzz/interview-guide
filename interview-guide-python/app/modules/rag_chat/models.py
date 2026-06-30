"""RAG Chat SQLAlchemy ORM models."""

from datetime import datetime

from sqlalchemy import String, Integer, BigInteger, Text, DateTime, Boolean, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base


class RagChatSessionEntity(Base):
    __tablename__ = "rag_chat_sessions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), default="新对话")
    message_count: Mapped[int] = mapped_column(Integer, default=0)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")
    knowledge_base_ids: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array of IDs
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    messages: Mapped[list["RagChatMessageEntity"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<RagChatSessionEntity(id={self.id}, title='{self.title}')>"


class RagChatMessageEntity(Base):
    __tablename__ = "rag_chat_messages"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("rag_chat_sessions.id"), nullable=False, index=True
    )
    message_type: Mapped[str] = mapped_column(String(20), nullable=False)  # USER | ASSISTANT
    content: Mapped[str] = mapped_column(Text, nullable=False)
    message_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    session: Mapped["RagChatSessionEntity"] = relationship(back_populates="messages")

    def __repr__(self) -> str:
        return f"<RagChatMessageEntity(id={self.id}, type='{self.message_type}', session_id={self.session_id})>"
