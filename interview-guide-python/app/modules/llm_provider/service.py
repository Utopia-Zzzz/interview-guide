"""LLM Provider business logic.

Manages provider CRUD, registry synchronization, voice config, and connectivity testing.
"""

import json
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.provider_registry import LlmProviderRegistry
from app.common.error_code import ErrorCode
from app.common.exceptions import BusinessException
from app.config import settings
from app.modules.llm_provider.encryption import encrypt_api_key, decrypt_api_key
from app.modules.llm_provider.models import LlmProviderEntity
from app.modules.llm_provider.repository import (
    clear_default_chat,
    clear_default_embedding,
    delete_by_id,
    find_all,
    find_by_id,
    find_default_chat,
    find_default_embedding,
    save,
)
from app.modules.llm_provider.schemas import (
    DefaultProviderResponse,
    LlmProviderCreateRequest,
    LlmProviderListItem,
    LlmProviderResponse,
    LlmProviderUpdateRequest,
    TestProviderResponse,
    VoiceAsrConfig,
    VoiceTtsConfig,
)

logger = logging.getLogger(__name__)


def _entity_to_response(e: LlmProviderEntity) -> LlmProviderResponse:
    return LlmProviderResponse(
        id=e.id,
        name=e.name,
        provider_type=e.provider_type,
        base_url=e.base_url,
        model_name=e.model_name,
        temperature=e.temperature,
        is_default=e.is_default,
        is_default_embedding=e.is_default_embedding,
        embedding_model_name=e.embedding_model_name,
        embedding_dimensions=e.embedding_dimensions,
        is_active=e.is_active,
        voice_asr_config=e.voice_asr_config,
        voice_tts_config=e.voice_tts_config,
        created_at=e.created_at,
        updated_at=e.updated_at,
    )


def _register_to_registry(entity: LlmProviderEntity):
    """Register a provider entity to the global LlmProviderRegistry."""
    api_key = decrypt_api_key(entity.api_key)
    LlmProviderRegistry.register_chat_client(
        provider_id=str(entity.id),
        base_url=entity.base_url,
        api_key=api_key,
        model_name=entity.model_name,
        temperature=entity.temperature,
    )
    LlmProviderRegistry.register_embedding_model(
        provider_id=str(entity.id),
        base_url=entity.base_url,
        api_key=api_key,
        model_name=entity.embedding_model_name,
        dimensions=entity.embedding_dimensions,
    )


class LlmProviderService:
    """LLM Provider management service."""

    async def list_providers(self, session: AsyncSession) -> list[LlmProviderListItem]:
        entities = await find_all(session)
        return [
            LlmProviderListItem(
                id=e.id,
                name=e.name,
                provider_type=e.provider_type,
                model_name=e.model_name,
                is_default=e.is_default,
                is_default_embedding=e.is_default_embedding,
                is_active=e.is_active,
            )
            for e in entities
        ]

    async def get_provider(self, session: AsyncSession, provider_id: int) -> LlmProviderResponse:
        entity = await find_by_id(session, provider_id)
        if entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"Provider {provider_id} not found")
        return _entity_to_response(entity)

    async def create_provider(
        self, session: AsyncSession, request: LlmProviderCreateRequest
    ) -> LlmProviderResponse:
        if request.is_default:
            await clear_default_chat(session)
        if request.is_default_embedding:
            await clear_default_embedding(session)

        entity = LlmProviderEntity(
            name=request.name,
            provider_type=request.provider_type,
            base_url=request.base_url,
            api_key=encrypt_api_key(request.api_key),
            model_name=request.model_name,
            temperature=request.temperature,
            is_default=request.is_default,
            is_default_embedding=request.is_default_embedding,
            embedding_model_name=request.embedding_model_name,
            embedding_dimensions=request.embedding_dimensions,
            voice_asr_config=request.voice_asr_config,
            voice_tts_config=request.voice_tts_config,
        )
        saved = await save(session, entity)
        _register_to_registry(saved)
        return _entity_to_response(saved)

    async def update_provider(
        self, session: AsyncSession, provider_id: int, request: LlmProviderUpdateRequest
    ) -> LlmProviderResponse:
        entity = await find_by_id(session, provider_id)
        if entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"Provider {provider_id} not found")

        if request.is_default:
            await clear_default_chat(session)
        if request.is_default_embedding:
            await clear_default_embedding(session)

        update_data = request.model_dump(exclude_unset=True)
        if "api_key" in update_data and update_data["api_key"] is not None:
            update_data["api_key"] = encrypt_api_key(update_data["api_key"])

        for field, value in update_data.items():
            setattr(entity, field, value)

        await session.flush()
        await session.refresh(entity)
        _register_to_registry(entity)
        return _entity_to_response(entity)

    async def delete_provider(self, session: AsyncSession, provider_id: int):
        deleted = await delete_by_id(session, provider_id)
        if not deleted:
            raise BusinessException(ErrorCode.NOT_FOUND, f"Provider {provider_id} not found")
        LlmProviderRegistry.remove_chat_client(str(provider_id))
        LlmProviderRegistry.remove_embedding_model(str(provider_id))

    async def test_provider(self, session: AsyncSession, provider_id: int) -> TestProviderResponse:
        entity = await find_by_id(session, provider_id)
        if entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"Provider {provider_id} not found")

        # Temporarily register if not already registered
        if str(provider_id) not in LlmProviderRegistry.get_all_chat_providers():
            _register_to_registry(entity)

        success = LlmProviderRegistry.test_connectivity(str(provider_id))
        return TestProviderResponse(
            success=success,
            message="连接成功" if success else "连接失败，请检查配置",
        )

    async def reload_providers(self, session: AsyncSession):
        """Reload all active providers from DB into the registry."""
        entities = await find_all(session)
        for entity in entities:
            if entity.is_active:
                _register_to_registry(entity)
        logger.info(f"Reloaded {len(entities)} LLM providers")

    async def get_default_chat_provider(self, session: AsyncSession) -> DefaultProviderResponse:
        entity = await find_default_chat(session)
        if entity is None:
            return DefaultProviderResponse(provider_id=None, provider_name=None)
        return DefaultProviderResponse(provider_id=entity.id, provider_name=entity.name)

    async def set_default_chat_provider(
        self, session: AsyncSession, provider_id: int
    ) -> DefaultProviderResponse:
        entity = await find_by_id(session, provider_id)
        if entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"Provider {provider_id} not found")
        await clear_default_chat(session)
        entity.is_default = True
        await session.flush()
        return DefaultProviderResponse(provider_id=entity.id, provider_name=entity.name)

    async def set_default_embedding_provider(
        self, session: AsyncSession, provider_id: int
    ) -> DefaultProviderResponse:
        entity = await find_by_id(session, provider_id)
        if entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"Provider {provider_id} not found")
        await clear_default_embedding(session)
        entity.is_default_embedding = True
        await session.flush()
        return DefaultProviderResponse(provider_id=entity.id, provider_name=entity.name)

    # ── Voice config ─────────────────────────────────────────

    async def get_asr_config(self) -> VoiceAsrConfig:
        return VoiceAsrConfig(
            model=settings.voice_asr_model,
            api_key=settings.dashscope_api_key,
        )

    async def update_asr_config(self, config: VoiceAsrConfig):
        settings.voice_asr_model = config.model

    async def get_tts_config(self) -> VoiceTtsConfig:
        return VoiceTtsConfig(
            model=settings.voice_tts_model,
            voice=settings.voice_tts_voice,
            api_key=settings.dashscope_api_key,
        )

    async def update_tts_config(self, config: VoiceTtsConfig):
        settings.voice_tts_model = config.model
        settings.voice_tts_voice = config.voice

    async def test_asr_config(self, config: VoiceAsrConfig) -> TestProviderResponse:
        # ASR connectivity test would use DashScope realtime API
        # For now, check that config values are present
        if not config.api_key:
            return TestProviderResponse(success=False, message="ASR API Key 未配置")
        return TestProviderResponse(success=True, message="ASR 配置有效")


# Singleton service instance
llm_provider_service = LlmProviderService()
