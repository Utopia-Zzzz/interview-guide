"""RAG query LangGraph workflow.

Multi-turn RAG: rewrite → vector search → construct prompt → generate answer.
Mirrors Java KnowledgeBaseQueryService with SSE streaming support.
"""

import json
import logging
from typing import Optional, TypedDict, AsyncIterator

from langgraph.graph import StateGraph, END
from langchain_core.documents import Document
from pydantic import BaseModel, Field

from app.ai.structured_output import StructuredOutputInvoker
from app.ai.prompt_loader import render_prompt
from app.ai.provider_registry import LlmProviderRegistry

logger = logging.getLogger(__name__)


class RewrittenQuery(BaseModel):
    rewritten_question: str = Field(description="改写后的问题")


class SearchParams(BaseModel):
    top_k: int = Field(default=20, description="检索文档数量")
    similarity_threshold: float = Field(default=0.25, description="相似度阈值")


class RagQueryState(TypedDict, total=False):
    original_question: str
    conversation_history: list[dict]  # [{"role": "user"|"assistant", "content": "..."}]
    knowledge_base_ids: list[int]
    rewritten_question: Optional[str]
    search_params: SearchParams
    retrieved_docs: list[Document]
    context: str
    answer: Optional[str]
    status: str
    error_message: Optional[str]


async def rewrite_question(state: RagQueryState) -> RagQueryState:
    """Rewrite question for better retrieval, considering conversation history."""
    history = state.get("conversation_history", [])
    if not history:
        return {"rewritten_question": state["original_question"]}

    try:
        system_prompt = render_prompt("knowledgebase/rewrite")
        user_prompt = json.dumps({
            "original_question": state["original_question"],
            "history": history[-6:],  # Last 6 messages for context
        }, ensure_ascii=False)
        result = await StructuredOutputInvoker.invoke(
            schema=RewrittenQuery,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
        return {"rewritten_question": result.rewritten_question}
    except Exception as e:
        logger.warning(f"Question rewrite failed, using original: {e}")
        return {"rewritten_question": state["original_question"]}


async def resolve_search_params(state: RagQueryState) -> RagQueryState:
    """Determine search parameters based on query length."""
    query = state.get("rewritten_question") or state["original_question"]
    qlen = len(query)
    if qlen < 20:
        params = SearchParams(top_k=20, similarity_threshold=0.25)
    elif qlen < 50:
        params = SearchParams(top_k=12, similarity_threshold=0.28)
    else:
        params = SearchParams(top_k=8, similarity_threshold=0.28)
    return {"search_params": params}


async def vector_search(state: RagQueryState) -> RagQueryState:
    """Perform vector similarity search."""
    try:
        from app.infrastructure.vector_store import get_vector_store
        query = state.get("rewritten_question") or state["original_question"]
        params = state.get("search_params", SearchParams())
        kb_ids = state.get("knowledge_base_ids", [])

        store = await get_vector_store()
        docs = store.similarity_search_with_score(
            query,
            k=params.top_k,
        )

        # Filter by knowledge base IDs and similarity threshold
        filtered = []
        for doc, score in docs:
            similarity = 1.0 - score  # PGVector returns distance, convert to similarity
            if similarity >= params.similarity_threshold:
                doc_meta = doc.metadata or {}
                doc_kb_id = doc_meta.get("kb_id") or doc_meta.get("knowledge_base_id")
                if kb_ids and doc_kb_id and int(doc_kb_id) not in kb_ids:
                    continue
                filtered.append(doc)

        if not filtered:
            return {"retrieved_docs": [], "context": "未找到相关文档"}

        context = "\n\n---\n\n".join(
            f"[来源: {doc.metadata.get('source', '未知')}]\n{doc.page_content}"
            for doc in filtered[:params.top_k]
        )
        return {"retrieved_docs": filtered, "context": context}
    except Exception as e:
        logger.error(f"Vector search failed: {e}")
        return {"retrieved_docs": [], "context": "向量检索失败", "status": "SEARCH_FAILED"}


async def generate_answer(state: RagQueryState) -> RagQueryState:
    """Generate answer from retrieved context."""
    try:
        system_prompt = render_prompt("knowledgebase/query_system")
        user_prompt = render_prompt(
            "knowledgebase/query_user",
            question=state.get("rewritten_question") or state["original_question"],
            context=state.get("context", ""),
        )
        llm = LlmProviderRegistry.get_chat_client_or_default()
        response = await llm.ainvoke([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ])
        return {"answer": response.content, "status": "COMPLETED"}
    except Exception as e:
        logger.error(f"Answer generation failed: {e}")
        return {"status": "FAILED", "error_message": str(e)}


def after_rewrite(state: RagQueryState) -> str:
    return "resolve_search_params"


def after_vector_search(state: RagQueryState) -> str:
    if state.get("status") == "SEARCH_FAILED":
        return END
    return "generate_answer"


def build_rag_query_graph() -> StateGraph:
    builder = StateGraph(RagQueryState)
    builder.add_node("rewrite_question", rewrite_question)
    builder.add_node("resolve_search_params", resolve_search_params)
    builder.add_node("vector_search", vector_search)
    builder.add_node("generate_answer", generate_answer)
    builder.set_entry_point("rewrite_question")
    builder.add_edge("rewrite_question", "resolve_search_params")
    builder.add_edge("resolve_search_params", "vector_search")
    builder.add_conditional_edges("vector_search", after_vector_search)
    builder.add_edge("generate_answer", END)
    return builder.compile()


async def prepare_rag_context(
    original_question: str,
    knowledge_base_ids: list[int],
    conversation_history: list[dict] | None = None,
) -> dict:
    """Run rewrite + vector search and return the prepared context.

    Split from the full graph so the caller can stream the answer generation
    rather than blocking until the full response is ready.
    """
    state: RagQueryState = {
        "original_question": original_question,
        "knowledge_base_ids": knowledge_base_ids,
        "conversation_history": conversation_history or [],
    }
    state.update(await rewrite_question(state))
    state.update(await resolve_search_params(state))
    state.update(await vector_search(state))
    return {
        "question": state.get("rewritten_question") or original_question,
        "context": state.get("context", ""),
        "status": state.get("status", ""),
    }


async def stream_rag_answer(question: str, context: str) -> AsyncIterator[str]:
    """Stream the LLM answer token by token for SSE delivery."""
    system_prompt = render_prompt("knowledgebase/query_system")
    user_prompt = render_prompt(
        "knowledgebase/query_user",
        question=question,
        context=context,
    )
    llm = LlmProviderRegistry.get_chat_client_or_default()
    async for chunk in llm.astream([
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]):
        if chunk.content:
            yield chunk.content
