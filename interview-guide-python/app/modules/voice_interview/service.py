"""Voice Interview business logic.

Manages voice interview sessions: create, pause, resume, end, evaluate.
"""

import json
import logging
import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.error_code import ErrorCode
from app.common.exceptions import BusinessException
from app.modules.voice_interview.models import (
    VoiceInterviewSessionEntity,
    VoiceInterviewEvaluationEntity,
)
from app.modules.voice_interview.repository import (
    find_all_sessions,
    find_by_session_id,
    save_session,
    delete_by_session_id,
    find_messages_by_session_id,
    find_evaluation_by_session_db_id,
    save_evaluation,
    delete_evaluation_by_session_db_id,
)
from app.modules.voice_interview.schemas import (
    CreateSessionRequest,
    SessionResponse,
    SessionMeta,
    InterviewMessage,
    EvaluationStatusResponse,
    VoiceEvaluationDetail,
    VoiceAnswerDetail,
)

logger = logging.getLogger(__name__)


def _entity_to_session_response(entity: VoiceInterviewSessionEntity) -> SessionResponse:
    return SessionResponse(
        sessionId=entity.session_id,
        roleType=entity.role_type,
        currentPhase=entity.current_phase,
        status=entity.status,
        startTime=entity.started_at,
        plannedDuration=entity.planned_duration,
    )


def _entity_to_session_meta(entity: VoiceInterviewSessionEntity) -> SessionMeta:
    return SessionMeta(
        sessionId=entity.session_id,
        roleType=entity.role_type,
        status=entity.status,
        currentPhase=entity.current_phase,
        createdAt=entity.created_at,
        updatedAt=entity.updated_at,
        actualDuration=entity.actual_duration,
        evaluateStatus=entity.evaluate_status,
        evaluateError=entity.evaluate_error,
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
            role_type=request.roleType or "TECH",
            skill_id=request.skillId,
            difficulty=request.difficulty,
            custom_jd_text=request.customJdText,
            resume_id=request.resumeId,
            intro_enabled=request.introEnabled if request.introEnabled is not None else True,
            tech_enabled=request.techEnabled if request.techEnabled is not None else True,
            project_enabled=request.projectEnabled if request.projectEnabled is not None else True,
            hr_enabled=request.hrEnabled if request.hrEnabled is not None else True,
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

        # 如果已经完成，直接返回缓存结果
        if entity.evaluate_status == "COMPLETED":
            return await self.get_evaluation(db, session_id)

        # 如果正在处理中，返回当前状态
        if entity.evaluate_status == "PROCESSING":
            return EvaluationStatusResponse(evaluateStatus="PROCESSING")

        entity.evaluate_status = "PROCESSING"
        await db.flush()

        try:
            # 获取对话消息
            messages = await find_messages_by_session_id(db, session_id)
            from app.modules.voice_interview.graphs.evaluation_graph import (
                VoiceMessage, build_voice_evaluation_graph,
            )

            transcript = [
                VoiceMessage(
                    messageType=m.message_type,
                    userRecognizedText=m.user_recognized_text,
                    aiGeneratedText=m.ai_generated_text,
                    phase=m.phase,
                    sequenceNum=m.sequence_num,
                )
                for m in messages
            ]

            graph = build_voice_evaluation_graph()
            result_state = await graph.ainvoke({
                "session_id": session_id,
                "transcript": transcript,
            })

            report = result_state.get("report")
            status = result_state.get("status", "FAILED")

            if status == "COMPLETED" and report:
                eval_entity = VoiceInterviewEvaluationEntity(
                    session_id=entity.id,
                    overall_score=report.overallScore,
                    overall_feedback=report.overallFeedback,
                    question_evaluations_json=json.dumps(
                        report.questionEvaluations, ensure_ascii=False
                    ) if report.questionEvaluations else None,
                    strengths_json=json.dumps(
                        report.strengths, ensure_ascii=False
                    ) if report.strengths else None,
                    improvements_json=json.dumps(
                        report.improvements, ensure_ascii=False
                    ) if report.improvements else None,
                    reference_answers_json=json.dumps(
                        report.referenceAnswers, ensure_ascii=False
                    ) if report.referenceAnswers else None,
                    interviewer_role=entity.role_type,
                    interview_date=entity.started_at,
                )
                await save_evaluation(db, eval_entity)
                entity.evaluate_status = "COMPLETED"
                await db.flush()

                return await self.get_evaluation(db, session_id)
            else:
                error_msg = result_state.get("error_message", "评估失败")
                entity.evaluate_status = "FAILED"
                entity.evaluate_error = error_msg[:500]
                await db.flush()
                return EvaluationStatusResponse(
                    evaluateStatus="FAILED", evaluateError=error_msg[:500]
                )
        except Exception as e:
            logger.error(f"Voice evaluation failed for {session_id}: {e}")
            entity.evaluate_status = "FAILED"
            entity.evaluate_error = str(e)[:500]
            await db.flush()
            return EvaluationStatusResponse(
                evaluateStatus="FAILED", evaluateError=str(e)[:500]
            )

    async def get_evaluation(
        self, db: AsyncSession, session_id: str
    ) -> EvaluationStatusResponse:
        entity = await find_by_session_id(db, session_id)
        if not entity:
            return EvaluationStatusResponse()

        response = EvaluationStatusResponse(
            evaluateStatus=entity.evaluate_status,
            evaluateError=entity.evaluate_error,
        )

        if entity.evaluate_status == "COMPLETED":
            eval_entity = await find_evaluation_by_session_db_id(db, entity.id)
            if eval_entity:
                answers = []
                if eval_entity.question_evaluations_json:
                    try:
                        qa_list = json.loads(eval_entity.question_evaluations_json)
                        for i, qa in enumerate(qa_list):
                            answers.append(VoiceAnswerDetail(
                                questionIndex=i,
                                question=qa.get("question", ""),
                                category=qa.get("category", ""),
                                userAnswer=qa.get("userAnswer", ""),
                                score=qa.get("score"),
                                feedback=qa.get("feedback"),
                                referenceAnswer=qa.get("referenceAnswer"),
                                keyPoints=qa.get("keyPoints", []),
                            ))
                    except json.JSONDecodeError:
                        pass

                strengths = []
                if eval_entity.strengths_json:
                    try:
                        strengths = json.loads(eval_entity.strengths_json)
                    except json.JSONDecodeError:
                        pass

                improvements = []
                if eval_entity.improvements_json:
                    try:
                        improvements = json.loads(eval_entity.improvements_json)
                    except json.JSONDecodeError:
                        pass

                response.evaluation = VoiceEvaluationDetail(
                    sessionId=session_id,
                    totalQuestions=len(answers),
                    overallScore=eval_entity.overall_score or 0,
                    overallFeedback=eval_entity.overall_feedback or "",
                    strengths=strengths,
                    improvements=improvements,
                    answers=answers,
                )

        return response

    async def get_messages(
        self, db: AsyncSession, session_id: str
    ) -> list[InterviewMessage]:
        messages = await find_messages_by_session_id(db, session_id)
        return [_entity_to_interview_message(m, session_id) for m in messages]

    async def delete_session(self, db: AsyncSession, session_id: str):
        entity = await find_by_session_id(db, session_id)
        if entity:
            await delete_evaluation_by_session_db_id(db, entity.id)
        await delete_by_session_id(db, session_id)
        logger.info(f"Voice interview session deleted: {session_id}")


# Singleton service instance
voice_interview_service = VoiceInterviewService()
