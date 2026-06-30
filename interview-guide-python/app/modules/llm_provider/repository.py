"""LLM Provider data access layer."""

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.llm_provider.models import LlmProviderEntity


async def find_all(session: AsyncSession) -> list[LlmProviderEntity]:
    result = await session.execute(select(LlmProviderEntity).order_by(LlmProviderEntity.id))
    return list(result.scalars().all())


async def find_by_id(session: AsyncSession, provider_id: int) -> LlmProviderEntity | None:
    result = await session.execute(
        select(LlmProviderEntity).where(LlmProviderEntity.id == provider_id)
    )
    return result.scalar_one_or_none()


async def find_by_name(session: AsyncSession, name: str) -> LlmProviderEntity | None:
    """按 name（Provider 标识名，如 dashscope/deepseek）查找。"""
    result = await session.execute(
        select(LlmProviderEntity).where(LlmProviderEntity.name == name)
    )
    return result.scalar_one_or_none()


async def find_default_chat(session: AsyncSession) -> LlmProviderEntity | None:
    result = await session.execute(
        select(LlmProviderEntity).where(
            LlmProviderEntity.is_default == True,
            LlmProviderEntity.is_active == True,
        )
    )
    return result.scalar_one_or_none()


async def find_default_embedding(session: AsyncSession) -> LlmProviderEntity | None:
    result = await session.execute(
        select(LlmProviderEntity).where(
            LlmProviderEntity.is_default_embedding == True,
            LlmProviderEntity.is_active == True,
        )
    )
    return result.scalar_one_or_none()


async def save(session: AsyncSession, entity: LlmProviderEntity) -> LlmProviderEntity:
    session.add(entity)
    await session.flush()
    await session.refresh(entity)
    return entity


async def delete_by_id(session: AsyncSession, provider_id: int) -> bool:
    entity = await find_by_id(session, provider_id)
    if entity is None:
        return False
    await session.delete(entity)
    await session.flush()
    return True


async def clear_default_chat(session: AsyncSession):
    """Clear is_default flag on all chat providers."""
    await session.execute(
        update(LlmProviderEntity).values(is_default=False)
    )


async def clear_default_embedding(session: AsyncSession):
    """Clear is_default_embedding flag on all embedding providers."""
    await session.execute(
        update(LlmProviderEntity).values(is_default_embedding=False)
    )
