"""Knowledge Base data access layer."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.knowledgebase.models import KnowledgeBaseEntity


async def find_all(session: AsyncSession) -> list[KnowledgeBaseEntity]:
    result = await session.execute(
        select(KnowledgeBaseEntity).order_by(KnowledgeBaseEntity.uploaded_at.desc())
    )
    return list(result.scalars().all())


async def find_by_id(session: AsyncSession, kb_id: int) -> KnowledgeBaseEntity | None:
    result = await session.execute(
        select(KnowledgeBaseEntity).where(KnowledgeBaseEntity.id == kb_id)
    )
    return result.scalar_one_or_none()


async def save(session: AsyncSession, entity: KnowledgeBaseEntity) -> KnowledgeBaseEntity:
    session.add(entity)
    await session.flush()
    await session.refresh(entity)
    return entity
