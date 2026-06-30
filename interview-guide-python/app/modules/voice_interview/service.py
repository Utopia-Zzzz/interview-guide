"""Voice Interview business logic.

Manages voice interview sessions: create, pause, resume, end, evaluate.
"""

import logging
import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.error_code import ErrorCode
from app.common.exceptions import BusinessException
from app.modules.voice_interview.models import VoiceInterviewSessionEntity
from app.modules.voice_interview.repository import (
    find_all_sessions,
    find_by_session_id,
    save_session,
    delete_by_session_id,
    find_messages_by_session_id,
)
from app.modules.voice_interview.schemas import (
    CreateSessionRequest,
    SessionResponse,
    SessionMeta,
    InterviewMessage,
    EvaluationStatusResponse,
)

logger = logging.getLogger(__name__)


def _entity_to_session_response(entity: VoiceInterviewSessionEntity) -> SessionResponse:
    return SessionResponse(
        sessionId=entity.session_id,
        currentPhase=entity.current_phase,
        status=entity.status,
        startTime=entity.started_at,
        plannedDuration=entity.planned_duration,
    )


def _entity_to_session_meta(entity: VoiceInterviewSessionEntity) -> SessionMeta:
    return SessionMeta(
        sessionId=entity.session_id,
        status=entity.status,
        currentPhase=entity.current_phase,
        createdAt=entity.started_at,
        actualDuration=entity.actual_duration,
        evaluateStatus=entity.evaluate_status,
    )


def _entity_to_interview_message(
    entity, session_id: str
) -> InterviewMessage:
    return InterviewMessage(
        id=entity.id,
        sessionId=session_id,
        messageType=entity.message_type,
        phase=entity.phase,
        userRecognizedText=entity.user_recognized_text,
        aiGeneratedText=entity.ai_generated_text,
        timestamp=entity.created_at,
        sequenceNum=entity.sequence_num,
    )


class VoiceInterviewService:
    """Voice interview session management service."""

    async def list_sessions(self, db: AsyncSession) -> list[SessionMeta]:
        entities = await find_all_sessions(db)
        return [_entity_to_session_meta(e) for e in entities]

    async def create_session(
        self, db: AsyncSession, request: CreateSessionRequest
    ) -> SessionResponse:
        session_id = str(uuid.uuid4())
        entity = VoiceInterviewSessionEntity(
            session_id=session_id,
            skill_id=request.skillId,
            difficulty=request.difficulty,
            resume_id=request.resumeId,
            planned_duration=request.plannedDuration,
            llm_provider=request.llmProvider,
        )
        saved = await save_session(db, entity)
        logger.info(f"Voice interview session created: {session_id}")
        return _entity_to_session_response(saved)

    async def get_session(self, db: AsyncSession, session_id: str) -> SessionResponse:
        entity = await find_by_session_id(db, session_id)
        if not entity:
            raise BusinessException(ErrorCode.SESSION_NOT_FOUND, f"会话 {session_id} 不存在")
        return _entity_to_session_response(entity)

    async def end_session(self, db: AsyncSession, session_id: str):
        entity = await find_by_session_id(db, session_id)
        if not entity:
            raise BusinessException(ErrorCode.SESSION_NOT_FOUND, f"会话 {session_id} 不存在")
        entity.status = "COMPLETED"
        entity.ended_at = datetime.utcnow()
        await db.flush()
        logger.info(f"Voice interview session ended: {session_id}")

    async def pause_session(self, db: AsyncSession, session_id: str):
        entity = await find_by_session_id(db, session_id)
        if not entity:
            raise BusinessException(ErrorCode.SESSION_NOT_FOUND, f"会话 {session_id} 不存在")
        entity.status = "PAUSED"
        await db.flush()
        logger.info(f"Voice interview session paused: {session_id}")

    async def resume_session(self, db: AsyncSession, session_id: str) -> SessionResponse:
        entity = await find_by_session_id(db, session_id)
        if not entity:
            raise BusinessException(ErrorCode.SESSION_NOT_FOUND, f"会话 {session_id} 不存在")
        entity.status = "IN_PROGRESS"
        await db.flush()
        logger.info(f"Voice interview session resumed: {session_id}")
        return _entity_to_session_response(entity)

    async def trigger_evaluation(
        self, db: AsyncSession, session_id: str
    ) -> EvaluationStatusResponse:
        entity = await find_by_session_id(db, session_id)
        if not entity:
            raise BusinessException(ErrorCode.SESSION_NOT_FOUND, f"会话 {session_id} 不存在")
        entity.evaluate_status = "PROCESSING"
        await db.flush()
        logger.info(f"Voice interview evaluation triggered: {session_id}")
        return EvaluationStatusResponse(evaluateStatus="PROCESSING")

    async def get_evaluation(
        self, db: AsyncSession, session_id: str
    ) -> EvaluationStatusResponse:
        entity = await find_by_session_id(db, session_id)
        if not entity:
            return EvaluationStatusResponse()
        return EvaluationStatusResponse(
            evaluateStatus=entity.evaluate_status,
        )

    async def get_messages(
        self, db: AsyncSession, session_id: str
    ) -> list[InterviewMessage]:
        messages = await find_messages_by_session_id(db, session_id)
        return [_entity_to_interview_message(m, session_id) for m in messages]

    async def delete_session(self, db: AsyncSession, session_id: str):
        await delete_by_session_id(db, session_id)
        logger.info(f"Voice interview session deleted: {session_id}")


# Singleton service instance
voice_interview_service = VoiceInterviewService()
