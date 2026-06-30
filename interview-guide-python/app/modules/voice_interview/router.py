"""Voice Interview REST API router — matches Java VoiceInterviewController."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.result import Result
from app.infrastructure.database import get_db
from app.modules.voice_interview.schemas import (
    CreateSessionRequest, SessionResponse, SessionMeta,
    InterviewMessage, EvaluationStatusResponse,
)
from app.modules.voice_interview.service import voice_interview_service

router = APIRouter(prefix="/api/voice-interview", tags=["语音面试"])


@router.post("/sessions")
async def create_session(
    request: CreateSessionRequest, db: AsyncSession = Depends(get_db)
) -> Result[SessionResponse]:
    result = await voice_interview_service.create_session(db, request)
    return Result.success(data=result)


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: str, db: AsyncSession = Depends(get_db)
) -> Result[SessionResponse]:
    result = await voice_interview_service.get_session(db, session_id)
    return Result.success(data=result)


@router.get("/sessions")
async def list_sessions(db: AsyncSession = Depends(get_db)) -> Result[list[SessionMeta]]:
    items = await voice_interview_service.list_sessions(db)
    return Result.success(data=items)


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[None]:
    await voice_interview_service.delete_session(db, session_id)
    return Result.success()


@router.get("/sessions/{session_id}/messages")
async def get_messages(
    session_id: str, db: AsyncSession = Depends(get_db)
) -> Result[list[InterviewMessage]]:
    messages = await voice_interview_service.get_messages(db, session_id)
    return Result.success(data=messages)


@router.get("/sessions/{session_id}/evaluation")
async def get_evaluation(
    session_id: str, db: AsyncSession = Depends(get_db)
) -> Result[EvaluationStatusResponse]:
    result = await voice_interview_service.get_evaluation(db, session_id)
    return Result.success(data=result)


@router.post("/sessions/{session_id}/evaluation")
async def trigger_evaluation(
    session_id: str, db: AsyncSession = Depends(get_db)
) -> Result[EvaluationStatusResponse]:
    result = await voice_interview_service.trigger_evaluation(db, session_id)
    return Result.success(data=result)


@router.post("/sessions/{session_id}/end")
async def end_session(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[None]:
    await voice_interview_service.end_session(db, session_id)
    return Result.success()


@router.put("/sessions/{session_id}/pause")
async def pause_session(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[None]:
    await voice_interview_service.pause_session(db, session_id)
    return Result.success()


@router.put("/sessions/{session_id}/resume")
async def resume_session(
    session_id: str, db: AsyncSession = Depends(get_db)
) -> Result[SessionResponse]:
    result = await voice_interview_service.resume_session(db, session_id)
    return Result.success(data=result)
