"""Global exception handlers. All errors return HTTP 200 with Result.error()."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.common.exceptions import BusinessException
from app.common.result import Result
from app.common.error_code import ErrorCode

logger = logging.getLogger(__name__)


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
