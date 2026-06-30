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
    role_type: Mapped[str] = mapped_column(String(100), nullable=False, default="TECH")
    skill_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    difficulty: Mapped[str] = mapped_column(String(50), default="MEDIUM")
    custom_jd_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    resume_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    intro_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    tech_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    project_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    hr_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    llm_provider: Mapped[str | None] = mapped_column(String(100), nullable=True)
    current_phase: Mapped[str] = mapped_column(String(50), default="INTRO")
    status: Mapped[str] = mapped_column(String(50), default="IN_PROGRESS")
    planned_duration: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actual_duration: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evaluate_status: Mapped[str] = mapped_column(String(50), default="PENDING")
    evaluate_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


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
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class VoiceInterviewEvaluationEntity(Base):
    __tablename__ = "voice_interview_evaluations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(BigInteger, nullable=False, unique=True, index=True)
    overall_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    overall_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    question_evaluations_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    strengths_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    improvements_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    reference_answers_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    interviewer_role: Mapped[str | None] = mapped_column(String(100), nullable=True)
    interview_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
