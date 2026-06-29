"""LLM Provider Registry — manages ChatOpenAI and OpenAIEmbeddings instances.

Mirrors Java LlmProviderRegistry behavior.
"""

import logging
from typing import Optional

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

logger = logging.getLogger(__name__)


class LlmProviderRegistry:
    """管理所有 LLM Provider 的 ChatClient 和 EmbeddingModel 实例."""

    _chat_clients: dict[str, ChatOpenAI] = {}
    _default_chat_client: Optional[ChatOpenAI] = None
    _embedding_models: dict[str, OpenAIEmbeddings] = {}
    _default_embedding_model: Optional[OpenAIEmbeddings] = None

    @classmethod
    def register_chat_client(
        cls,
        provider_id: str,
        base_url: str,
        api_key: str,
        model_name: str = "qwen-plus",
        temperature: float = 0.7,
    ):
        client = ChatOpenAI(
            model=model_name,
            openai_api_key=api_key,
            openai_api_base=base_url,
            temperature=temperature,
        )
        cls._chat_clients[provider_id] = client
        if cls._default_chat_client is None:
            cls._default_chat_client = client
        logger.info(f"Registered chat client: {provider_id} ({model_name})")

    @classmethod
    def get_chat_client_or_default(cls, provider_id: Optional[str] = None) -> ChatOpenAI:
        if provider_id and provider_id in cls._chat_clients:
            return cls._chat_clients[provider_id]
        if cls._default_chat_client:
            return cls._default_chat_client
        raise ValueError("No chat client registered")

    @classmethod
    def register_embedding_model(
        cls,
        provider_id: str,
        base_url: str,
        api_key: str,
        model_name: str = "text-embedding-v4",
        dimensions: int = 1024,
    ):
        model = OpenAIEmbeddings(
            model=model_name,
            openai_api_key=api_key,
            openai_api_base=base_url,
            dimensions=dimensions,
        )
        cls._embedding_models[provider_id] = model
        if cls._default_embedding_model is None:
            cls._default_embedding_model = model
        logger.info(f"Registered embedding model: {provider_id} ({model_name})")

    @classmethod
    def get_embedding_model_or_default(cls, provider_id: Optional[str] = None) -> OpenAIEmbeddings:
        if provider_id and provider_id in cls._embedding_models:
            return cls._embedding_models[provider_id]
        if cls._default_embedding_model:
            return cls._default_embedding_model
        raise ValueError("No embedding model registered")

    @classmethod
    def test_connectivity(cls, provider_id: str) -> bool:
        """测试 Provider 连通性."""
        if provider_id not in cls._chat_clients:
            return False
        try:
            client = cls._chat_clients[provider_id]
            client.invoke("Hello, respond with 'OK' only.")
            return True
        except Exception as e:
            logger.warning(f"Provider {provider_id} connectivity test failed: {e}")
            return False

    @classmethod
    def remove_chat_client(cls, provider_id: str):
        cls._chat_clients.pop(provider_id, None)
        if cls._default_chat_client and provider_id in cls._chat_clients:
            cls._default_chat_client = next(iter(cls._chat_clients.values()), None)

    @classmethod
    def remove_embedding_model(cls, provider_id: str):
        cls._embedding_models.pop(provider_id, None)
        if cls._default_embedding_model and provider_id in cls._embedding_models:
            cls._default_embedding_model = next(iter(cls._embedding_models.values()), None)

    @classmethod
    def get_all_chat_providers(cls) -> list[str]:
        return list(cls._chat_clients.keys())

    @classmethod
    def get_all_embedding_providers(cls) -> list[str]:
        return list(cls._embedding_models.keys())
