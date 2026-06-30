"""Tests for LlmProviderRegistry key consistency with the API identifier (name)."""

from unittest.mock import patch, MagicMock

import pytest

from app.ai.provider_registry import LlmProviderRegistry
from app.modules.llm_provider.models import LlmProviderEntity
from app.modules.llm_provider.service import _register_to_registry


@pytest.fixture(autouse=True)
def _reset_registry():
    """每个用例前后清空 registry，避免相互污染。"""
    LlmProviderRegistry._chat_clients.clear()
    LlmProviderRegistry._embedding_models.clear()
    LlmProviderRegistry._default_chat_client = None
    LlmProviderRegistry._default_embedding_model = None
    yield
    LlmProviderRegistry._chat_clients.clear()
    LlmProviderRegistry._embedding_models.clear()
    LlmProviderRegistry._default_chat_client = None
    LlmProviderRegistry._default_embedding_model = None


def _make_entity() -> LlmProviderEntity:
    return LlmProviderEntity(
        id=9,
        name="glm",
        provider_type="openai_compatible",
        base_url="https://open.bigmodel.cn/api/v1",
        api_key="encrypted-blob",
        model_name="glm-4-plus",
        temperature=0.7,
        is_default=True,
        is_default_embedding=True,
        embedding_model_name="embedding-3",
        embedding_dimensions=1024,
        is_active=True,
    )


class TestRegisterUsesNameAsKey:
    """`_register_to_registry` 必须用 entity.name 作为 registry key，
    因为 API（test_provider / delete_provider）用 name 而不是数字 id 查找。"""

    def test_chat_client_registered_under_name_not_id(self):
        entity = _make_entity()
        with patch(
            "app.ai.provider_registry.ChatOpenAI"
        ) as mock_chat, patch(
            "app.ai.provider_registry.OpenAIEmbeddings"
        ) as mock_embed, patch(
            "app.modules.llm_provider.service.decrypt_api_key", return_value="sk-fake"
        ):
            mock_chat.return_value = MagicMock(name="chat-client")
            mock_embed.return_value = MagicMock(name="embed-client")

            _register_to_registry(entity)

        # 用 name 能取到，用 str(id) 取不到 —— 这正是 test_provider 报错的根因
        assert "glm" in LlmProviderRegistry.get_all_chat_providers()
        assert "9" not in LlmProviderRegistry.get_all_chat_providers()
        assert "glm" in LlmProviderRegistry.get_all_embedding_providers()
        assert "9" not in LlmProviderRegistry.get_all_embedding_providers()

    def test_test_connectivity_finds_client_by_name(self):
        """test_provider 流程：用 name 注册后，用 name 应当能命中 test_connectivity。"""
        entity = _make_entity()
        fake_client = MagicMock(name="chat-client")
        fake_client.invoke.return_value = "OK"
        with patch(
            "app.ai.provider_registry.ChatOpenAI", return_value=fake_client
        ), patch(
            "app.ai.provider_registry.OpenAIEmbeddings",
            return_value=MagicMock(name="embed-client"),
        ), patch(
            "app.modules.llm_provider.service.decrypt_api_key", return_value="sk-fake"
        ):
            _register_to_registry(entity)

        # 模拟 service.test_provider 里的查找路径
        assert entity.name in LlmProviderRegistry.get_all_chat_providers()
        assert LlmProviderRegistry.test_connectivity(entity.name) is True
        fake_client.invoke.assert_called_once()
