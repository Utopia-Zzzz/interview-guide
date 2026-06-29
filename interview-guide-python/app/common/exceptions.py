"""Business exception. Mirrors Java BusinessException."""

from app.common.error_code import ErrorCode


class BusinessException(Exception):
    def __init__(self, error_code: ErrorCode, detail: str = ""):
        self.error_code = error_code
        self.detail = detail
        if detail:
            super().__init__(f"[{error_code.name}] {error_code.message}: {detail}")
        else:
            super().__init__(f"[{error_code.name}] {error_code.message}")
