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


async def find_by_ids(session: AsyncSession, kb_ids: list[int]) -> list[KnowledgeBaseEntity]:
    if not kb_ids:
        return []
    result = await session.execute(
        select(KnowledgeBaseEntity).where(KnowledgeBaseEntity.id.in_(kb_ids))
    )
    return list(result.scalars().all())


async def find_by_hash(session: AsyncSession, file_hash: str) -> KnowledgeBaseEntity | None:
    result = await session.execute(
        select(KnowledgeBaseEntity).where(KnowledgeBaseEntity.file_hash == file_hash)
    )
    return result.scalar_one_or_none()


async def save(session: AsyncSession, entity: KnowledgeBaseEntity) -> KnowledgeBaseEntity:
    session.add(entity)
    await session.flush()
    await session.refresh(entity)
    return entity


async def find_by_category(session: AsyncSession, category: str) -> list[KnowledgeBaseEntity]:
    result = await session.execute(
        select(KnowledgeBaseEntity)
        .where(KnowledgeBaseEntity.category == category)
        .order_by(KnowledgeBaseEntity.uploaded_at.desc())
    )
    return list(result.scalars().all())


async def find_uncategorized(session: AsyncSession) -> list[KnowledgeBaseEntity]:
    result = await session.execute(
        select(KnowledgeBaseEntity)
        .where(KnowledgeBaseEntity.category.is_(None))
        .order_by(KnowledgeBaseEntity.uploaded_at.desc())
    )
    return list(result.scalars().all())


async def search_by_keyword(session: AsyncSession, keyword: str) -> list[KnowledgeBaseEntity]:
    result = await session.execute(
        select(KnowledgeBaseEntity)
        .where(KnowledgeBaseEntity.original_filename.ilike(f"%{keyword}%"))
        .order_by(KnowledgeBaseEntity.uploaded_at.desc())
    )
    return list(result.scalars().all())


async def delete(session: AsyncSession, entity: KnowledgeBaseEntity) -> None:
    """删除知识库记录."""
    await session.delete(entity)
    await session.flush()
