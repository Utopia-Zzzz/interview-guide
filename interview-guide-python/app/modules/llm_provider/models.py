"""LLM Provider SQLAlchemy ORM model."""

from datetime import datetime

from sqlalchemy import String, Boolean, Float, Text, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base


class LlmProviderEntity(Base):
    __tablename__ = "llm_providers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(50), nullable=False, default="openai_compatible")
    base_url: Mapped[str] = mapped_column(String(500), nullable=False)
    api_key: Mapped[str] = mapped_column(Text, nullable=False)  # AES encrypted
    model_name: Mapped[str] = mapped_column(String(255), nullable=False, default="qwen-plus")
    temperature: Mapped[float] = mapped_column(Float, nullable=False, default=0.7)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_default_embedding: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    embedding_model_name: Mapped[str] = mapped_column(String(255), nullable=False, default="text-embedding-v4")
    embedding_dimensions: Mapped[int] = mapped_column(default=1024)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    voice_asr_config: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    voice_tts_config: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    def __repr__(self) -> str:
        return f"<LlmProviderEntity(id={self.id}, name='{self.name}', type='{self.provider_type}')>"
