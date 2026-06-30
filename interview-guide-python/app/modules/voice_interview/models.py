"""Voice Interview SQLAlchemy ORM models."""

from datetime import datetime

from sqlalchemy import String, Integer, BigInteger, Text, DateTime, Boolean, func
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base


class VoiceInterviewSessionEntity(Base):
    __tablename__ = "voice_interview_sessions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    user_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    skill_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    difficulty: Mapped[str] = mapped_column(String(50), default="MEDIUM")
    resume_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    llm_provider: Mapped[str | None] = mapped_column(String(100), nullable=True)
    current_phase: Mapped[str] = mapped_column(String(50), default="INTRO")
    status: Mapped[str] = mapped_column(String(50), default="IN_PROGRESS")
    planned_duration: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actual_duration: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evaluate_status: Mapped[str] = mapped_column(String(50), default="PENDING")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class VoiceInterviewMessageEntity(Base):
    __tablename__ = "voice_interview_messages"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        BigInteger, nullable=False, index=True
    )
    message_type: Mapped[str] = mapped_column(String(20), nullable=False)  # USER | ASSISTANT
    phase: Mapped[str] = mapped_column(String(50), default="TECH")
    user_recognized_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_generated_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    sequence_num: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
