"""Interview module business logic."""

import json
import logging
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.error_code import ErrorCode
from app.common.exceptions import BusinessException
from app.infrastructure.pdf_export import export_to_pdf
from app.modules.interview.models import InterviewSessionEntity, InterviewAnswerEntity
from app.modules.interview.repository import (
    find_sessions, find_session_by_id, find_unfinished_by_resume,
    save_session, delete_session, save_answer, find_answers_by_session,
)
from app.modules.interview.schemas import (
    CreateSessionRequest, InterviewSessionDTO, InterviewQuestionDTO,
    SubmitAnswerRequest, SubmitAnswerResponse, InterviewReportDTO, CategoryScore,
)

logger = logging.getLogger(__name__)


def _flatten_graph_questions(graph_questions: list) -> list[InterviewQuestionDTO]:
    """将 LangGraph 生成的 InterviewQuestion 转换为 API 用的 InterviewQuestionDTO 扁平列表。

    InterviewQuestion 使用嵌套 followUps 结构，而 InterviewQuestionDTO 使用
    isFollowUp + parentQuestionIndex 扁平结构。
    """
    dtos: list[InterviewQuestionDTO] = []
    for q in graph_questions:
        main_idx = len(dtos)
        dtos.append(InterviewQuestionDTO(
            questionIndex=q.questionIndex,
            question=q.question,
            type=q.type,
            category=q.category,
            topicSummary=q.topicSummary,
            isFollowUp=False,
        ))
        follow_ups = getattr(q, "followUps", None) or []
        for fu in follow_ups:
            dtos.append(InterviewQuestionDTO(
                questionIndex=len(dtos),
                question=fu.question,
                type=q.type,
                category=f"{q.category}（追问）",
                topicSummary="",
                isFollowUp=True,
                parentQuestionIndex=main_idx,
            ))
    return dtos


class InterviewService:
    """Interview session management service."""

    async def list_sessions(self, session: AsyncSession) -> list[InterviewSessionDTO]:
        entities = await find_sessions(session)
        return [_entity_to_dto(e) for e in entities]

    async def create_session(
        self, db: AsyncSession, request: CreateSessionRequest
    ) -> InterviewSessionDTO:
        # Check for unfinished session with same resume
        if request.resumeId:
            existing = await find_unfinished_by_resume(db, request.resumeId)
            if existing:
                return _entity_to_dto(existing)

        # Generate questions via LangGraph
        from app.modules.interview.graphs.question_gen_graph import build_question_generation_graph

        resume_text = None
        if request.resumeId:
            from app.modules.resume.repository import find_resume_by_id
            resume = await find_resume_by_id(db, request.resumeId)
            if resume:
                resume_text = resume.resume_text

        graph = build_question_generation_graph()
        result = await graph.ainvoke({
            "session_id": "",
            "skill_id": request.skillId,
            "skill_name": "综合面试",
            "skill_description": "通用技术面试",
            "difficulty": request.difficulty,
            "resume_text": resume_text,
            "question_count": request.totalQuestions,
            "follow_up_count": 2,
            "historical_topics": [],
            "allocation": {},
        })

        graph_questions = result.get("merged_questions", [])
        questions = _flatten_graph_questions(graph_questions)
        session_id = str(uuid.uuid4())

        entity = InterviewSessionEntity(
            session_id=session_id,
            skill_id=request.skillId,
            difficulty=request.difficulty,
            resume_id=request.resumeId,
            total_questions=len(questions),
            current_question_index=0,
            status="IN_PROGRESS",
            questions_json=json.dumps([q.model_dump() for q in questions], ensure_ascii=False),
            llm_provider=request.llmProvider,
        )
        saved = await save_session(db, entity)

        return InterviewSessionDTO(
            sessionId=saved.session_id,
            resumeText=resume_text,
            totalQuestions=saved.total_questions,
            currentQuestionIndex=0,
            questions=questions,
            status=saved.status,
        )

    async def get_session(self, db: AsyncSession, session_id: str) -> InterviewSessionDTO:
        entity = await find_session_by_id(db, session_id)
        if not entity:
            raise BusinessException(ErrorCode.SESSION_NOT_FOUND)
        return _entity_to_dto(entity)

    async def get_current_question(
        self, db: AsyncSession, session_id: str
    ) -> Optional[InterviewQuestionDTO]:
        entity = await find_session_by_id(db, session_id)
        if not entity:
            raise BusinessException(ErrorCode.SESSION_NOT_FOUND)
        questions = _parse_questions(entity.questions_json)
        idx = entity.current_question_index
        if 0 <= idx < len(questions):
            return questions[idx]
        return None

    async def submit_answer(
        self, db: AsyncSession, session_id: str, request: SubmitAnswerRequest
    ) -> SubmitAnswerResponse:
        entity = await find_session_by_id(db, session_id)
        if not entity:
            raise BusinessException(ErrorCode.SESSION_NOT_FOUND)

        questions = _parse_questions(entity.questions_json)
        if request.questionIndex >= len(questions):
            raise BusinessException(ErrorCode.PARAM_ERROR, "题号超出范围")

        # Save answer
        q = questions[request.questionIndex]
        answer = InterviewAnswerEntity(
            session_id=entity.id,
            question_index=request.questionIndex,
            question=q.question,
            category=q.category,
            user_answer=request.answer,
        )
        await save_answer(db, answer)

        # Advance to next question
        entity.current_question_index = request.questionIndex + 1

        has_next = entity.current_question_index < len(questions)
        if entity.current_question_index >= len(questions):
            entity.status = "COMPLETED"
            entity.completed_at = datetime.utcnow()
            # Trigger async evaluation
            import asyncio
            asyncio.create_task(self._run_evaluation(db, session_id))

        await db.flush()

        next_q = questions[entity.current_question_index] if has_next else None
        return SubmitAnswerResponse(
            hasNextQuestion=has_next,
            nextQuestion=next_q,
            currentIndex=entity.current_question_index,
            totalQuestions=len(questions),
        )

    async def save_draft(
        self, db: AsyncSession, session_id: str, request: SubmitAnswerRequest
    ):
        entity = await find_session_by_id(db, session_id)
        if not entity:
            raise BusinessException(ErrorCode.SESSION_NOT_FOUND)
        questions = _parse_questions(entity.questions_json)
        if request.questionIndex >= len(questions):
            raise BusinessException(ErrorCode.PARAM_ERROR, "题号超出范围")
        q = questions[request.questionIndex]
        answer = InterviewAnswerEntity(
            session_id=entity.id,
            question_index=request.questionIndex,
            question=q.question,
            category=q.category,
            user_answer=request.answer,
        )
        await save_answer(db, answer)

    async def _run_evaluation(self, db: AsyncSession, session_id: str):
        """Run async evaluation via LangGraph."""
        from app.modules.interview.graphs.evaluation_graph import build_evaluation_graph
        from app.modules.interview.graphs.evaluation_graph import QaRecord

        entity = await find_session_by_id(db, session_id)
        if not entity:
            return

        await db.execute(
            __import__("sqlalchemy").update(InterviewSessionEntity)
            .where(InterviewSessionEntity.session_id == session_id)
            .values(evaluate_status="PROCESSING")
        )

        try:
            answers = await find_answers_by_session(db, entity.id)
            qa_records = [
                QaRecord(
                    question=a.question, userAnswer=a.user_answer or "",
                    category=a.category, questionIndex=a.question_index,
                )
                for a in answers
            ]

            graph = build_evaluation_graph()
            result = await graph.ainvoke({
                "session_id": session_id,
                "qa_records": qa_records,
                "batch_size": 5,
            })

            if result.get("final_report"):
                report = result["final_report"]
                entity.overall_score = report.overallScore
                entity.overall_feedback = report.overallFeedback
                entity.strengths_json = json.dumps(report.strengths, ensure_ascii=False)
                entity.improvements_json = json.dumps(report.improvements, ensure_ascii=False)
                entity.reference_answers_json = json.dumps(
                    report.referenceAnswers, ensure_ascii=False
                )
                entity.evaluate_status = "COMPLETED"
                entity.status = "EVALUATED"
                await db.flush()
                logger.info(f"Interview {session_id} evaluation complete: {report.overallScore}")
            else:
                raise Exception(result.get("error_message", "评估失败"))
        except Exception as e:
            logger.error(f"Interview {session_id} evaluation failed: {e}")
            entity.evaluate_status = "FAILED"
            entity.evaluate_error = str(e)
            await db.flush()

    async def get_report(self, db: AsyncSession, session_id: str) -> InterviewReportDTO:
        entity = await find_session_by_id(db, session_id)
        if not entity:
            raise BusinessException(ErrorCode.SESSION_NOT_FOUND)

        strengths = []
        improvements = []
        reference_answers = []
        try:
            if entity.strengths_json:
                strengths = json.loads(entity.strengths_json)
            if entity.improvements_json:
                improvements = json.loads(entity.improvements_json)
            if entity.reference_answers_json:
                reference_answers = json.loads(entity.reference_answers_json)
        except json.JSONDecodeError:
            pass

        return InterviewReportDTO(
            sessionId=entity.session_id,
            totalQuestions=entity.total_questions,
            overallScore=entity.overall_score or 0,
            overallFeedback=entity.overall_feedback or "",
            categoryScores=_parse_category_scores(entity),
            strengths=strengths,
            improvements=improvements,
            referenceAnswers=reference_answers,
        )

    async def get_session_detail(self, db: AsyncSession, session_id: str) -> dict:
        entity = await find_session_by_id(db, session_id)
        if not entity:
            raise BusinessException(ErrorCode.SESSION_NOT_FOUND)

        questions = _parse_questions(entity.questions_json)
        answers = await find_answers_by_session(db, entity.id)

        # Merge answers into questions
        for q in questions:
            a = next((a for a in answers if a.question_index == q.questionIndex), None)
            if a:
                q.userAnswer = a.user_answer
                q.score = a.score
                q.feedback = a.feedback

        strengths = []
        improvements = []
        reference_answers = []
        try:
            if entity.strengths_json:
                strengths = json.loads(entity.strengths_json)
            if entity.improvements_json:
                improvements = json.loads(entity.improvements_json)
            if entity.reference_answers_json:
                reference_answers = json.loads(entity.reference_answers_json)
        except json.JSONDecodeError:
            pass

        return {
            "id": entity.id,
            "sessionId": entity.session_id,
            "totalQuestions": entity.total_questions,
            "status": entity.status,
            "evaluateStatus": entity.evaluate_status,
            "evaluateError": entity.evaluate_error,
            "overallScore": entity.overall_score,
            "overallFeedback": entity.overall_feedback,
            "createdAt": entity.created_at.isoformat() if entity.created_at else None,
            "completedAt": entity.completed_at.isoformat() if entity.completed_at else None,
            "answers": [q.model_dump() for q in questions],
            "strengths": strengths,
            "improvements": improvements,
            "referenceAnswers": reference_answers,
        }

    async def complete_early(self, db: AsyncSession, session_id: str):
        entity = await find_session_by_id(db, session_id)
        if not entity:
            raise BusinessException(ErrorCode.SESSION_NOT_FOUND)
        entity.status = "COMPLETED"
        entity.completed_at = datetime.utcnow()
        await db.flush()
        import asyncio
        asyncio.create_task(self._run_evaluation(db, session_id))

    async def export_report_pdf(self, db: AsyncSession, session_id: str) -> tuple[bytes, str]:
        report = await self.get_report(db, session_id)
        html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>面试报告</title>
<style>body{{font-family:sans-serif;max-width:800px;margin:0 auto;padding:20px}}
h1{{color:#1a73e8}}.score{{font-size:48px;color:#1a73e8;text-align:center}}
.strength{{background:#e8f5e9;padding:8px;margin:4px 0}}
.improvement{{background:#fff3e0;padding:8px;margin:4px 0}}</style></head>
<body><h1>面试评估报告</h1><div class="score">{report.overallScore}/100</div>
<h2>总体评价</h2><p>{report.overallFeedback}</p>
<h2>优势</h2>{"".join(f'<div class="strength">{s}</div>' for s in report.strengths)}
<h2>改进建议</h2>{"".join(f'<div class="improvement">{i}</div>' for i in report.improvements)}
</body></html>"""
        pdf_bytes = await export_to_pdf(html)
        return pdf_bytes, f"面试报告_{session_id}.pdf"

    async def delete_session(self, db: AsyncSession, session_id: str):
        await delete_session(db, session_id)


def _entity_to_dto(entity: InterviewSessionEntity) -> InterviewSessionDTO:
    questions = _parse_questions(entity.questions_json)
    return InterviewSessionDTO(
        sessionId=entity.session_id,
        skillId=entity.skill_id,
        difficulty=entity.difficulty,
        resumeId=entity.resume_id,
        totalQuestions=entity.total_questions,
        currentQuestionIndex=entity.current_question_index,
        status=entity.status,
        evaluateStatus=entity.evaluate_status,
        evaluateError=entity.evaluate_error,
        overallScore=entity.overall_score,
        overallFeedback=entity.overall_feedback,
        createdAt=entity.created_at,
        completedAt=entity.completed_at,
        questions=questions,
    )


def _parse_questions(questions_json: str | None) -> list[InterviewQuestionDTO]:
    if not questions_json:
        return []
    try:
        data = json.loads(questions_json)
        return [InterviewQuestionDTO(**q) for q in data]
    except (json.JSONDecodeError, TypeError):
        return []


def _parse_category_scores(entity: InterviewSessionEntity) -> list[CategoryScore]:
    """Parse category scores from entity's category_scores_json or compute from answers."""
    try:
        if entity.category_scores_json:
            data = json.loads(entity.category_scores_json)
            if isinstance(data, list):
                return [CategoryScore(**item) for item in data]
            if isinstance(data, dict):
                return [
                    CategoryScore(category=k, score=v)
                    for k, v in data.items()
                ]
    except (json.JSONDecodeError, TypeError):
        pass
    return []


interview_service = InterviewService()
