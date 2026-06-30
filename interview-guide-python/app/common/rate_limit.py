"""Rate limit middleware with Redis Lua sliding window.

Mirrors Java @RateLimit annotation behavior.
"""

import functools
import logging
from pathlib import Path
from typing import Callable

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.common.result import Result
from app.common.error_code import ErrorCode

logger = logging.getLogger(__name__)

# 存储注册的限流规则: {(module_name, func_name): [(max_requests, window_seconds, dimension)]}
_rate_limit_rules: dict[tuple[str, str], list[tuple[int, int, str]]] = {}

# 缓存的 Lua script SHA
_lua_sha: str | None = None


def rate_limit(max_requests: int, window_seconds: int = 1, dimension: str = "global"):
    """限流装饰器，可重复使用，与 Java @RateLimit 注解行为一致."""

    def decorator(func: Callable):
        key = (func.__module__, func.__name__)
        if key not in _rate_limit_rules:
            _rate_limit_rules[key] = []
        _rate_limit_rules[key].append((max_requests, window_seconds, dimension))

        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            return await func(*args, **kwargs)

        wrapper._has_rate_limit = True
        wrapper._original_func = func
        return wrapper

    return decorator


async def _load_lua_script() -> str:
    """Load rate limit Lua script into Redis and return its SHA."""
    global _lua_sha
    from app.config import settings

    lua_path = Path(__file__).parent.parent.parent / "scripts" / "rate_limit.lua"
    script_content = lua_path.read_text(encoding="utf-8")
    _lua_sha = await settings.redis.script_load(script_content)
    logger.info(f"Loaded rate_limit.lua script: {_lua_sha}")
    return _lua_sha


def _get_rate_limit_key(module_name: str, func_name: str, dimension: str) -> str:
    """格式与 Java 保持一致: ratelimit:{ClassName:MethodName}:dimension."""
    return f"ratelimit:{{{module_name}:{func_name}}}:{dimension}"


async def check_rate_limits(request: Request) -> bool:
    """检查当前请求对应的所有限流规则，全部通过返回 True."""
    route = request.scope.get("route")
    if route is None:
        return True

    handler = getattr(route, "endpoint", None)
    if handler is None:
        return True

    key = (handler.__module__, handler.__name__)
    if key not in _rate_limit_rules:
        return True

    from app.config import settings

    global _lua_sha
    if _lua_sha is None:
        _lua_sha = await _load_lua_script()

    client_ip = request.client.host if request.client else "unknown"

    for max_requests, window_seconds, dimension in _rate_limit_rules[key]:
        if dimension == "ip":
            dimension_value = client_ip
        else:
            dimension_value = dimension

        redis_key = _get_rate_limit_key(key[0], key[1], dimension_value)
        try:
            result = await settings.redis.evalsha(
                _lua_sha, 1, redis_key, str(window_seconds), str(max_requests)
            )
            if result == 0:
                return False
        except Exception as e:
            logger.error(f"Rate limit check failed: {e}")
            # 限流检查失败时放行，避免影响正常请求
            return True

    return True


class RateLimitMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware: 在每个请求到达路由处理函数之前检查限流."""

    async def dispatch(self, request: Request, call_next):
        allowed = await check_rate_limits(request)
        if not allowed:
            return JSONResponse(
                status_code=200,
                content=Result.error(
                    code=ErrorCode.RATE_LIMITED.value,
                    message=ErrorCode.RATE_LIMITED.message,
                ).model_dump(),
            )
        return await call_next(request)
