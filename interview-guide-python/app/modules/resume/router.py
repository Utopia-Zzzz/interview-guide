"""Resume REST API router — matches Java ResumeController interface exactly."""

from urllib.parse import quote

from fastapi import APIRouter, Depends, UploadFile, File
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.result import Result
from app.common.rate_limit import rate_limit
from app.infrastructure.database import get_db
from app.modules.resume.schemas import ResumeListItem, ResumeDetail, UploadResponse, ResumeStats
from app.modules.resume.service import resume_service

router = APIRouter(prefix="/api/resumes", tags=["简历管理"])


@router.post("/upload")
@rate_limit(max_requests=5, window_seconds=1, dimension="global")
@rate_limit(max_requests=5, window_seconds=1, dimension="ip")
async def upload_and_analyze(
    file: UploadFile = File(...), session: AsyncSession = Depends(get_db)
) -> Result[UploadResponse]:
    result = await resume_service.upload_and_analyze(session, file)
    if result.duplicate:
        return Result.success("检测到相同简历，已返回历史分析结果", result)
    return Result.success(data=result)


@router.get("")
async def get_all_resumes(session: AsyncSession = Depends(get_db)) -> Result[list[ResumeListItem]]:
    resumes = await resume_service.get_all_resumes(session)
    return Result.success(data=resumes)


@router.get("/{resume_id}/detail")
async def get_resume_detail(
    resume_id: int, session: AsyncSession = Depends(get_db)
) -> Result[ResumeDetail]:
    detail = await resume_service.get_resume_detail(session, resume_id)
    return Result.success(data=detail)


@router.get("/{resume_id}/export")
async def export_analysis_pdf(
    resume_id: int, session: AsyncSession = Depends(get_db)
):
    pdf_bytes, filename = await resume_service.export_analysis_pdf(session, resume_id)
    encoded_filename = quote(filename)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}",
        },
    )


@router.delete("/{resume_id}")
async def delete_resume(
    resume_id: int, session: AsyncSession = Depends(get_db)
) -> Result[None]:
    await resume_service.delete_resume(session, resume_id)
    return Result.success()


@router.post("/{resume_id}/reanalyze")
@rate_limit(max_requests=2, window_seconds=1, dimension="global")
@rate_limit(max_requests=2, window_seconds=1, dimension="ip")
async def reanalyze(
    resume_id: int, session: AsyncSession = Depends(get_db)
) -> Result[None]:
    await resume_service.reanalyze(session, resume_id)
    return Result.success()


@router.get("/statistics")
async def get_statistics(session: AsyncSession = Depends(get_db)) -> Result[ResumeStats]:
    stats = await resume_service.get_statistics(session)
    return Result.success(data=stats)


@router.get("/health")
async def health() -> Result[dict]:
    return Result.success(data=await resume_service.health())
