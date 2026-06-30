"""Resume module data access layer."""

from sqlalchemy import select, update, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.resume.models import ResumeEntity, ResumeAnalysisEntity


async def find_all_resumes(session: AsyncSession) -> list[ResumeEntity]:
    result = await session.execute(
        select(ResumeEntity).order_by(desc(ResumeEntity.uploaded_at))
    )
    return list(result.scalars().all())


async def find_resume_by_id(session: AsyncSession, resume_id: int) -> ResumeEntity | None:
    result = await session.execute(
        select(ResumeEntity).where(ResumeEntity.id == resume_id)
    )
    return result.scalar_one_or_none()


async def find_resume_by_hash(session: AsyncSession, file_hash: str) -> ResumeEntity | None:
    result = await session.execute(
        select(ResumeEntity).where(ResumeEntity.file_hash == file_hash)
    )
    return result.scalar_one_or_none()


async def save_resume(session: AsyncSession, entity: ResumeEntity) -> ResumeEntity:
    session.add(entity)
    await session.flush()
    await session.refresh(entity)
    return entity


async def delete_resume(session: AsyncSession, resume_id: int):
    entity = await find_resume_by_id(session, resume_id)
    if entity:
        await session.delete(entity)
        await session.flush()


async def update_analyze_status(
    session: AsyncSession, resume_id: int, status: str, error: str | None = None
):
    values = {"analyze_status": status}
    if error is not None:
        values["analyze_error"] = error
    await session.execute(
        update(ResumeEntity).where(ResumeEntity.id == resume_id).values(**values)
    )


async def find_analyses_by_resume_id(session: AsyncSession, resume_id: int) -> list[ResumeAnalysisEntity]:
    result = await session.execute(
        select(ResumeAnalysisEntity)
        .where(ResumeAnalysisEntity.resume_id == resume_id)
        .order_by(desc(ResumeAnalysisEntity.analyzed_at))
    )
    return list(result.scalars().all())


async def find_latest_analysis(session: AsyncSession, resume_id: int) -> ResumeAnalysisEntity | None:
    result = await session.execute(
        select(ResumeAnalysisEntity)
        .where(ResumeAnalysisEntity.resume_id == resume_id)
        .order_by(desc(ResumeAnalysisEntity.analyzed_at))
        .limit(1)
    )
    return result.scalar_one_or_none()


async def save_analysis(session: AsyncSession, entity: ResumeAnalysisEntity) -> ResumeAnalysisEntity:
    session.add(entity)
    await session.flush()
    await session.refresh(entity)
    return entity


async def get_resume_count(session: AsyncSession) -> int:
    result = await session.execute(select(func.count()).select_from(ResumeEntity))
    return result.scalar() or 0
