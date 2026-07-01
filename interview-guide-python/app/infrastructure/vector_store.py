"""PGVector vector store wrapper for RAG.

Uses LangChain PGVector with 1024-dimensional COSINE distance.
"""

from langchain_community.vectorstores import PGVector

from app.ai.provider_registry import LlmProviderRegistry
from app.config import settings


async def get_vector_store(collection_name: str = "interview_guide") -> PGVector:
    """获取 PGVector 向量存储实例."""
    embeddings = LlmProviderRegistry.get_embedding_model_or_default()
    return PGVector(
        connection_string=settings.database_url_sync,
        embedding_function=embeddings,
        collection_name=collection_name,
        distance_strategy="cosine",
    )


def get_vector_store_sync(collection_name: str = "interview_guide") -> PGVector:
    """获取 PGVector 向量存储实例（同步版本，供线程池使用）."""
    embeddings = LlmProviderRegistry.get_embedding_model_or_default()
    return PGVector(
        connection_string=settings.database_url_sync,
        embedding_function=embeddings,
        collection_name=collection_name,
        distance_strategy="cosine",
    )


async def create_vector_store(collection_name: str) -> PGVector:
    """创建新的 PGVector 向量存储实例 (会先删除已有同名 collection)."""
    embeddings = LlmProviderRegistry.get_embedding_model_or_default()
    return PGVector(
        connection_string=settings.database_url_sync,
        embedding_function=embeddings,
        collection_name=collection_name,
        distance_strategy="cosine",
        pre_delete_collection=True,
    )
