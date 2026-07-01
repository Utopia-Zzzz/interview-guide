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
    find_by_name,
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


def _mask_api_key(api_key: str) -> str:
    """对 API Key 做掩码处理，只显示前 4 和后 4 位。"""
    if len(api_key) <= 8:
        return api_key[:2] + "****" + api_key[-2:]
    return api_key[:4] + "****" + api_key[-4:]


def _supports_embedding(entity: LlmProviderEntity) -> bool:
    """判断 Provider 是否支持向量化。"""
    return bool(entity.embedding_model_name and entity.embedding_model_name.strip())


def _entity_to_response(e: LlmProviderEntity) -> LlmProviderResponse:
    api_key = decrypt_api_key(e.api_key)
    return LlmProviderResponse(
        id=e.name,
        baseUrl=e.base_url,
        maskedApiKey=_mask_api_key(api_key),
        model=e.model_name,
        embeddingModel=e.embedding_model_name or None,
        embeddingDimensions=e.embedding_dimensions if _supports_embedding(e) else None,
        supportsEmbedding=_supports_embedding(e),
        temperature=e.temperature,
        defaultChatProvider=e.is_default,
        defaultEmbeddingProvider=e.is_default_embedding,
        provider_type=e.provider_type,
        is_active=e.is_active,
        voice_asr_config=e.voice_asr_config,
        voice_tts_config=e.voice_tts_config,
        created_at=e.created_at,
        updated_at=e.updated_at,
    )


def _entity_to_list_item(e: LlmProviderEntity) -> LlmProviderListItem:
    api_key = decrypt_api_key(e.api_key)
    return LlmProviderListItem(
        id=e.name,
        baseUrl=e.base_url,
        maskedApiKey=_mask_api_key(api_key),
        model=e.model_name,
        embeddingModel=e.embedding_model_name or None,
        embeddingDimensions=e.embedding_dimensions if _supports_embedding(e) else None,
        supportsEmbedding=_supports_embedding(e),
        temperature=e.temperature,
        defaultChatProvider=e.is_default,
        defaultEmbeddingProvider=e.is_default_embedding,
    )


def _register_to_registry(entity: LlmProviderEntity):
    """Register a provider entity to the global LlmProviderRegistry.

    用 entity.name 作为 registry key：API 层（test_provider / delete_provider）
    全部以 name 作为 provider 标识，若用数字 id 注册会导致后续按 name 查找失败。

    聊天客户端始终注册；嵌入模型仅在 supports_embedding 时注册。
    默认聊天和默认嵌入通过 entity 的 is_default / is_default_embedding 标记独立设置。
    """
    api_key = decrypt_api_key(entity.api_key)
    LlmProviderRegistry.register_chat_client(
        provider_id=entity.name,
        base_url=entity.base_url,
        api_key=api_key,
        model_name=entity.model_name,
        temperature=entity.temperature,
    )
    if _supports_embedding(entity):
        LlmProviderRegistry.register_embedding_model(
            provider_id=entity.name,
            base_url=entity.base_url,
            api_key=api_key,
            model_name=entity.embedding_model_name,
            dimensions=entity.embedding_dimensions,
        )

    if entity.is_default:
        try:
            LlmProviderRegistry.set_default_chat_client(entity.name)
        except ValueError as e:
            logger.warning(f"Cannot set default chat to {entity.name}: {e}")
    if entity.is_default_embedding:
        try:
            LlmProviderRegistry.set_default_embedding_model(entity.name)
        except ValueError as e:
            logger.warning(f"Cannot set default embedding to {entity.name}: {e}")


async def register_all_on_startup() -> None:
    """启动时从 DB 加载所有 active provider 注册到内存 registry。

    LlmProviderRegistry 是纯内存结构，仅在通过 API 增删改 provider 时同步。
    进程重启后 registry 为空，所有 LLM 调用会抛 `No chat client registered`。
    按 is_default / is_default_embedding 优先顺序注册，默认 provider 通过
    set_default_chat_client / set_default_embedding_model 独立设置。
    若未配置任何默认值，则回退到第一个注册的 provider。
    """
    from sqlalchemy import select

    from app.infrastructure.database import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(LlmProviderEntity)
            .where(LlmProviderEntity.is_active == True)
            .order_by(
                LlmProviderEntity.is_default.desc(),
                LlmProviderEntity.is_default_embedding.desc(),
                LlmProviderEntity.id,
            )
        )
        entities = list(result.scalars().all())

    for entity in entities:
        try:
            _register_to_registry(entity)
        except Exception as e:
            logger.error(f"Failed to register provider {entity.name} on startup: {e}")

    # 兜底：若无 provider 标记为默认，用第一个注册的
    chat_providers = LlmProviderRegistry.get_all_chat_providers()
    if chat_providers and LlmProviderRegistry._default_chat_client is None:
        LlmProviderRegistry.set_default_chat_client(chat_providers[0])

    embedding_providers = LlmProviderRegistry.get_all_embedding_providers()
    if embedding_providers and LlmProviderRegistry._default_embedding_model is None:
        LlmProviderRegistry.set_default_embedding_model(embedding_providers[0])

    logger.info(
        f"Startup registered {len(entities)} active provider(s): "
        f"chat={chat_providers}, embedding={embedding_providers}"
    )


class LlmProviderService:
    """LLM Provider management service."""

    async def list_providers(self, session: AsyncSession) -> list[LlmProviderListItem]:
        entities = await find_all(session)
        return [_entity_to_list_item(e) for e in entities]

    async def get_provider(self, session: AsyncSession, provider_id: str) -> LlmProviderResponse:
        entity = await find_by_name(session, provider_id)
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
        self, session: AsyncSession, provider_id: str, request: LlmProviderUpdateRequest
    ) -> LlmProviderResponse:
        entity = await find_by_name(session, provider_id)
        if entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"Provider {provider_id} not found")

        if request.is_default:
            await clear_default_chat(session)
        if request.is_default_embedding:
            await clear_default_embedding(session)

        update_data = request.model_dump(exclude_unset=True)
        # 过滤掉前端发送但不属于 entity 的字段
        update_data.pop("supports_embedding", None)
        if "api_key" in update_data and update_data["api_key"] is not None:
            update_data["api_key"] = encrypt_api_key(update_data["api_key"])

        for field, value in update_data.items():
            setattr(entity, field, value)

        await session.flush()
        await session.refresh(entity)
        _register_to_registry(entity)
        return _entity_to_response(entity)

    async def delete_provider(self, session: AsyncSession, provider_id: str):
        entity = await find_by_name(session, provider_id)
        if entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"Provider {provider_id} not found")
        await delete_by_id(session, entity.id)
        LlmProviderRegistry.remove_chat_client(str(provider_id))
        LlmProviderRegistry.remove_embedding_model(str(provider_id))

    async def test_provider(self, session: AsyncSession, provider_id: str) -> TestProviderResponse:
        entity = await find_by_name(session, provider_id)
        if entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"Provider {provider_id} not found")

        # Temporarily register if not already registered
        if provider_id not in LlmProviderRegistry.get_all_chat_providers():
            _register_to_registry(entity)

        success = LlmProviderRegistry.test_connectivity(provider_id)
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
        chat_entity = await find_default_chat(session)
        embedding_entity = await find_default_embedding(session)
        return DefaultProviderResponse(
            defaultProvider=chat_entity.name if chat_entity else "",
            defaultEmbeddingProvider=embedding_entity.name if embedding_entity else "",
        )

    async def set_default_chat_provider(
        self, session: AsyncSession, provider_name: str
    ) -> DefaultProviderResponse:
        entity = await find_by_name(session, provider_name)
        if entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"Provider '{provider_name}' not found")
        await clear_default_chat(session)
        entity.is_default = True
        await session.flush()
        _register_to_registry(entity)
        embedding_entity = await find_default_embedding(session)
        return DefaultProviderResponse(
            defaultProvider=entity.name,
            defaultEmbeddingProvider=embedding_entity.name if embedding_entity else "",
        )

    async def set_default_embedding_provider(
        self, session: AsyncSession, provider_name: str
    ) -> DefaultProviderResponse:
        entity = await find_by_name(session, provider_name)
        if entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"Provider '{provider_name}' not found")
        if not _supports_embedding(entity):
            raise BusinessException(
                ErrorCode.PARAM_ERROR,
                f"Provider '{provider_name}' 不支持 Embedding，不能设为默认向量服务",
            )
        await clear_default_embedding(session)
        entity.is_default_embedding = True
        await session.flush()
        _register_to_registry(entity)
        chat_entity = await find_default_chat(session)
        return DefaultProviderResponse(
            defaultProvider=chat_entity.name if chat_entity else "",
            defaultEmbeddingProvider=entity.name,
        )

    # ── Voice config ─────────────────────────────────────────

    async def get_asr_config(self) -> VoiceAsrConfig:
        return VoiceAsrConfig(
            model=settings.voice_asr_model,
            maskedApiKey=_mask_api_key(settings.dashscope_api_key),
        )

    async def update_asr_config(self, config: VoiceAsrConfig):
        settings.voice_asr_model = config.model

    async def get_tts_config(self) -> VoiceTtsConfig:
        return VoiceTtsConfig(
            model=settings.voice_tts_model,
            voice=settings.voice_tts_voice,
            maskedApiKey=_mask_api_key(settings.dashscope_api_key),
        )

    async def update_tts_config(self, config: VoiceTtsConfig):
        settings.voice_tts_model = config.model
        settings.voice_tts_voice = config.voice

    async def test_asr_config(self, config: VoiceAsrConfig) -> TestProviderResponse:
        # ASR connectivity test would use DashScope realtime API
        # For now, check that config values are present
        if not config.maskedApiKey:
            return TestProviderResponse(success=False, message="ASR API Key 未配置")
        return TestProviderResponse(success=True, message="ASR 配置有效")


# Singleton service instance
llm_provider_service = LlmProviderService()
