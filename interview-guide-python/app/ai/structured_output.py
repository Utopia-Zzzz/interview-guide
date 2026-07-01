"""Structured output invoker with retry logic.

Mirrors Java StructuredOutputInvoker behavior.
"""

import logging
from typing import Type, TypeVar

from langchain_core.exceptions import OutputParserException
from langchain_core.messages import SystemMessage, HumanMessage
from pydantic import BaseModel

from app.ai.provider_registry import LlmProviderRegistry

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class StructuredOutputInvoker:
    """封装 LLM 结构化输出调用，含重试和 prompt 修复逻辑."""

    MAX_RETRIES = 2

    @staticmethod
    async def invoke(
        schema: Type[T],
        system_prompt: str,
        user_prompt: str,
        provider_id: str | None = None,
    ) -> T:
        llm = LlmProviderRegistry.get_chat_client_or_default(provider_id)
        structured_llm = llm.with_structured_output(
            schema,
            method="function_calling",
            strict=False,
        )
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]

        for attempt in range(StructuredOutputInvoker.MAX_RETRIES):
            try:
                result = await structured_llm.ainvoke(messages)
                return result
            except OutputParserException as e:
                logger.warning(f"Structured output attempt {attempt + 1} failed: {e}")
                if attempt == StructuredOutputInvoker.MAX_RETRIES - 1:
                    raise
                messages[0] = SystemMessage(
                    content=(
                        f"{system_prompt}\n\n"
                        f"上次输出解析失败：{e}\n"
                        f"请确保返回合法 JSON，且所有字段值在允许范围内。"
                    )
                )
            except Exception as e:
                logger.error(f"LLM call failed at attempt {attempt + 1}: {e}")
                if attempt == StructuredOutputInvoker.MAX_RETRIES - 1:
                    raise
                messages[0] = SystemMessage(
                    content=(
                        f"{system_prompt}\n\n"
                        f"上次调用失败：{e}\n"
                        f"请确保返回合法 JSON，且所有字段值在允许范围内。"
                    )
                )
