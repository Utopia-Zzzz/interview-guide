"""Unified API response wrapper. Mirrors Java Result<T>."""

from typing import Generic, TypeVar
from pydantic import BaseModel

T = TypeVar("T")


class Result(BaseModel, Generic[T]):
    code: int
    message: str
    data: T | None = None

    @staticmethod
    def success(data: T | None = None, message: str = "ok") -> "Result[T]":
        return Result(code=0, message=message, data=data)

    @staticmethod
    def error(code: int, message: str) -> "Result[None]":
        return Result(code=code, message=message, data=None)
