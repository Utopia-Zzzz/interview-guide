"""Error codes matching Java ErrorCode enum."""

from enum import IntEnum


class ErrorCode(IntEnum):
    SUCCESS = 0

    # 通用错误 1000-1999
    PARAM_ERROR = 1001
    NOT_FOUND = 1002
    RATE_LIMITED = 1003
    INTERNAL_ERROR = 1999

    # 文件错误 2000-2999
    FILE_TOO_LARGE = 2001
    FILE_TYPE_NOT_SUPPORTED = 2002
    FILE_UPLOAD_FAILED = 2003
    FILE_PARSE_FAILED = 2004

    # AI 错误 3000-3999
    AI_CALL_FAILED = 3001
    AI_STRUCTURED_OUTPUT_FAILED = 3002
    AI_PROVIDER_TEST_FAILED = 3003

    # 业务错误 4000-4999
    RESUME_NOT_FOUND = 4001
    SESSION_NOT_FOUND = 4002
    KB_NOT_FOUND = 4003
    DUPLICATE_FILE = 4004

    # 限流 8000-8999
    RATE_LIMIT_EXCEEDED = 8001

    @property
    def message(self) -> str:
        _messages = {
            0: "成功",
            1001: "参数错误",
            1002: "资源不存在",
            1003: "请求频率限制",
            1999: "服务器内部错误",
            2001: "文件过大",
            2002: "不支持的文件类型",
            2003: "文件上传失败",
            2004: "文件解析失败",
            3001: "AI 调用失败",
            3002: "AI 结构化输出失败",
            3003: "AI Provider 测试失败",
            4001: "简历不存在",
            4002: "面试会话不存在",
            4003: "知识库不存在",
            4004: "文件已存在",
            8001: "请求过于频繁，请稍后再试",
        }
        return _messages.get(self.value, "未知错误")
