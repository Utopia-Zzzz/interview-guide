"""Knowledge Base business logic."""

import logging

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.error_code import ErrorCode
from app.common.exceptions import BusinessException
from app.modules.knowledgebase.models import KnowledgeBaseEntity
from app.modules.knowledgebase.repository import find_all, find_by_id, save
from app.modules.knowledgebase.schemas import KnowledgeBaseItem, UploadKnowledgeBaseResponse

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB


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

        entity = KnowledgeBaseEntity(
            file_hash="pending",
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


kb_service = KnowledgeBaseService()
