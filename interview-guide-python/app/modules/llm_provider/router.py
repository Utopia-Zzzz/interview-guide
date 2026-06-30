"""LLM Provider REST API router.

All endpoints mirror the Java LlmProviderController interface exactly.
NOTE: 具体路径路由必须在参数化路由 /{provider_id} 之前定义，否则会被覆盖匹配。
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.result import Result
from app.common.rate_limit import rate_limit
from app.infrastructure.database import get_db
from app.modules.llm_provider.schemas import (
    LlmProviderCreateRequest,
    LlmProviderListItem,
    LlmProviderResponse,
    LlmProviderUpdateRequest,
    TestProviderResponse,
    VoiceAsrConfig,
    VoiceTtsConfig,
    DefaultProviderResponse,
    SetDefaultProviderRequest,
)
from app.modules.llm_provider.service import llm_provider_service

router = APIRouter(prefix="/api/llm-provider", tags=["LLM Provider"])

# ── 具体路径路由（必须在参数化路由之前） ──────────────────────────

@router.get("/list")
@rate_limit(max_requests=30, window_seconds=1, dimension="global")
async def list_providers(session: AsyncSession = Depends(get_db)) -> Result[list[LlmProviderListItem]]:
    providers = await llm_provider_service.list_providers(session)
    return Result.success(data=providers)


@router.post("/reload")
@rate_limit(max_requests=5, window_seconds=1, dimension="global")
async def reload_providers(session: AsyncSession = Depends(get_db)) -> Result[None]:
    await llm_provider_service.reload_providers(session)
    return Result.success(message="重新加载成功")


@router.get("/default-provider")
@rate_limit(max_requests=30, window_seconds=1, dimension="global")
async def get_default_chat_provider(
    session: AsyncSession = Depends(get_db),
) -> Result[DefaultProviderResponse]:
    result = await llm_provider_service.get_default_chat_provider(session)
    return Result.success(data=result)


@router.put("/default-provider")
@rate_limit(max_requests=5, window_seconds=1, dimension="global")
async def set_default_chat_provider(
    request: SetDefaultProviderRequest, session: AsyncSession = Depends(get_db)
) -> Result[DefaultProviderResponse]:
    result = await llm_provider_service.set_default_chat_provider(
        session, request.default_provider
    )
    return Result.success(data=result)


@router.put("/default-embedding-provider")
@rate_limit(max_requests=5, window_seconds=1, dimension="global")
async def set_default_embedding_provider(
    request: SetDefaultProviderRequest, session: AsyncSession = Depends(get_db)
) -> Result[DefaultProviderResponse]:
    result = await llm_provider_service.set_default_embedding_provider(
        session, request.default_embedding_provider
    )
    return Result.success(data=result)


@router.get("/voice/asr")
@rate_limit(max_requests=30, window_seconds=1, dimension="global")
async def get_asr_config() -> Result[VoiceAsrConfig]:
    config = await llm_provider_service.get_asr_config()
    return Result.success(data=config)


@router.put("/voice/asr")
@rate_limit(max_requests=5, window_seconds=1, dimension="global")
async def update_asr_config(config: VoiceAsrConfig) -> Result[VoiceAsrConfig]:
    await llm_provider_service.update_asr_config(config)
    # Mask the API key before returning
    from app.modules.llm_provider.service import _mask_api_key
    config.maskedApiKey = _mask_api_key(config.maskedApiKey)
    return Result.success(data=config)


@router.get("/voice/tts")
@rate_limit(max_requests=30, window_seconds=1, dimension="global")
async def get_tts_config() -> Result[VoiceTtsConfig]:
    config = await llm_provider_service.get_tts_config()
    return Result.success(data=config)


@router.put("/voice/tts")
@rate_limit(max_requests=5, window_seconds=1, dimension="global")
async def update_tts_config(config: VoiceTtsConfig) -> Result[VoiceTtsConfig]:
    await llm_provider_service.update_tts_config(config)
    # Mask the API key before returning
    from app.modules.llm_provider.service import _mask_api_key
    config.maskedApiKey = _mask_api_key(config.maskedApiKey)
    return Result.success(data=config)


@router.post("/voice/asr/test")
@rate_limit(max_requests=10, window_seconds=1, dimension="global")
async def test_asr_config(config: VoiceAsrConfig) -> Result[TestProviderResponse]:
    result = await llm_provider_service.test_asr_config(config)
    return Result.success(data=result)


# ── 参数化路由 /{provider_id}（必须在具体路径之后） ──────────────

@router.post("")
@rate_limit(max_requests=5, window_seconds=1, dimension="global")
async def create_provider(
    request: LlmProviderCreateRequest, session: AsyncSession = Depends(get_db)
) -> Result[LlmProviderResponse]:
    provider = await llm_provider_service.create_provider(session, request)
    return Result.success(data=provider)


@router.get("/{provider_id}")
@rate_limit(max_requests=30, window_seconds=1, dimension="global")
async def get_provider(
    provider_id: str, session: AsyncSession = Depends(get_db)
) -> Result[LlmProviderResponse]:
    provider = await llm_provider_service.get_provider(session, provider_id)
    return Result.success(data=provider)


@router.put("/{provider_id}")
@rate_limit(max_requests=5, window_seconds=1, dimension="global")
async def update_provider(
    provider_id: str,
    request: LlmProviderUpdateRequest,
    session: AsyncSession = Depends(get_db),
) -> Result[LlmProviderResponse]:
    provider = await llm_provider_service.update_provider(session, provider_id, request)
    return Result.success(data=provider)


@router.delete("/{provider_id}")
@rate_limit(max_requests=5, window_seconds=1, dimension="global")
async def delete_provider(
    provider_id: str, session: AsyncSession = Depends(get_db)
) -> Result[None]:
    await llm_provider_service.delete_provider(session, provider_id)
    return Result.success(message="删除成功")


@router.post("/{provider_id}/test")
@rate_limit(max_requests=10, window_seconds=1, dimension="global")
async def test_provider(
    provider_id: str, session: AsyncSession = Depends(get_db)
) -> Result[TestProviderResponse]:
    result = await llm_provider_service.test_provider(session, provider_id)
    return Result.success(data=result)
