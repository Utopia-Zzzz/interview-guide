"""RAG Chat business logic."""

import json
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.error_code import ErrorCode
from app.common.exceptions import BusinessException
from app.modules.rag_chat.models import RagChatSessionEntity, RagChatMessageEntity
from app.modules.rag_chat.repository import (
    find_all_sessions,
    find_session_by_id,
    create_session as repo_create_session,
    update_title as repo_update_title,
    update_knowledge_bases as repo_update_knowledge_bases,
    toggle_pin as repo_toggle_pin,
    delete_session as repo_delete_session,
    find_messages_by_session,
    create_message as repo_create_message,
)
from app.modules.rag_chat.schemas import (
    RagChatSession,
    RagChatSessionListItem,
    RagChatSessionDetail,
    RagChatMessageItem,
    CreateSessionRequest,
    UpdateTitleRequest,
    UpdateKnowledgeBasesRequest,
)

logger = logging.getLogger(__name__)


def _parse_kb_ids(entity: RagChatSessionEntity) -> list[int]:
    """Parse knowledge_base_ids JSON string to list[int]."""
    if not entity.knowledge_base_ids:
        return []
    try:
        return json.loads(entity.knowledge_base_ids)
    except (json.JSONDecodeError, TypeError):
        return []


def _entity_to_session(entity: RagChatSessionEntity) -> RagChatSession:
    return RagChatSession(
        id=entity.id,
        title=entity.title,
        messageCount=entity.message_count,
        isPinned=entity.is_pinned,
        knowledgeBaseIds=_parse_kb_ids(entity),
        createdAt=entity.created_at,
        updatedAt=entity.updated_at,
    )


def _entity_to_list_item(entity: RagChatSessionEntity) -> RagChatSessionListItem:
    return RagChatSessionListItem(
        id=entity.id,
        title=entity.title,
        messageCount=entity.message_count,
        isPinned=entity.is_pinned,
        createdAt=entity.created_at,
        updatedAt=entity.updated_at,
    )


def _entity_to_message_item(entity: RagChatMessageEntity) -> RagChatMessageItem:
    return RagChatMessageItem(
        id=entity.id,
        messageType=entity.message_type,
        content=entity.content,
        messageOrder=entity.message_order,
        completed=entity.completed,
    )


class RagChatService:
    """RAG Chat session and message management service."""

    async def list_sessions(self, db: AsyncSession) -> list[RagChatSessionListItem]:
        entities = await find_all_sessions(db)
        return [_entity_to_list_item(e) for e in entities]

    async def get_session_detail(self, db: AsyncSession, session_id: int) -> RagChatSessionDetail:
        entity = await find_session_by_id(db, session_id)
        if entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"会话 {session_id} 不存在")

        messages = await find_messages_by_session(db, session_id)
        return RagChatSessionDetail(
            id=entity.id,
            title=entity.title,
            messageCount=entity.message_count,
            isPinned=entity.is_pinned,
            knowledgeBaseIds=_parse_kb_ids(entity),
            messages=[_entity_to_message_item(m) for m in messages],
            createdAt=entity.created_at,
            updatedAt=entity.updated_at,
        )

    async def create_session(
        self, db: AsyncSession, request: CreateSessionRequest
    ) -> RagChatSession:
        kb_ids_json = json.dumps(request.knowledgeBaseIds) if request.knowledgeBaseIds else None
        entity = RagChatSessionEntity(
            title=request.title or "新对话",
            knowledge_base_ids=kb_ids_json,
        )
        saved = await repo_create_session(db, entity)
        return _entity_to_session(saved)

    async def update_title(
        self, db: AsyncSession, session_id: int, request: UpdateTitleRequest
    ) -> RagChatSession:
        entity = await repo_update_title(db, session_id, request.title)
        if entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"会话 {session_id} 不存在")
        return _entity_to_session(entity)

    async def update_knowledge_bases(
        self, db: AsyncSession, session_id: int, request: UpdateKnowledgeBasesRequest
    ) -> RagChatSession:
        entity = await repo_update_knowledge_bases(db, session_id, request.knowledgeBaseIds)
        if entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"会话 {session_id} 不存在")
        return _entity_to_session(entity)

    async def toggle_pin(self, db: AsyncSession, session_id: int) -> RagChatSession:
        entity = await repo_toggle_pin(db, session_id)
        if entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"会话 {session_id} 不存在")
        return _entity_to_session(entity)

    async def delete_session(self, db: AsyncSession, session_id: int):
        deleted = await repo_delete_session(db, session_id)
        if not deleted:
            raise BusinessException(ErrorCode.NOT_FOUND, f"会话 {session_id} 不存在")

    async def create_user_message(
        self, db: AsyncSession, session_id: int, content: str
    ) -> RagChatMessageEntity:
        """Create a USER message and increment session message_count."""
        session_entity = await find_session_by_id(db, session_id)
        if session_entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"会话 {session_id} 不存在")

        # Determine next message order
        existing = await find_messages_by_session(db, session_id)
        next_order = max((m.message_order for m in existing), default=-1) + 1

        msg = RagChatMessageEntity(
            session_id=session_id,
            message_type="USER",
            content=content,
            message_order=next_order,
            completed=True,
        )
        saved = await repo_create_message(db, msg)

        session_entity.message_count = len(existing) + 1
        await db.flush()

        return saved


# Singleton service instance
rag_chat_service = RagChatService()
