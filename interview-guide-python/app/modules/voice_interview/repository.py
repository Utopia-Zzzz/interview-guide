"""Voice Interview data access layer."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.voice_interview.models import VoiceInterviewSessionEntity, VoiceInterviewMessageEntity


async def find_all_sessions(session: AsyncSession) -> list[VoiceInterviewSessionEntity]:
    result = await session.execute(
        select(VoiceInterviewSessionEntity).order_by(
            VoiceInterviewSessionEntity.started_at.desc()
        )
    )
    return list(result.scalars().all())


async def find_by_session_id(
    session: AsyncSession, session_id: str
) -> VoiceInterviewSessionEntity | None:
    result = await session.execute(
        select(VoiceInterviewSessionEntity).where(
            VoiceInterviewSessionEntity.session_id == session_id
        )
    )
    return result.scalar_one_or_none()


async def save_session(
    session: AsyncSession, entity: VoiceInterviewSessionEntity
) -> VoiceInterviewSessionEntity:
    session.add(entity)
    await session.flush()
    await session.refresh(entity)
    return entity


async def delete_by_session_id(session: AsyncSession, session_id: str):
    entity = await find_by_session_id(session, session_id)
    if entity:
        await session.delete(entity)
        await session.flush()


async def find_messages_by_session_id(
    session: AsyncSession, session_id: str
) -> list[VoiceInterviewMessageEntity]:
    entity = await find_by_session_id(session, session_id)
    if not entity:
        return []
    result = await session.execute(
        select(VoiceInterviewMessageEntity)
        .where(VoiceInterviewMessageEntity.session_id == entity.id)
        .order_by(VoiceInterviewMessageEntity.sequence_num)
    )
    return list(result.scalars().all())


async def save_message(
    session: AsyncSession, entity: VoiceInterviewMessageEntity
) -> VoiceInterviewMessageEntity:
    session.add(entity)
    await session.flush()
    await session.refresh(entity)
    return entity
