"""RAG Chat business logic."""

import json
import logging
from typing import AsyncIterator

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
    find_message_by_id,
)
from app.modules.rag_chat.schemas import (
    RagChatSession,
    RagChatSessionListItem,
    RagChatSessionDetail,
    RagChatMessageItem,
    KnowledgeBaseItem,
    CreateSessionRequest,
    UpdateTitleRequest,
    UpdateKnowledgeBasesRequest,
)
from app.modules.knowledgebase.repository import find_by_ids as find_kb_by_ids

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
        type=entity.message_type.lower(),
        content=entity.content,
        createdAt=entity.created_at,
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
        kb_ids = _parse_kb_ids(entity)
        kb_entities = await find_kb_by_ids(db, kb_ids) if kb_ids else []
        return RagChatSessionDetail(
            id=entity.id,
            title=entity.title,
            messageCount=entity.message_count,
            isPinned=entity.is_pinned,
            knowledgeBases=[KnowledgeBaseItem(id=k.id, name=k.name) for k in kb_entities],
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

    async def prepare_stream_message(
        self, db: AsyncSession, session_id: int, question: str
    ) -> int:
        """Prepare for streaming: save user message + create empty assistant placeholder.

        Mirrors Java RagChatSessionService.prepareStreamMessage.
        Returns the assistant message ID.
        """
        session_entity = await find_session_by_id(db, session_id)
        if session_entity is None:
            raise BusinessException(ErrorCode.NOT_FOUND, f"会话 {session_id} 不存在")

        existing = await find_messages_by_session(db, session_id)
        next_order = max((m.message_order for m in existing), default=-1) + 1

        # Save user message
        user_msg = RagChatMessageEntity(
            session_id=session_id,
            message_type="USER",
            content=question,
            message_order=next_order,
            completed=True,
        )
        await repo_create_message(db, user_msg)

        # Create empty assistant message placeholder
        assistant_msg = RagChatMessageEntity(
            session_id=session_id,
            message_type="ASSISTANT",
            content="",
            message_order=next_order + 1,
            completed=False,
        )
        saved = await repo_create_message(db, assistant_msg)

        # Update session message count
        session_entity.message_count = next_order + 2
        await db.flush()

        logger.info("Prepared stream message: sessionId=%d, messageId=%d", session_id, saved.id)
        return saved.id

    async def complete_stream_message(
        self, db: AsyncSession, message_id: int, content: str
    ):
        """Mark the assistant message as completed with full content.

        Mirrors Java RagChatSessionService.completeStreamMessage.
        """
        message = await find_message_by_id(db, message_id)
        if message is None:
            logger.warning("complete_stream_message: message %d not found", message_id)
            return

        message.content = content
        message.completed = True
        await db.flush()

        logger.info("Completed stream message: messageId=%d, contentLength=%d", message_id, len(content))

    async def get_stream_answer(self, db: AsyncSession, session_id: int, question: str) -> str:
        """Run RAG query graph and return the full answer text.

        Mirrors Java RagChatSessionService.getStreamAnswer.
        """
        from app.modules.knowledgebase.graphs.rag_query_graph import build_rag_query_graph

        entity = await find_session_by_id(db, session_id)
        kb_ids = _parse_kb_ids(entity) if entity else []

        graph = build_rag_query_graph()
        result = await graph.ainvoke({
            "original_question": question,
            "knowledge_base_ids": kb_ids,
        })
        return result.get("answer", "") or "抱歉，未能生成回答。"

    async def stream_answer(
        self, db: AsyncSession, session_id: int, question: str
    ) -> AsyncIterator[str]:
        """Run RAG preparation then stream the LLM answer token-by-token.

        Preparation (rewrite + search) completes first, then tokens are yielded
        as they arrive from the LLM — no need to wait for the full response.
        """
        from app.modules.knowledgebase.graphs.rag_query_graph import (
            prepare_rag_context,
            stream_rag_answer,
        )

        entity = await find_session_by_id(db, session_id)
        kb_ids = _parse_kb_ids(entity) if entity else []

        prepared = await prepare_rag_context(question, kb_ids)
        if prepared.get("status") == "SEARCH_FAILED":
            yield "抱歉，知识库检索失败，请稍后重试。"
            return

        async for token in stream_rag_answer(
            prepared["question"], prepared["context"]
        ):
            yield token


# Singleton service instance
rag_chat_service = RagChatService()
