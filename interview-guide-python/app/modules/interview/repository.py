"""Interview module data access layer."""

from sqlalchemy import select, update, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.interview.models import InterviewSessionEntity, InterviewAnswerEntity


async def find_sessions(session: AsyncSession) -> list[InterviewSessionEntity]:
    result = await session.execute(
        select(InterviewSessionEntity).order_by(desc(InterviewSessionEntity.created_at))
    )
    return list(result.scalars().all())


async def find_session_by_id(session: AsyncSession, session_id: str) -> InterviewSessionEntity | None:
    result = await session.execute(
        select(InterviewSessionEntity).where(InterviewSessionEntity.session_id == session_id)
    )
    return result.scalar_one_or_none()


async def find_unfinished_by_resume(session: AsyncSession, resume_id: int) -> InterviewSessionEntity | None:
    result = await session.execute(
        select(InterviewSessionEntity)
        .where(InterviewSessionEntity.resume_id == resume_id)
        .where(InterviewSessionEntity.status.in_(["CREATED", "IN_PROGRESS"]))
        .order_by(desc(InterviewSessionEntity.created_at))
        .limit(1)
    )
    return result.scalar_one_or_none()


async def find_sessions_by_resume(session: AsyncSession, resume_id: int) -> list[InterviewSessionEntity]:
    result = await session.execute(
        select(InterviewSessionEntity)
        .where(InterviewSessionEntity.resume_id == resume_id)
        .order_by(desc(InterviewSessionEntity.created_at))
    )
    return list(result.scalars().all())


async def save_session(session: AsyncSession, entity: InterviewSessionEntity) -> InterviewSessionEntity:
    session.add(entity)
    await session.flush()
    await session.refresh(entity)
    return entity


async def delete_session(session: AsyncSession, session_id: str):
    entity = await find_session_by_id(session, session_id)
    if entity:
        await session.delete(entity)
        await session.flush()


async def delete_sessions_by_resume(session: AsyncSession, resume_id: int):
    entities = await find_sessions_by_resume(session, resume_id)
    for e in entities:
        await session.delete(e)
    await session.flush()


async def save_answer(session: AsyncSession, entity: InterviewAnswerEntity) -> InterviewAnswerEntity:
    session.add(entity)
    await session.flush()
    await session.refresh(entity)
    return entity


async def find_answers_by_session(session: AsyncSession, session_pk: int) -> list[InterviewAnswerEntity]:
    result = await session.execute(
        select(InterviewAnswerEntity)
        .where(InterviewAnswerEntity.session_id == session_pk)
        .order_by(InterviewAnswerEntity.question_index)
    )
    return list(result.scalars().all())


async def find_answer_by_question_index(
    session: AsyncSession, session_pk: int, question_index: int
) -> InterviewAnswerEntity | None:
    result = await session.execute(
        select(InterviewAnswerEntity)
        .where(InterviewAnswerEntity.session_id == session_pk)
        .where(InterviewAnswerEntity.question_index == question_index)
    )
    return result.scalar_one_or_none()
