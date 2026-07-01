"""Knowledge Base business logic."""

import asyncio
import json
import logging

from fastapi import UploadFile
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.error_code import ErrorCode
from app.common.exceptions import BusinessException
from app.infrastructure.file_storage import stream_file, delete_file
from app.infrastructure.file_parser import calculate_file_hash
from app.infrastructure.database import AsyncSessionLocal, SyncSessionLocal
from app.modules.knowledgebase.models import KnowledgeBaseEntity
from app.modules.knowledgebase.repository import (
    find_all, find_by_id, save, find_by_hash, find_by_category, find_uncategorized,
    search_by_keyword, delete,
)
from app.modules.knowledgebase.schemas import KnowledgeBaseItem, UploadKnowledgeBaseResponse, QueryResponse
from app.modules.rag_chat.models import RagChatSessionEntity

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB


async def _run_vectorization_background(kb_id: int, content_bytes: bytes, content_type: str) -> None:
    """在独立线程中执行 解析+向量化+状态更新，完全不阻塞事件循环。"""
    await asyncio.to_thread(_run_vectorization_sync, kb_id, content_bytes, content_type)


def _run_vectorization_sync(kb_id: int, content_bytes: bytes, content_type: str) -> None:
    """纯同步函数：解析文档 → 运行向量化图 → 更新数据库状态。"""
    from app.modules.knowledgebase.graphs.vectorization_graph import build_vectorization_graph

    try:
        # 1. 解析文档
        text_content = _parse_document_sync(content_bytes, content_type)
        if not text_content:
            with SyncSessionLocal() as db:
                entity = db.query(KnowledgeBaseEntity).filter(KnowledgeBaseEntity.id == kb_id).first()
                if entity:
                    entity.vector_status = "FAILED"
                    entity.vector_error = "文档解析后内容为空"
                    db.commit()
            return

        # 2. 运行向量化图（同步 invoke）
        graph = build_vectorization_graph()
        result = graph.invoke({
            "kb_id": kb_id,
            "file_content": text_content,
        })

        status = result.get("status", "FAILED")
        chunk_count = result.get("chunk_count", 0)
        error_message = result.get("error_message")

        # 3. 更新知识库状态
        with SyncSessionLocal() as db:
            entity = db.query(KnowledgeBaseEntity).filter(KnowledgeBaseEntity.id == kb_id).first()
            if entity:
                entity.vector_status = "COMPLETED" if status == "COMPLETED" else "FAILED"
                entity.vector_error = error_message[:500] if error_message else None
                entity.chunk_count = chunk_count
                db.commit()
                logger.info(
                    "向量化完成: kbId=%d, status=%s, chunks=%d", kb_id, status, chunk_count
                )
    except Exception as e:
        logger.error("向量化后台任务异常: kbId=%d, error=%s", kb_id, e)
        try:
            with SyncSessionLocal() as db:
                entity = db.query(KnowledgeBaseEntity).filter(KnowledgeBaseEntity.id == kb_id).first()
                if entity:
                    entity.vector_status = "FAILED"
                    entity.vector_error = str(e)[:500]
                    db.commit()
        except Exception as db_err:
            logger.error("更新向量化失败状态异常: kbId=%d, error=%s", kb_id, db_err)


def _parse_document_sync(file_content: bytes, content_type: str) -> str:
    """同步解析文档（供 asyncio.to_thread 使用）。"""
    from app.infrastructure.file_parser import SUPPORTED_TYPES
    import tempfile
    from pathlib import Path

    if content_type not in SUPPORTED_TYPES:
        raise ValueError(f"不支持的文件类型: {content_type}")

    suffix = SUPPORTED_TYPES[content_type]
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(file_content)
        tmp_path = tmp.name

    try:
        from tika import parser as tika_parser
        parsed = tika_parser.from_file(tmp_path)
        text = parsed.get("content", "")
        if text is None:
            text = ""
        return text.strip()
    finally:
        Path(tmp_path).unlink(missing_ok=True)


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
        lastAccessedAt=e.last_accessed_at,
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

        # 后台异步启动向量化（含文档解析）
        asyncio.create_task(_run_vectorization_background(saved.id, content, content_type))
        logger.info("向量化后台任务已启动: kbId=%d", saved.id)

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
        entity.increment_access_count()
        await session.flush()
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
        entity.vector_status = "PROCESSING"
        entity.vector_error = None
        entity.chunk_count = 0
        await session.flush()

        # 从文件存储读取内容并后台向量化
        content_bytes = b""
        try:
            async for chunk in stream_file(entity.storage_key):
                content_bytes += chunk
        except Exception as e:
            entity.vector_status = "FAILED"
            entity.vector_error = f"读取文件失败: {str(e)[:400]}"
            await session.flush()
            logger.error("revectorize 读取文件失败: kbId=%d, error=%s", kb_id, e)
            return

        if not content_bytes:
            entity.vector_status = "FAILED"
            entity.vector_error = "文件内容为空"
            await session.flush()
            return

        asyncio.create_task(
            _run_vectorization_background(kb_id, content_bytes, entity.content_type)
        )
        logger.info("重新向量化后台任务已启动: kbId=%d", kb_id)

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

    async def delete(self, session: AsyncSession, kb_id: int) -> None:
        """删除知识库，包括关联数据、向量数据和文件."""
        entity = await find_by_id(session, kb_id)
        if not entity:
            raise BusinessException(ErrorCode.KB_NOT_FOUND, f"知识库不存在: id={kb_id}")

        storage_key = entity.storage_key

        # 1. 从 RAG 会话中移除该知识库的关联
        result = await session.execute(
            select(RagChatSessionEntity).where(
                RagChatSessionEntity.knowledge_base_ids.is_not(None)
            )
        )
        sessions = list(result.scalars().all())
        for s in sessions:
            if s.knowledge_base_ids:
                try:
                    kb_ids = json.loads(s.knowledge_base_ids)
                    if kb_id in kb_ids:
                        kb_ids.remove(kb_id)
                        s.knowledge_base_ids = json.dumps(kb_ids) if kb_ids else None
                        logger.debug("从会话中移除知识库关联: sessionId=%d, kbId=%d", s.id, kb_id)
                except (json.JSONDecodeError, TypeError):
                    logger.warning("会话 knowledge_base_ids 解析失败: sessionId=%d", s.id)
        await session.flush()

        # 2. 删除向量数据（使用 savepoint 避免向量表操作失败影响主事务）
        try:
            async with session.begin_nested():
                await session.execute(
                    text("DELETE FROM langchain_pg_embedding WHERE cmetadata->>'kb_id' = :kb_id"),
                    {"kb_id": str(kb_id)},
                )
            logger.info("已删除知识库向量数据: kbId=%d", kb_id)
        except Exception as e:
            logger.warning("删除向量数据失败（可忽略）: kbId=%d, error=%s", kb_id, e)

        # 3. 删除文件
        if storage_key:
            try:
                await delete_file(storage_key)
            except Exception as e:
                logger.warning(
                    "知识库数据库记录已删除，但文件清理失败: kbId=%d, storageKey=%s, error=%s",
                    kb_id, storage_key, e,
                )

        # 4. 删除数据库记录
        await delete(session, entity)
        logger.info("知识库已删除: id=%d", kb_id)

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
