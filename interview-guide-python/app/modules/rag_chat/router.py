"""RAG Chat REST API router — matches frontend ragChat.ts API."""

import asyncio
import logging

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.result import Result
from app.infrastructure.database import get_db
from app.modules.rag_chat.schemas import (
    RagChatSession,
    RagChatSessionListItem,
    RagChatSessionDetail,
    CreateSessionRequest,
    UpdateTitleRequest,
    UpdateKnowledgeBasesRequest,
    StreamQuestionRequest,
)
from app.modules.rag_chat.service import rag_chat_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/rag-chat", tags=["RAG Chat"])


@router.post("/sessions")
async def create_session(
    request: CreateSessionRequest, session: AsyncSession = Depends(get_db)
) -> Result[RagChatSession]:
    result = await rag_chat_service.create_session(session, request)
    return Result.success(data=result)


@router.get("/sessions")
async def list_sessions(
    session: AsyncSession = Depends(get_db),
) -> Result[list[RagChatSessionListItem]]:
    sessions = await rag_chat_service.list_sessions(session)
    return Result.success(data=sessions)


@router.get("/sessions/{session_id}")
async def get_session_detail(
    session_id: int, session: AsyncSession = Depends(get_db)
) -> Result[RagChatSessionDetail]:
    detail = await rag_chat_service.get_session_detail(session, session_id)
    return Result.success(data=detail)


@router.put("/sessions/{session_id}/title")
async def update_title(
    session_id: int,
    request: UpdateTitleRequest,
    session: AsyncSession = Depends(get_db),
) -> Result[RagChatSession]:
    result = await rag_chat_service.update_title(session, session_id, request)
    return Result.success(data=result)


@router.put("/sessions/{session_id}/knowledge-bases")
async def update_knowledge_bases(
    session_id: int,
    request: UpdateKnowledgeBasesRequest,
    session: AsyncSession = Depends(get_db),
) -> Result[RagChatSession]:
    result = await rag_chat_service.update_knowledge_bases(session, session_id, request)
    return Result.success(data=result)


@router.put("/sessions/{session_id}/pin")
async def toggle_pin(
    session_id: int, session: AsyncSession = Depends(get_db)
) -> Result[RagChatSession]:
    result = await rag_chat_service.toggle_pin(session, session_id)
    return Result.success(data=result)


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: int, session: AsyncSession = Depends(get_db)
) -> Result[None]:
    await rag_chat_service.delete_session(session, session_id)
    return Result.success(message="删除成功")


@router.post("/sessions/{session_id}/messages/stream")
async def stream_question(
    session_id: int,
    request: StreamQuestionRequest,
    session: AsyncSession = Depends(get_db),
):
    """SSE streaming endpoint for RAG chat questions.

    Matches Java RagChatController.sendMessageStream behavior:
    1. Save user message + create empty assistant placeholder
    2. Run RAG query to get full answer
    3. Stream answer as plain-text SSE chunks (newlines escaped as \\n)
    4. On complete, save full answer to assistant message
    """
    # 1. Prepare stream message (mirrors Java prepareStreamMessage)
    message_id = await rag_chat_service.prepare_stream_message(
        session, session_id, request.question
    )

    # 2. Get the answer from RAG graph
    answer = await rag_chat_service.get_stream_answer(
        session, session_id, request.question
    )

    async def event_generator():
        full_content = ""
        try:
            chunk_size = 50
            for i in range(0, len(answer), chunk_size):
                chunk = answer[i:i + chunk_size]
                full_content += chunk
                # Match Java ServerSentEvent format: data:<text_with_escaped_newlines>
                escaped = chunk.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r")
                yield f"data: {escaped}\n\n"
                await asyncio.sleep(0.03)

            # 3. Complete: save full answer to assistant message
            await rag_chat_service.complete_stream_message(session, message_id, full_content)
        except Exception as e:
            logger.error("Stream error: sessionId=%d, error=%s", session_id, e)
            error_content = full_content or f"【错误】回答生成失败：{e}"
            await rag_chat_service.complete_stream_message(session, message_id, error_content)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
