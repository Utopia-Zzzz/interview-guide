"""LLM Provider Registry — manages ChatOpenAI and OpenAIEmbeddings instances.

Mirrors Java LlmProviderRegistry behavior.
"""

import logging
from typing import Optional
from urllib.parse import urlparse

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

logger = logging.getLogger(__name__)


class _SimpleEmbeddings(OpenAIEmbeddings):
    """OpenAIEmbeddings 子类：绕过 tiktoken 分词，直接传字符串给 API。

    LangChain 默认的 OpenAIEmbeddings 会将文本 tokenize 为整数数组再发送，
    而 LM Studio / vLLM / Ollama 等 OpenAI 兼容服务只接受字符串 input。
    """

    def embed_documents(
        self, texts: list[str], chunk_size: int | None = None
    ) -> list[list[float]]:
        _chunk_size = chunk_size or self.chunk_size
        client_kwargs = self._invocation_params
        embeddings: list[list[float]] = []
        for i in range(0, len(texts), _chunk_size):
            batch = texts[i : i + _chunk_size]
            response = self.client.create(input=batch, **client_kwargs)
            if not isinstance(response, dict):
                response = response.model_dump()
            embeddings.extend(r["embedding"] for r in response["data"])
        return embeddings

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]

    async def aembed_documents(
        self, texts: list[str], chunk_size: int | None = None
    ) -> list[list[float]]:
        _chunk_size = chunk_size or self.chunk_size
        client_kwargs = self._invocation_params
        embeddings: list[list[float]] = []
        for i in range(0, len(texts), _chunk_size):
            batch = texts[i : i + _chunk_size]
            response = await self.async_client.create(input=batch, **client_kwargs)
            if not isinstance(response, dict):
                response = response.model_dump()
            embeddings.extend(r["embedding"] for r in response["data"])
        return embeddings

    async def aembed_query(self, text: str) -> list[float]:
        embeddings = await self.aembed_documents([text])
        return embeddings[0]


def _normalize_base_url(base_url: str) -> str:
    """规范化 OpenAI 兼容 API 的 base_url。

    LangChain ChatOpenAI / OpenAIEmbeddings 会把 `/chat/completions`、`/embeddings`
    直接拼到 base_url 后面。若用户只填 `http://host:port`（无路径），拼接结果
    是 `http://host:port/chat/completions`，而 LM Studio / vLLM / Ollama 等 OpenAI
    兼容服务的端点固定为 `/v1/chat/completions`，会报 `Unexpected endpoint or method`。

    规则：URL 没有路径（或路径仅为 `/`）时自动补 `/v1`；已有路径（如 `/api/v1`、
    `/coding`）保持原样，避免破坏自定义路径。
    """
    if not base_url:
        return base_url
    parsed = urlparse(base_url)
    path = parsed.path.rstrip("/")
    if not path:
        return base_url.rstrip("/") + "/v1"
    return base_url.rstrip("/")


class LlmProviderRegistry:
    """管理所有 LLM Provider 的 ChatClient 和 EmbeddingModel 实例."""

    _chat_clients: dict[str, ChatOpenAI] = {}
    _default_chat_client: Optional[ChatOpenAI] = None
    _embedding_models: dict[str, _SimpleEmbeddings] = {}
    _default_embedding_model: Optional[_SimpleEmbeddings] = None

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
            openai_api_base=_normalize_base_url(base_url),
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
        model = _SimpleEmbeddings(
            model=model_name,
            openai_api_key=api_key,
            openai_api_base=_normalize_base_url(base_url),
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
