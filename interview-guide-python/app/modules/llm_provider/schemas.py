"""LLM Provider Pydantic schemas — requests, responses, DTOs."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class LlmProviderCreateRequest(BaseModel):
    name: str = Field(..., max_length=255)
    provider_type: str = Field(default="openai_compatible")
    base_url: str
    api_key: str  # Plain text in request, encrypted before storage
    model_name: str = Field(default="qwen-plus")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    is_default: bool = False
    is_default_embedding: bool = False
    embedding_model_name: str = "text-embedding-v4"
    embedding_dimensions: int = 1024
    voice_asr_config: Optional[str] = None
    voice_tts_config: Optional[str] = None


class LlmProviderUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, max_length=255)
    provider_type: Optional[str] = None
    base_url: Optional[str] = None
    api_key: Optional[str] = None  # Optional: only update if provided
    model_name: Optional[str] = None
    temperature: Optional[float] = Field(None, ge=0.0, le=2.0)
    is_default: Optional[bool] = None
    is_default_embedding: Optional[bool] = None
    embedding_model_name: Optional[str] = None
    embedding_dimensions: Optional[int] = None
    is_active: Optional[bool] = None
    voice_asr_config: Optional[str] = None
    voice_tts_config: Optional[str] = None


class LlmProviderResponse(BaseModel):
    id: int
    name: str
    provider_type: str
    base_url: str
    model_name: str
    temperature: float
    is_default: bool
    is_default_embedding: bool
    embedding_model_name: str
    embedding_dimensions: int
    is_active: bool
    voice_asr_config: Optional[str] = None
    voice_tts_config: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class LlmProviderListItem(BaseModel):
    id: int
    name: str
    provider_type: str
    model_name: str
    is_default: bool
    is_default_embedding: bool
    is_active: bool

    model_config = {"from_attributes": True}


class TestProviderResponse(BaseModel):
    success: bool
    message: str


class VoiceAsrConfig(BaseModel):
    model: str = "qwen3-asr-flash-realtime"
    api_key: str = ""


class VoiceTtsConfig(BaseModel):
    model: str = "qwen3-tts-flash-realtime"
    voice: str = "Cherry"
    api_key: str = ""


class DefaultProviderResponse(BaseModel):
    provider_id: int | None
    provider_name: str | None
