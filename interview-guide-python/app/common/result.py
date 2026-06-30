"""Unified API response wrapper. Mirrors Java Result<T>.

成功时返回 code=200，与前端 SUCCESS_CODE 对齐。
"""

from typing import Generic, TypeVar
from pydantic import BaseModel

T = TypeVar("T")

# 与前端 SUCCESS_CODE 和 Java 后端对齐
SUCCESS_CODE = 200


class Result(BaseModel, Generic[T]):
    code: int
    message: str
    data: T | None = None

    @staticmethod
    def success(data: T | None = None, message: str = "ok") -> "Result[T]":
        return Result(code=SUCCESS_CODE, message=message, data=data)

    @staticmethod
    def error(code: int, message: str) -> "Result[None]":
        return Result(code=code, message=message, data=None)
