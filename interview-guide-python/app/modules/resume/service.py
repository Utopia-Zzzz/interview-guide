"""Resume module business logic — upload, analyze, history, export, delete."""

import json
import logging
from datetime import datetime
from typing import Optional

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.error_code import ErrorCode
from app.common.exceptions import BusinessException
from app.infrastructure.file_storage import upload_file as s3_upload, delete_file as s3_delete
from app.infrastructure.file_parser import parse_document, calculate_file_hash, SUPPORTED_TYPES
from app.infrastructure.pdf_export import export_to_pdf
from app.modules.resume.models import ResumeEntity, ResumeAnalysisEntity
from app.modules.resume.repository import (
    find_all_resumes,
    find_resume_by_id,
    find_resume_by_hash,
    save_resume,
    delete_resume,
    update_analyze_status,
    find_analyses_by_resume_id,
    find_latest_analysis,
    save_analysis,
    get_resume_count,
)
from app.modules.resume.schemas import (
    ResumeListItem,
    ResumeDetail,
    AnalysisItem,
    InterviewItem,
    UploadResponse,
    StorageInfo,
    ScoreDetail,
    Suggestion,
    ResumeAnalysisResponse,
    ResumeStats,
)

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


def _build_analysis_response(entity: ResumeAnalysisEntity) -> ResumeAnalysisResponse:
    """Convert a ResumeAnalysisEntity to ResumeAnalysisResponse."""
    strengths = []
    suggestions = []
    try:
        if entity.strengths_json:
            strengths = json.loads(entity.strengths_json)
        if entity.suggestions_json:
            raw_suggestions = json.loads(entity.suggestions_json)
            suggestions = [Suggestion(**s) for s in raw_suggestions]
    except (json.JSONDecodeError, TypeError):
        pass

    return ResumeAnalysisResponse(
        overallScore=entity.overall_score,
        scoreDetail=ScoreDetail(
            contentScore=entity.content_score,
            structureScore=entity.structure_score,
            skillMatchScore=entity.skill_match_score,
            expressionScore=entity.expression_score,
            projectScore=entity.project_score,
        ),
        summary=entity.summary,
        strengths=strengths,
        suggestions=suggestions,
        originalText="",
    )


def _format_file_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / 1024 / 1024:.1f} MB"


class ResumeService:
    """Resume management service."""

    async def upload_and_analyze(self, session: AsyncSession, file: UploadFile) -> UploadResponse:
        # Validate file
        if not file.filename:
            raise BusinessException(ErrorCode.PARAM_ERROR, "文件名为空")

        content = await file.read()
        if len(content) > MAX_FILE_SIZE:
            raise BusinessException(ErrorCode.FILE_TOO_LARGE,
                f"文件大小 {_format_file_size(len(content))} 超过限制 10MB")

        content_type = file.content_type or "application/octet-stream"
        if content_type not in SUPPORTED_TYPES:
            raise BusinessException(ErrorCode.FILE_TYPE_NOT_SUPPORTED,
                f"不支持的文件类型: {content_type}")

        # Dedup check
        file_hash = await calculate_file_hash(content)
        existing = await find_resume_by_hash(session, file_hash)
        if existing:
            latest = await find_latest_analysis(session, existing.id)
            return UploadResponse(
                analysis=_build_analysis_response(latest) if latest else None,
                storage=StorageInfo(
                    fileKey=existing.storage_key,
                    fileUrl=existing.storage_url or "",
                    resumeId=existing.id,
                ),
                duplicate=True,
                message="检测到相同简历，已返回历史分析结果",
            )

        # Parse text
        try:
            resume_text = await parse_document(content, content_type)
        except Exception as e:
            raise BusinessException(ErrorCode.FILE_PARSE_FAILED, str(e))

        if not resume_text or not resume_text.strip():
            raise BusinessException(ErrorCode.FILE_PARSE_FAILED, "无法从文件中提取文本内容")

        # Upload to S3
        try:
            storage_key, storage_url = await s3_upload(content, content_type, file.filename)
        except Exception as e:
            raise BusinessException(ErrorCode.FILE_UPLOAD_FAILED, str(e))

        # Save to DB
        entity = ResumeEntity(
            file_hash=file_hash,
            original_filename=file.filename,
            file_size=len(content),
            content_type=content_type,
            storage_key=storage_key,
            storage_url=storage_url,
            resume_text=resume_text,
            analyze_status="PENDING",
        )
        saved = await save_resume(session, entity)

        # Trigger async analysis via LangGraph (non-blocking)
        import asyncio
        asyncio.create_task(self._run_analysis(saved.id, resume_text))

        return UploadResponse(
            analysis=None,
            storage=StorageInfo(
                fileKey=storage_key,
                fileUrl=storage_url,
                resumeId=saved.id,
            ),
            duplicate=False,
        )

    async def _run_analysis(self, resume_id: int, resume_text: str):
        """Run resume analysis asynchronously via LangGraph."""
        from app.modules.resume.graphs.analysis_graph import build_resume_analysis_graph
        from app.infrastructure.database import AsyncSessionLocal

        async with AsyncSessionLocal() as session:
            await update_analyze_status(session, resume_id, "PROCESSING")
            try:
                graph = build_resume_analysis_graph()
                result = await graph.ainvoke({
                    "resume_id": resume_id,
                    "resume_text": resume_text,
                })

                if result.get("status") == "COMPLETED" and result.get("analysis_result"):
                    ar = result["analysis_result"]
                    analysis = ResumeAnalysisEntity(
                        resume_id=resume_id,
                        overall_score=ar.overallScore,
                        content_score=ar.scoreDetail.contentScore,
                        structure_score=ar.scoreDetail.structureScore,
                        skill_match_score=ar.scoreDetail.skillMatchScore,
                        expression_score=ar.scoreDetail.expressionScore,
                        project_score=ar.scoreDetail.projectScore,
                        summary=ar.summary,
                        strengths_json=json.dumps(ar.strengths, ensure_ascii=False),
                        suggestions_json=json.dumps(
                            [s.model_dump() for s in ar.suggestions], ensure_ascii=False
                        ),
                    )
                    await save_analysis(session, analysis)
                    await update_analyze_status(session, resume_id, "COMPLETED")
                    await session.commit()
                    logger.info(f"Resume {resume_id} analysis completed: score={ar.overallScore}")
                else:
                    raise Exception(result.get("error_message", "分析失败"))
            except Exception as e:
                logger.error(f"Resume {resume_id} analysis failed: {e}")
                await update_analyze_status(session, resume_id, "FAILED", str(e))
                await session.commit()

    async def get_all_resumes(self, session: AsyncSession) -> list[ResumeListItem]:
        entities = await find_all_resumes(session)
        items = []
        for e in entities:
            latest = await find_latest_analysis(session, e.id)
            items.append(ResumeListItem(
                id=e.id,
                filename=e.original_filename,
                fileSize=e.file_size,
                uploadedAt=e.uploaded_at,
                accessCount=e.access_count,
                latestScore=latest.overall_score if latest else None,
                lastAnalyzedAt=latest.analyzed_at if latest else None,
                interviewCount=0,  # Will be filled by interview module
                analyzeStatus=e.analyze_status,
                analyzeError=e.analyze_error,
                storageUrl=e.storage_url,
            ))
        return items

    async def get_resume_detail(self, session: AsyncSession, resume_id: int) -> ResumeDetail:
        entity = await find_resume_by_id(session, resume_id)
        if not entity:
            raise BusinessException(ErrorCode.RESUME_NOT_FOUND)

        analyses = await find_analyses_by_resume_id(session, resume_id)
        analysis_items = []
        for a in analyses:
            strengths = []
            suggestions = []
            try:
                if a.strengths_json:
                    strengths = json.loads(a.strengths_json)
                if a.suggestions_json:
                    suggestions = json.loads(a.suggestions_json)
            except json.JSONDecodeError:
                pass
            analysis_items.append(AnalysisItem(
                id=a.id,
                overallScore=a.overall_score,
                contentScore=a.content_score,
                structureScore=a.structure_score,
                skillMatchScore=a.skill_match_score,
                expressionScore=a.expression_score,
                projectScore=a.project_score,
                summary=a.summary,
                analyzedAt=a.analyzed_at,
                strengths=strengths,
                suggestions=suggestions,
            ))

        return ResumeDetail(
            id=entity.id,
            filename=entity.original_filename,
            fileSize=entity.file_size,
            contentType=entity.content_type,
            storageUrl=entity.storage_url,
            uploadedAt=entity.uploaded_at,
            accessCount=entity.access_count,
            resumeText=entity.resume_text,
            analyzeStatus=entity.analyze_status,
            analyzeError=entity.analyze_error,
            analyses=analysis_items,
            interviews=[],  # Will be filled by interview module
        )

    async def export_analysis_pdf(self, session: AsyncSession, resume_id: int) -> tuple[bytes, str]:
        entity = await find_resume_by_id(session, resume_id)
        if not entity:
            raise BusinessException(ErrorCode.RESUME_NOT_FOUND)

        latest = await find_latest_analysis(session, resume_id)
        if not latest:
            raise BusinessException(ErrorCode.NOT_FOUND, "暂无分析结果")

        html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>简历分析报告</title>
<style>body{{font-family:sans-serif;max-width:800px;margin:0 auto;padding:20px;line-height:1.6}}
h1{{color:#1a73e8}}h2{{color:#333;border-bottom:2px solid #1a73e8}}
.score{{font-size:48px;color:#1a73e8;text-align:center}}
table{{width:100%;border-collapse:collapse}}td,th{{padding:8px;border:1px solid #ddd}}
.strength{{background:#e8f5e9;padding:8px;margin:4px 0;border-radius:4px}}
.suggestion{{background:#fff3e0;padding:8px;margin:4px 0;border-radius:4px}}</style></head>
<body><h1>简历分析报告</h1><p>文件名: {entity.original_filename}</p>
<p>分析时间: {latest.analyzed_at}</p>
<div class="score">{latest.overall_score}/100</div>
<h2>各维度评分</h2><table>
<tr><td>内容完整性</td><td>{latest.content_score}/25</td></tr>
<tr><td>结构清晰度</td><td>{latest.structure_score}/20</td></tr>
<tr><td>技能匹配度</td><td>{latest.skill_match_score}/25</td></tr>
<tr><td>表达专业性</td><td>{latest.expression_score}/15</td></tr>
<tr><td>项目经验</td><td>{latest.project_score}/15</td></tr></table>
<h2>综合评价</h2><p>{latest.summary}</p></body></html>"""

        pdf_bytes = await export_to_pdf(html)
        filename = f"简历分析报告_{entity.original_filename}.pdf"
        return pdf_bytes, filename

    async def delete_resume(self, session: AsyncSession, resume_id: int):
        entity = await find_resume_by_id(session, resume_id)
        if not entity:
            raise BusinessException(ErrorCode.RESUME_NOT_FOUND)

        # Delete S3 file (best effort)
        try:
            await s3_delete(entity.storage_key)
        except Exception as e:
            logger.warning(f"Failed to delete S3 file: {e}")

        await delete_resume(session, resume_id)

    async def reanalyze(self, session: AsyncSession, resume_id: int):
        entity = await find_resume_by_id(session, resume_id)
        if not entity:
            raise BusinessException(ErrorCode.RESUME_NOT_FOUND)

        await update_analyze_status(session, resume_id, "PENDING")
        import asyncio
        asyncio.create_task(self._run_analysis(resume_id, entity.resume_text, session))

    async def health(self) -> dict:
        return {"status": "UP", "service": "AI Interview Platform - Resume Service"}

    async def get_statistics(self, session: AsyncSession) -> ResumeStats:
        entities = await find_all_resumes(session)
        total_count = len(entities)
        total_access = sum(e.access_count for e in entities)
        # Count question total from interview sessions
        from app.modules.interview.repository import find_sessions
        sessions = await find_sessions(session)
        total_questions = sum(s.total_questions for s in sessions)
        completed = sum(1 for s in sessions if s.status in ("COMPLETED", "EVALUATED"))
        processing = sum(1 for s in sessions if s.status == "IN_PROGRESS")
        return ResumeStats(
            totalCount=total_count,
            totalQuestionCount=total_questions,
            totalAccessCount=total_access,
            completedCount=completed,
            processingCount=processing,
        )


resume_service = ResumeService()
