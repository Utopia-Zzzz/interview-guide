"""LLM Provider Pydantic schemas — requests, responses, DTOs."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class LlmProviderCreateRequest(BaseModel):
    """创建 Provider 请求。

    支持前端 camelCase 字段（通过 validation_alias），
    name 字段接受前端 id 作为别名（前端用 id 表示 provider 标识名）。
    """
    name: str = Field(
        ..., max_length=255, validation_alias="id",
        description="Provider 标识名，前端字段名为 id"
    )
    provider_type: str = Field(default="openai_compatible")
    base_url: str = Field(..., validation_alias="baseUrl")
    api_key: str = Field(..., validation_alias="apiKey")
    model_name: str = Field(default="qwen-plus", validation_alias="model")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    is_default: bool = False
    is_default_embedding: bool = False
    embedding_model_name: str = Field(
        default="text-embedding-v4", validation_alias="embeddingModel"
    )
    embedding_dimensions: int = Field(default=1024, validation_alias="embeddingDimensions")
    voice_asr_config: Optional[str] = None
    voice_tts_config: Optional[str] = None

    # 前端额外字段，仅接受但不使用
    supports_embedding: Optional[bool] = Field(
        default=None, validation_alias="supportsEmbedding", exclude=True
    )

    model_config = {"populate_by_name": True, "extra": "ignore"}


class LlmProviderUpdateRequest(BaseModel):
    """更新 Provider 请求，所有字段可选，支持前端 camelCase。"""
    name: Optional[str] = Field(
        default=None, max_length=255, validation_alias="id"
    )
    provider_type: Optional[str] = None
    base_url: Optional[str] = Field(default=None, validation_alias="baseUrl")
    api_key: Optional[str] = Field(default=None, validation_alias="apiKey")
    model_name: Optional[str] = Field(default=None, validation_alias="model")
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    is_default: Optional[bool] = None
    is_default_embedding: Optional[bool] = None
    embedding_model_name: Optional[str] = Field(
        default=None, validation_alias="embeddingModel"
    )
    embedding_dimensions: Optional[int] = Field(
        default=None, validation_alias="embeddingDimensions"
    )
    is_active: Optional[bool] = None
    voice_asr_config: Optional[str] = None
    voice_tts_config: Optional[str] = None

    # 前端额外字段，仅接受但不使用
    supports_embedding: Optional[bool] = Field(
        default=None, validation_alias="supportsEmbedding", exclude=True
    )

    model_config = {"populate_by_name": True, "extra": "ignore"}


class LlmProviderResponse(BaseModel):
    """Provider 详情响应，字段名直接与前端 ProviderItem 对齐（camelCase）。"""
    id: str  # provider 标识名（name）
    baseUrl: str
    maskedApiKey: str
    model: str
    embeddingModel: Optional[str] = None
    embeddingDimensions: Optional[int] = None
    supportsEmbedding: bool
    temperature: Optional[float] = None
    defaultChatProvider: bool
    defaultEmbeddingProvider: bool
    provider_type: str = ""
    is_active: bool = True
    voice_asr_config: Optional[str] = None
    voice_tts_config: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class LlmProviderListItem(BaseModel):
    """Provider 列表项响应，字段名直接与前端 ProviderItem 对齐（camelCase）。"""
    id: str
    baseUrl: str
    maskedApiKey: str
    model: str
    embeddingModel: Optional[str] = None
    embeddingDimensions: Optional[int] = None
    supportsEmbedding: bool
    temperature: Optional[float] = None
    defaultChatProvider: bool
    defaultEmbeddingProvider: bool


class TestProviderResponse(BaseModel):
    success: bool
    message: str


class VoiceAsrConfig(BaseModel):
    """ASR 语音识别配置，支持前端 camelCase 字段。"""
    model: str = Field(default="qwen3-asr-flash-realtime")
    maskedApiKey: str = Field(default="", validation_alias="apiKey")
    # 前端额外字段，接受但不持久化
    url: Optional[str] = None
    language: Optional[str] = None
    format: Optional[str] = None
    sample_rate: Optional[int] = Field(default=None, validation_alias="sampleRate")
    enable_turn_detection: Optional[bool] = Field(
        default=None, validation_alias="enableTurnDetection"
    )
    turn_detection_type: Optional[str] = Field(
        default=None, validation_alias="turnDetectionType"
    )
    turn_detection_threshold: Optional[float] = Field(
        default=None, validation_alias="turnDetectionThreshold"
    )
    turn_detection_silence_duration_ms: Optional[int] = Field(
        default=None, validation_alias="turnDetectionSilenceDurationMs"
    )

    model_config = {"populate_by_name": True, "extra": "ignore"}


class VoiceTtsConfig(BaseModel):
    """TTS 语音合成配置，支持前端 camelCase 字段。"""
    model: str = Field(default="qwen3-tts-flash-realtime")
    voice: str = Field(default="Cherry")
    maskedApiKey: str = Field(default="", validation_alias="apiKey")
    # 前端额外字段，接受但不持久化
    format: Optional[str] = None
    sample_rate: Optional[int] = Field(default=None, validation_alias="sampleRate")
    mode: Optional[str] = None
    language_type: Optional[str] = Field(default=None, validation_alias="languageType")
    speech_rate: Optional[float] = Field(default=None, validation_alias="speechRate")
    volume: Optional[float] = None

    model_config = {"populate_by_name": True, "extra": "ignore"}


class SetDefaultProviderRequest(BaseModel):
    """设置默认 Provider 请求体，使用 provider 标识名（非数字 ID）。"""
    default_provider: str = Field(..., validation_alias="defaultProvider")
    default_embedding_provider: str = Field(
        default="", validation_alias="defaultEmbeddingProvider"
    )

    model_config = {"populate_by_name": True, "extra": "ignore"}


class DefaultProviderResponse(BaseModel):
    """默认 Provider 响应，字段名直接与前端 DefaultProvider 对齐。"""
    defaultProvider: str = ""
    defaultEmbeddingProvider: str = ""
