"""Knowledge Base business logic."""

import logging

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.error_code import ErrorCode
from app.common.exceptions import BusinessException
from app.infrastructure.file_storage import stream_file
from app.infrastructure.file_parser import calculate_file_hash
from app.modules.knowledgebase.models import KnowledgeBaseEntity
from app.modules.knowledgebase.repository import (
    find_all, find_by_id, save, find_by_hash, find_by_category, find_uncategorized,
    search_by_keyword,
)
from app.modules.knowledgebase.schemas import KnowledgeBaseItem, UploadKnowledgeBaseResponse, QueryResponse

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB


def _to_item(e: KnowledgeBaseEntity) -> KnowledgeBaseItem:
    """Convert entity to KnowledgeBaseItem."""
    return KnowledgeBaseItem(
        id=e.id,
        name=e.name,
        category=e.category,
        originalFilename=e.original_filename,
        fileSize=e.file_size,
        contentType=e.content_type,
        uploadedAt=e.uploaded_at,
        accessCount=e.access_count,
        questionCount=e.question_count,
        vectorStatus=e.vector_status,
        vectorError=e.vector_error,
        chunkCount=e.chunk_count,
        storageUrl=e.storage_url,
    )


class KnowledgeBaseService:
    """Knowledge base management service."""

    async def upload(self, session: AsyncSession, file: UploadFile) -> UploadKnowledgeBaseResponse:
        if not file.filename:
            raise BusinessException(ErrorCode.PARAM_ERROR, "文件名为空")

        content = await file.read()
        if len(content) > MAX_FILE_SIZE:
            raise BusinessException(ErrorCode.FILE_TOO_LARGE,
                f"文件大小超过限制 20MB")

        content_type = file.content_type or "application/octet-stream"

        file_hash = await calculate_file_hash(content)
        existing = await find_by_hash(session, file_hash)
        if existing:
            item = _to_item(existing)
            return UploadKnowledgeBaseResponse(
                knowledgeBase=item,
                storage={"fileKey": existing.storage_key, "fileUrl": existing.storage_url or ""},
                duplicate=True,
                message="检测到相同文件，已返回历史记录",
            )

        entity = KnowledgeBaseEntity(
            file_hash=file_hash,
            name=file.filename.rsplit(".", 1)[0],
            original_filename=file.filename,
            file_size=len(content),
            content_type=content_type,
            storage_key=f"kb/{file.filename}",
            storage_url=None,
            vector_status="PENDING",
        )
        saved = await save(session, entity)

        item = KnowledgeBaseItem(
            id=saved.id,
            name=saved.name,
            category=saved.category,
            originalFilename=saved.original_filename,
            fileSize=saved.file_size,
            contentType=saved.content_type,
            uploadedAt=saved.uploaded_at,
            accessCount=saved.access_count,
            questionCount=saved.question_count,
            vectorStatus=saved.vector_status,
            vectorError=saved.vector_error,
            chunkCount=saved.chunk_count,
            storageUrl=saved.storage_url,
        )
        return UploadKnowledgeBaseResponse(
            knowledgeBase=item,
            storage={"fileKey": saved.storage_key, "fileUrl": saved.storage_url or ""},
            duplicate=False,
        )

    async def get_kb(self, session: AsyncSession, kb_id: int) -> KnowledgeBaseItem:
        entity = await find_by_id(session, kb_id)
        if not entity:
            raise BusinessException(ErrorCode.NOT_FOUND, f"知识库不存在: id={kb_id}")
        return _to_item(entity)

    async def list_by_category(self, session: AsyncSession, category: str) -> list[KnowledgeBaseItem]:
        entities = await find_by_category(session, category)
        return [_to_item(e) for e in entities]

    async def list_uncategorized(self, session: AsyncSession) -> list[KnowledgeBaseItem]:
        entities = await find_uncategorized(session)
        return [_to_item(e) for e in entities]

    async def update_category(self, session: AsyncSession, kb_id: int, category: str | None) -> None:
        entity = await find_by_id(session, kb_id)
        if not entity:
            raise BusinessException(ErrorCode.NOT_FOUND, f"知识库不存在: id={kb_id}")
        entity.category = category
        await session.flush()

    async def search(self, session: AsyncSession, keyword: str) -> list[KnowledgeBaseItem]:
        entities = await search_by_keyword(session, keyword)
        return [_to_item(e) for e in entities]

    async def revectorize(self, session: AsyncSession, kb_id: int) -> None:
        entity = await find_by_id(session, kb_id)
        if not entity:
            raise BusinessException(ErrorCode.NOT_FOUND, f"知识库不存在: id={kb_id}")
        entity.vector_status = "PENDING"
        entity.vector_error = None
        await session.flush()
        logger.info("知识库重新向量化已触发: kbId=%d", kb_id)

    async def get_download_stream(self, session: AsyncSession, kb_id: int):
        """Return (async_generator, filename, content_type) for streaming download."""
        entity = await find_by_id(session, kb_id)
        if not entity:
            raise BusinessException(ErrorCode.NOT_FOUND, f"知识库不存在: id={kb_id}")
        return (
            stream_file(entity.storage_key),
            entity.original_filename,
            entity.content_type,
        )

    async def query_knowledge_base(self, request: dict, session: AsyncSession | None = None) -> QueryResponse:
        from app.modules.knowledgebase.graphs.rag_query_graph import build_rag_query_graph
        graph = build_rag_query_graph()
        result = await graph.ainvoke({
            "original_question": request.get("question", ""),
            "knowledge_base_ids": request.get("knowledgeBaseIds", []),
        })

        kb_ids = request.get("knowledgeBaseIds", [])
        kb_id: int | None = kb_ids[0] if kb_ids else None
        kb_name: str | None = None
        if kb_id and session:
            kb = await find_by_id(session, kb_id)
            if kb:
                kb_name = kb.name

        return QueryResponse(
            answer=result.get("answer", ""),
            knowledgeBaseId=kb_id,
            knowledgeBaseName=kb_name,
        )


kb_service = KnowledgeBaseService()
