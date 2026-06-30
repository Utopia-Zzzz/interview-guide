"""Tests for Result, ErrorCode, and BusinessException."""

import pytest
from app.common.result import Result
from app.common.error_code import ErrorCode
from app.common.exceptions import BusinessException


class TestResult:
    def test_success_with_data(self):
        result = Result.success(data={"id": "123"})
        assert result.code == 200
        assert result.message == "ok"
        assert result.data == {"id": "123"}

    def test_success_without_data(self):
        result = Result.success()
        assert result.code == 200
        assert result.data is None

    def test_error_response(self):
        result = Result.error(code=1001, message="参数错误")
        assert result.code == 1001
        assert result.message == "参数错误"
        assert result.data is None

    def test_result_json_serialization(self):
        result = Result.success(data={"name": "test"})
        json_str = result.model_dump_json()
        assert '"code":200' in json_str
        assert '"data":{"name":"test"}' in json_str


class TestErrorCode:
    def test_error_code_values(self):
        assert ErrorCode.SUCCESS.value == 0
        assert ErrorCode.PARAM_ERROR.value == 1001
        assert ErrorCode.INTERNAL_ERROR.value == 1999

    def test_error_code_messages(self):
        assert ErrorCode.SUCCESS.message == "成功"
        assert ErrorCode.NOT_FOUND.message == "资源不存在"
        assert ErrorCode.RATE_LIMIT_EXCEEDED.message == "请求过于频繁，请稍后再试"


class TestBusinessException:
    def test_business_exception_basic(self):
        exc = BusinessException(ErrorCode.PARAM_ERROR)
        assert exc.error_code == ErrorCode.PARAM_ERROR
        assert exc.detail == ""
        assert "PARAM_ERROR" in str(exc)

    def test_business_exception_with_detail(self):
        exc = BusinessException(ErrorCode.RESUME_NOT_FOUND, "id=999")
        assert exc.error_code == ErrorCode.RESUME_NOT_FOUND
        assert exc.detail == "id=999"
        assert "简历不存在: id=999" in str(exc)
