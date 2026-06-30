"""Knowledge Base REST API router — matches Java KnowledgeBaseController."""

from fastapi import APIRouter, Depends, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.result import Result
from app.common.rate_limit import rate_limit
from app.infrastructure.database import get_db

router = APIRouter(prefix="/api/knowledgebase", tags=["知识库"])


@router.get("/list")
async def list_knowledge_bases(session: AsyncSession = Depends(get_db)) -> Result[list]:
    return Result.success(data=[])


@router.post("/query")
@rate_limit(max_requests=10, window_seconds=1, dimension="global")
@rate_limit(max_requests=10, window_seconds=1, dimension="ip")
async def query_knowledge_base(request: dict) -> Result[dict]:
    from app.modules.knowledgebase.graphs.rag_query_graph import build_rag_query_graph
    graph = build_rag_query_graph()
    result = await graph.ainvoke({
        "original_question": request.get("question", ""),
        "knowledge_base_ids": request.get("knowledgeBaseIds", []),
    })
    return Result.success(data={
        "answer": result.get("answer", ""),
        "knowledgeBaseId": None,
        "knowledgeBaseName": None,
    })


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
        # Simulate streaming by chunking
        chunk_size = 50
        for i in range(0, len(answer), chunk_size):
            chunk = answer[i:i + chunk_size]
            yield f"data: {json.dumps({'type': 'delta', 'content': chunk})}\n\n"
            await asyncio.sleep(0.05)
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/categories")
async def get_categories(session: AsyncSession = Depends(get_db)) -> Result[list]:
    return Result.success(data=[])


@router.get("/stats")
async def get_stats(session: AsyncSession = Depends(get_db)) -> Result[dict]:
    return Result.success(data={"totalCount": 0, "totalQuestions": 0, "totalAccessCount": 0})


@router.post("/upload")
@rate_limit(max_requests=3, window_seconds=1, dimension="global")
@rate_limit(max_requests=3, window_seconds=1, dimension="ip")
async def upload_file(file: UploadFile = File(...), session: AsyncSession = Depends(get_db)) -> Result[dict]:
    return Result.success(data={"id": 0, "filename": file.filename})
