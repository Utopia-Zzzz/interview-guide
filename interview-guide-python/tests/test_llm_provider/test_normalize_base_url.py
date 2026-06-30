"""Tests for `_normalize_base_url` in LlmProviderRegistry."""

from app.ai.provider_registry import _normalize_base_url


class TestNormalizeBaseUrl:
    """`_normalize_base_url` 应在 URL 无路径时补 `/v1`，已有路径时保持原样。"""

    def test_root_url_gets_v1_suffix(self):
        assert _normalize_base_url("http://192.168.100.110:1234") == "http://192.168.100.110:1234/v1"

    def test_root_url_with_trailing_slash_gets_v1_suffix(self):
        assert _normalize_base_url("http://192.168.100.110:1234/") == "http://192.168.100.110:1234/v1"

    def test_already_has_v1_path_unchanged(self):
        assert _normalize_base_url("https://open.bigmodel.cn/api/v1") == "https://open.bigmodel.cn/api/v1"

    def test_custom_path_unchanged(self):
        assert _normalize_base_url("https://hyka.com.cn/coding") == "https://hyka.com.cn/coding"

    def test_empty_string_unchanged(self):
        assert _normalize_base_url("") == ""
