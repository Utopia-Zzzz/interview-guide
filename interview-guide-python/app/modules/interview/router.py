"""Interview REST API router — matches Java InterviewController interface."""

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.result import Result
from app.common.rate_limit import rate_limit
from app.infrastructure.database import get_db
from app.modules.interview.schemas import (
    CreateSessionRequest, InterviewSessionDTO, InterviewQuestionDTO,
    SubmitAnswerRequest, SubmitAnswerResponse, InterviewReportDTO,
)
from app.modules.interview.service import interview_service

router = APIRouter(prefix="/api/interview", tags=["面试管理"])


@router.get("/sessions")
async def list_sessions(session: AsyncSession = Depends(get_db)) -> Result[list[InterviewSessionDTO]]:
    sessions = await interview_service.list_sessions(session)
    return Result.success(data=sessions)


@router.post("/sessions")
@rate_limit(max_requests=5, window_seconds=1, dimension="global")
@rate_limit(max_requests=5, window_seconds=1, dimension="ip")
async def create_session(
    request: CreateSessionRequest, session: AsyncSession = Depends(get_db)
) -> Result[InterviewSessionDTO]:
    result = await interview_service.create_session(session, request)
    return Result.success(data=result)


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: str, db: AsyncSession = Depends(get_db)
) -> Result[InterviewSessionDTO]:
    result = await interview_service.get_session(db, session_id)
    return Result.success(data=result)


@router.get("/sessions/{session_id}/question")
async def get_current_question(
    session_id: str, db: AsyncSession = Depends(get_db)
) -> Result[InterviewQuestionDTO]:
    question = await interview_service.get_current_question(db, session_id)
    return Result.success(data=question)


@router.post("/sessions/{session_id}/answers")
@rate_limit(max_requests=10, window_seconds=1, dimension="global")
async def submit_answer(
    session_id: str, request: SubmitAnswerRequest, db: AsyncSession = Depends(get_db)
) -> Result[SubmitAnswerResponse]:
    result = await interview_service.submit_answer(db, session_id, request)
    return Result.success(data=result)


@router.put("/sessions/{session_id}/answers")
async def save_answer_draft(
    session_id: str, request: SubmitAnswerRequest, db: AsyncSession = Depends(get_db)
) -> Result[None]:
    await interview_service.save_draft(db, session_id, request)
    return Result.success()


@router.get("/sessions/{session_id}/report")
async def get_report(
    session_id: str, db: AsyncSession = Depends(get_db)
) -> Result[InterviewReportDTO]:
    report = await interview_service.get_report(db, session_id)
    return Result.success(data=report)


@router.get("/sessions/{session_id}/details")
async def get_session_detail(
    session_id: str, db: AsyncSession = Depends(get_db)
) -> Result[dict]:
    detail = await interview_service.get_session_detail(db, session_id)
    return Result.success(data=detail)


@router.get("/sessions/{session_id}/export")
async def export_report_pdf(session_id: str, db: AsyncSession = Depends(get_db)):
    pdf_bytes, filename = await interview_service.export_report_pdf(db, session_id)
    from urllib.parse import quote
    return Response(
        content=pdf_bytes, media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


@router.post("/sessions/{session_id}/complete")
async def complete_early(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[None]:
    await interview_service.complete_early(db, session_id)
    return Result.success()


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[None]:
    await interview_service.delete_session(db, session_id)
    return Result.success()


@router.get("/sessions/unfinished/{resume_id}")
async def find_unfinished_session(
    resume_id: int, db: AsyncSession = Depends(get_db)
) -> Result[InterviewSessionDTO | None]:
    from app.modules.interview.repository import find_unfinished_by_resume
    entity = await find_unfinished_by_resume(db, resume_id)
    if entity:
        from app.modules.interview.service import _entity_to_dto
        return Result.success(data=_entity_to_dto(entity))
    return Result.success(data=None)
