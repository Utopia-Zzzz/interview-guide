"""Interview Schedule data access layer."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.schedule.models import InterviewScheduleEntity


async def find_all(session: AsyncSession) -> list[InterviewScheduleEntity]:
    result = await session.execute(
        select(InterviewScheduleEntity).order_by(InterviewScheduleEntity.created_at.desc())
    )
    return list(result.scalars().all())


async def find_by_id(session: AsyncSession, schedule_id: int) -> InterviewScheduleEntity | None:
    result = await session.execute(
        select(InterviewScheduleEntity).where(InterviewScheduleEntity.id == schedule_id)
    )
    return result.scalar_one_or_none()


async def save(session: AsyncSession, entity: InterviewScheduleEntity) -> InterviewScheduleEntity:
    session.add(entity)
    await session.flush()
    await session.refresh(entity)
    return entity


async def delete_by_id(session: AsyncSession, schedule_id: int):
    entity = await find_by_id(session, schedule_id)
    if entity:
        await session.delete(entity)
        await session.flush()
