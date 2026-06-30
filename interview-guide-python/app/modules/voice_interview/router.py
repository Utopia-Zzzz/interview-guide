"""Voice Interview REST API router — matches Java VoiceInterviewController."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.result import Result
from app.infrastructure.database import get_db
from app.modules.voice_interview.schemas import (
    CreateSessionRequest, SessionResponse, SessionMeta,
    InterviewMessage, EvaluationStatusResponse, VoiceEvaluationDetail,
)

router = APIRouter(prefix="/api/voice-interview", tags=["语音面试"])


@router.post("/sessions")
async def create_session(
    request: CreateSessionRequest, session: AsyncSession = Depends(get_db)
) -> Result[SessionResponse]:
    import uuid
    session_id = str(uuid.uuid4())
    return Result.success(data=SessionResponse(
        sessionId=session_id,
        currentPhase="INTRO",
        status="IN_PROGRESS",
        plannedDuration=request.plannedDuration,
    ))


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: str, db: AsyncSession = Depends(get_db)
) -> Result[SessionResponse]:
    from app.modules.voice_interview.repository import find_by_session_id
    entity = await find_by_session_id(db, session_id)
    if entity:
        return Result.success(data=SessionResponse(
            sessionId=entity.session_id,
            currentPhase=entity.current_phase,
            status=entity.status,
            startTime=entity.started_at,
            plannedDuration=entity.planned_duration,
        ))
    return Result.success(data=SessionResponse(
        sessionId=session_id,
        status="IN_PROGRESS",
    ))


@router.get("/sessions")
async def list_sessions(db: AsyncSession = Depends(get_db)) -> Result[list[SessionMeta]]:
    from app.modules.voice_interview.repository import find_all_sessions
    entities = await find_all_sessions(db)
    items = [
        SessionMeta(
            sessionId=e.session_id,
            status=e.status,
            currentPhase=e.current_phase,
            createdAt=e.started_at,
            actualDuration=e.actual_duration,
            evaluateStatus=e.evaluate_status,
        )
        for e in entities
    ]
    return Result.success(data=items)


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[None]:
    from app.modules.voice_interview.repository import delete_by_session_id
    await delete_by_session_id(db, session_id)
    return Result.success()


@router.get("/sessions/{session_id}/messages")
async def get_messages(
    session_id: str, db: AsyncSession = Depends(get_db)
) -> Result[list[InterviewMessage]]:
    from app.modules.voice_interview.repository import find_messages_by_session_id
    messages = await find_messages_by_session_id(db, session_id)
    items = [
        InterviewMessage(
            id=m.id,
            sessionId=session_id,
            messageType=m.message_type,
            phase=m.phase,
            userRecognizedText=m.user_recognized_text,
            aiGeneratedText=m.ai_generated_text,
            timestamp=m.created_at,
            sequenceNum=m.sequence_num,
        )
        for m in messages
    ]
    return Result.success(data=items)


@router.get("/sessions/{session_id}/evaluation")
async def get_evaluation(
    session_id: str, db: AsyncSession = Depends(get_db)
) -> Result[EvaluationStatusResponse]:
    from app.modules.voice_interview.repository import find_by_session_id
    entity = await find_by_session_id(db, session_id)
    if entity:
        return Result.success(data=EvaluationStatusResponse(
            evaluateStatus=entity.evaluate_status,
        ))
    return Result.success(data=EvaluationStatusResponse())


@router.post("/sessions/{session_id}/evaluation")
async def trigger_evaluation(
    session_id: str, db: AsyncSession = Depends(get_db)
) -> Result[None]:
    return Result.success()


@router.post("/sessions/{session_id}/end")
async def end_session(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[None]:
    from datetime import datetime
    from app.modules.voice_interview.repository import find_by_session_id
    entity = await find_by_session_id(db, session_id)
    if entity:
        entity.status = "COMPLETED"
        entity.ended_at = datetime.utcnow()
        await db.flush()
    return Result.success()


@router.put("/sessions/{session_id}/pause")
async def pause_session(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[None]:
    return Result.success()


@router.put("/sessions/{session_id}/resume")
async def resume_session(session_id: str, db: AsyncSession = Depends(get_db)) -> Result[None]:
    return Result.success()
