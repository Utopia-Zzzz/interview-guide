"""Knowledge Base REST API router — matches Java KnowledgeBaseController."""

from fastapi import APIRouter, Depends, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.result import Result
from app.common.rate_limit import rate_limit
from app.infrastructure.database import get_db
from app.modules.knowledgebase.schemas import (
    KnowledgeBaseItem, KnowledgeBaseStats, UploadKnowledgeBaseResponse,
    QueryResponse, RAGChatSessionItem, RAGChatMessageItem,
)

router = APIRouter(prefix="/api/knowledgebase", tags=["知识库"])


@router.get("/list")
async def list_knowledge_bases(session: AsyncSession = Depends(get_db)) -> Result[list[KnowledgeBaseItem]]:
    from app.modules.knowledgebase.repository import find_all
    entities = await find_all(session)
    items = [
        KnowledgeBaseItem(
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
        for e in entities
    ]
    return Result.success(data=items)


@router.post("/query")
@rate_limit(max_requests=10, window_seconds=1, dimension="global")
@rate_limit(max_requests=10, window_seconds=1, dimension="ip")
async def query_knowledge_base(request: dict) -> Result[QueryResponse]:
    from app.modules.knowledgebase.graphs.rag_query_graph import build_rag_query_graph
    graph = build_rag_query_graph()
    result = await graph.ainvoke({
        "original_question": request.get("question", ""),
        "knowledge_base_ids": request.get("knowledgeBaseIds", []),
    })
    return Result.success(data=QueryResponse(
        answer=result.get("answer", ""),
    ))


@router.post("/query/stream")
@rate_limit(max_requests=5, window_seconds=1, dimension="global")
@rate_limit(max_requests=5, window_seconds=1, dimension="ip")
async def query_stream(request: dict):
    import json
    import asyncio

    async def event_generator():
        from app.modules.knowledgebase.graphs.rag_query_graph import build_rag_query_graph
        graph = build_rag_query_graph()
        result = await graph.ainvoke({
            "original_question": request.get("question", ""),
            "knowledge_base_ids": request.get("knowledgeBaseIds", []),
        })
        answer = result.get("answer", "")
        chunk_size = 50
        for i in range(0, len(answer), chunk_size):
            chunk = answer[i:i + chunk_size]
            yield f"data: {json.dumps({'type': 'delta', 'content': chunk})}\n\n"
            await asyncio.sleep(0.05)
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/categories")
async def get_categories(session: AsyncSession = Depends(get_db)) -> Result[list[str]]:
    from app.modules.knowledgebase.repository import find_all
    entities = await find_all(session)
    categories = sorted({e.category for e in entities if e.category})
    return Result.success(data=categories)


@router.get("/stats")
async def get_stats(session: AsyncSession = Depends(get_db)) -> Result[KnowledgeBaseStats]:
    from app.modules.knowledgebase.repository import find_all
    from app.modules.interview.repository import find_sessions
    entities = await find_all(session)
    sessions = await find_sessions(session)
    total_questions = sum(s.total_questions for s in sessions)
    completed = sum(1 for s in sessions if s.status in ("COMPLETED", "EVALUATED"))
    processing = sum(1 for s in sessions if s.status == "IN_PROGRESS")
    return Result.success(data=KnowledgeBaseStats(
        totalCount=len(entities),
        totalQuestionCount=total_questions,
        totalAccessCount=sum(e.access_count for e in entities),
        completedCount=completed,
        processingCount=processing,
    ))


@router.post("/upload")
@rate_limit(max_requests=3, window_seconds=1, dimension="global")
@rate_limit(max_requests=3, window_seconds=1, dimension="ip")
async def upload_file(file: UploadFile = File(...), session: AsyncSession = Depends(get_db)) -> Result[UploadKnowledgeBaseResponse]:
    from app.modules.knowledgebase.service import kb_service
    result = await kb_service.upload(session, file)
    return Result.success(data=result)
