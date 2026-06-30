"""Knowledge base vectorization LangGraph workflow.

Simple linear graph: chunk → vectorize → promote metadata.
Mirrors Java KnowledgeBaseVectorService.
"""

import logging
from typing import Optional, TypedDict

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_text_splitters import TokenTextSplitter

from app.infrastructure.vector_store import get_vector_store
from app.ai.provider_registry import LlmProviderRegistry

logger = logging.getLogger(__name__)


class VectorizationState(TypedDict, total=False):
    kb_id: int
    file_content: str
    chunks: list[str]
    chunk_count: int
    status: str  # CHUNKING → VECTORIZING → COMPLETED | FAILED
    error_message: Optional[str]


async def chunk_document(state: VectorizationState) -> VectorizationState:
    """Split document into chunks using TokenTextSplitter."""
    content = state.get("file_content", "")
    if not content.strip():
        return {"status": "FAILED", "error_message": "文档内容为空"}

    try:
        splitter = TokenTextSplitter(
            chunk_size=800,
            chunk_overlap=80,
        )
        chunks = splitter.split_text(content)
        if not chunks:
            return {"status": "FAILED", "error_message": "文档切分后无有效内容"}
        return {"chunks": chunks, "chunk_count": len(chunks), "status": "VECTORIZING"}
    except Exception as e:
        logger.error(f"Document chunking failed: {e}")
        return {"status": "FAILED", "error_message": str(e)}


async def vectorize_chunks(state: VectorizationState) -> VectorizationState:
    """Vectorize all chunks and store in PGVector."""
    chunks = state.get("chunks", [])
    kb_id = state.get("kb_id", 0)
    if not chunks:
        return {"status": "FAILED", "error_message": "无文档块可向量化"}

    try:
        from langchain_core.documents import Document

        # Create documents with pending metadata (two-phase commit)
        pending_job_id = f"pending_{kb_id}_{id(chunks)}"
        docs = [
            Document(
                page_content=chunk,
                metadata={
                    "kb_vector_job_id": pending_job_id,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                },
            )
            for i, chunk in enumerate(chunks)
        ]

        store = await get_vector_store()
        # Batch add (max 10 per batch for DashScope compatibility)
        batch_size = 10
        for i in range(0, len(docs), batch_size):
            batch = docs[i:i + batch_size]
            store.add_documents(batch)
            logger.info(f"Vectorized batch {i // batch_size + 1}: {len(batch)} chunks")

        # Promote: update metadata to final kb_id
        try:
            from app.infrastructure.database import engine
            from sqlalchemy import text
            async with engine.begin() as conn:
                await conn.execute(
                    text(
                        "UPDATE langchain_pg_embedding "
                        "SET cmetadata = jsonb_set(cmetadata, '{kb_id}', :kb_id::jsonb) "
                        "WHERE cmetadata->>'kb_vector_job_id' = :job_id"
                    ),
                    {"kb_id": str(kb_id), "job_id": pending_job_id},
                )
        except Exception as e:
            logger.warning(f"Metadata promotion failed (non-critical): {e}")

        return {"status": "COMPLETED", "chunk_count": len(chunks)}
    except Exception as e:
        logger.error(f"Vectorization failed: {e}")
        return {"status": "FAILED", "error_message": str(e)}


def after_chunk(state: VectorizationState) -> str:
    return END if state["status"] == "FAILED" else "vectorize_chunks"


def build_vectorization_graph() -> StateGraph:
    builder = StateGraph(VectorizationState)
    builder.add_node("chunk_document", chunk_document)
    builder.add_node("vectorize_chunks", vectorize_chunks)
    builder.set_entry_point("chunk_document")
    builder.add_conditional_edges("chunk_document", after_chunk)
    builder.add_edge("vectorize_chunks", END)
    return builder.compile(checkpointer=MemorySaver())
