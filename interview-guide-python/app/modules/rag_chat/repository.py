"""RAG Chat data access layer."""

import json

from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.rag_chat.models import RagChatSessionEntity, RagChatMessageEntity


async def find_all_sessions(session: AsyncSession) -> list[RagChatSessionEntity]:
    result = await session.execute(
        select(RagChatSessionEntity).order_by(
            RagChatSessionEntity.is_pinned.desc(),
            RagChatSessionEntity.updated_at.desc(),
        )
    )
    return list(result.scalars().all())


async def find_session_by_id(session: AsyncSession, session_id: int) -> RagChatSessionEntity | None:
    result = await session.execute(
        select(RagChatSessionEntity).where(RagChatSessionEntity.id == session_id)
    )
    return result.scalar_one_or_none()


async def create_session(
    db: AsyncSession, entity: RagChatSessionEntity
) -> RagChatSessionEntity:
    db.add(entity)
    await db.flush()
    await db.refresh(entity)
    return entity


async def update_title(
    db: AsyncSession, session_id: int, title: str
) -> RagChatSessionEntity | None:
    entity = await find_session_by_id(db, session_id)
    if entity is None:
        return None
    entity.title = title
    await db.flush()
    await db.refresh(entity)
    return entity


async def update_knowledge_bases(
    db: AsyncSession, session_id: int, kb_ids: list[int]
) -> RagChatSessionEntity | None:
    entity = await find_session_by_id(db, session_id)
    if entity is None:
        return None
    entity.knowledge_base_ids = json.dumps(kb_ids)
    await db.flush()
    await db.refresh(entity)
    return entity


async def toggle_pin(
    db: AsyncSession, session_id: int
) -> RagChatSessionEntity | None:
    entity = await find_session_by_id(db, session_id)
    if entity is None:
        return None
    entity.is_pinned = not entity.is_pinned
    await db.flush()
    await db.refresh(entity)
    return entity


async def delete_session(db: AsyncSession, session_id: int) -> bool:
    entity = await find_session_by_id(db, session_id)
    if entity is None:
        return False
    await db.delete(entity)
    await db.flush()
    return True


async def find_messages_by_session(
    db: AsyncSession, session_id: int
) -> list[RagChatMessageEntity]:
    result = await db.execute(
        select(RagChatMessageEntity)
        .where(RagChatMessageEntity.session_id == session_id)
        .order_by(RagChatMessageEntity.message_order)
    )
    return list(result.scalars().all())


async def create_message(
    db: AsyncSession, entity: RagChatMessageEntity
) -> RagChatMessageEntity:
    db.add(entity)
    await db.flush()
    await db.refresh(entity)
    return entity


async def find_message_by_id(
    db: AsyncSession, message_id: int
) -> RagChatMessageEntity | None:
    result = await db.execute(
        select(RagChatMessageEntity).where(RagChatMessageEntity.id == message_id)
    )
    return result.scalar_one_or_none()
