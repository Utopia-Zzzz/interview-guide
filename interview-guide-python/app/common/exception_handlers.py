"""Global exception handlers. All errors return HTTP 200 with Result.error()."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.common.exceptions import BusinessException
from app.common.result import Result
from app.common.error_code import ErrorCode

logger = logging.getLogger(__name__)


def _format_validation_errors(exc: RequestValidationError) -> str:
    """将 Pydantic 验证错误格式化为可读字符串。"""
    messages = []
    for error in exc.errors():
        loc = " -> ".join(str(part) for part in error["loc"])
        messages.append(f"{loc}: {error['msg']}")
    return "; ".join(messages)


def register_exception_handlers(app: FastAPI):
    @app.exception_handler(BusinessException)
    async def business_exception_handler(request: Request, exc: BusinessException):
        message = (
            f"{exc.error_code.message}: {exc.detail}"
            if exc.detail
            else exc.error_code.message
        )
        return JSONResponse(
            status_code=200,
            content=Result.error(code=exc.error_code.value, message=message).model_dump(),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        detail = _format_validation_errors(exc)
        logger.warning(f"Validation error on {request.method} {request.url.path}: {detail}")
        return JSONResponse(
            status_code=200,
            content=Result.error(
                code=ErrorCode.PARAM_ERROR.value,
                message=f"参数验证失败: {detail}",
            ).model_dump(),
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        logger.error(f"Unhandled exception: {exc}", exc_info=True)
        return JSONResponse(
            status_code=200,
            content=Result.error(
                code=ErrorCode.INTERNAL_ERROR.value,
                message=ErrorCode.INTERNAL_ERROR.message,
            ).model_dump(),
        )
