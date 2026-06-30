"""Voice Interview REST API router — matches Java VoiceInterviewController."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.result import Result
from app.infrastructure.database import get_db

router = APIRouter(prefix="/api/voice-interview", tags=["语音面试"])


@router.post("/sessions")
async def create_session(request: dict, session: AsyncSession = Depends(get_db)) -> Result[dict]:
    return Result.success(data={"sessionId": "new-session-id"})


@router.get("/sessions/{session_id}")
async def get_session(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[dict]:
    return Result.success(data={"sessionId": session_id, "status": "IN_PROGRESS"})


@router.get("/sessions")
async def list_sessions(db: AsyncSession = Depends(get_db)) -> Result[list]:
    return Result.success(data=[])


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[None]:
    return Result.success()


@router.get("/sessions/{session_id}/messages")
async def get_messages(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[list]:
    return Result.success(data=[])


@router.get("/sessions/{session_id}/evaluation")
async def get_evaluation(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[dict]:
    return Result.success(data={"status": "PENDING"})


@router.post("/sessions/{session_id}/evaluation")
async def trigger_evaluation(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[None]:
    return Result.success()


@router.post("/sessions/{session_id}/end")
async def end_session(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[None]:
    return Result.success()


@router.put("/sessions/{session_id}/pause")
async def pause_session(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[None]:
    return Result.success()


@router.put("/sessions/{session_id}/resume")
async def resume_session(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[None]:
    return Result.success()
